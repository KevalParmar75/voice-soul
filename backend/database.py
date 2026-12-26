"""Durable storage for the single-worker API. JSON files remain a local-only option."""

import hashlib
import os

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

pool = None

SCHEMA = """
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS vs_records (
    kind text NOT NULL,
    key text NOT NULL,
    data jsonb NOT NULL,
    PRIMARY KEY (kind,key)
);
CREATE UNIQUE INDEX IF NOT EXISTS vs_email ON vs_records ((lower(data->>'email'))) WHERE kind='user';
CREATE TABLE IF NOT EXISTS vs_sites (
    id text PRIMARY KEY,
    owner_id text NOT NULL,
    data jsonb NOT NULL,
    UNIQUE(id,owner_id)
);
CREATE INDEX IF NOT EXISTS vs_owner ON vs_sites(owner_id);
CREATE TABLE IF NOT EXISTS vs_chunks (
    site_id text NOT NULL,
    owner_id text NOT NULL,
    digest text NOT NULL,
    body text NOT NULL,
    model text,
    embedding vector,
    PRIMARY KEY(site_id,digest),
    FOREIGN KEY(site_id,owner_id) REFERENCES vs_sites(id,owner_id) ON DELETE CASCADE
);
-- Supabase can expose public-schema tables over its Data API. Only the
-- backend table owner should access these records. No client policies.
ALTER TABLE vs_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE vs_sites ENABLE ROW LEVEL SECURITY;
ALTER TABLE vs_chunks ENABLE ROW LEVEL SECURITY;
"""


def start(url=None):
    global pool
    url = url or os.getenv("DATABASE_URL")
    if not url:
        if os.getenv("RENDER") or os.getenv("REQUIRE_POSTGRES") == "1":
            raise RuntimeError("DATABASE_URL is required. Refusing ephemeral storage.")
        return
    pool = ConnectionPool(
        url,
        min_size=1,
        max_size=4,
        open=False,
        timeout=10,
        kwargs={"connect_timeout": 8, "prepare_threshold": None},
    )
    try:
        pool.open(wait=True, timeout=15)
        with pool.connection() as db:
            db.execute(SCHEMA)
    except Exception:
        stop()
        raise


def stop():
    global pool
    if pool:
        pool.close()
    pool = None


def read(kind, key):
    with pool.connection() as db:
        row = db.execute(
            "SELECT data FROM vs_records WHERE kind=%s AND key=%s", (kind, key)
        ).fetchone()
        return row[0] if row else None


def write(kind, key, data):
    with pool.connection() as db:
        db.execute(
            """INSERT INTO vs_records VALUES (%s,%s,%s)
            ON CONFLICT(kind,key) DO UPDATE SET data=excluded.data""",
            (kind, key, Jsonb(data)),
        )


def user_by_email(email):
    with pool.connection() as db:
        row = db.execute(
            "SELECT data FROM vs_records WHERE kind='user' AND lower(data->>'email')=%s",
            (email,),
        ).fetchone()
        return row[0] if row else None


def token_key(token):
    return hashlib.sha256(token.encode()).hexdigest()


def revoke(token):
    with pool.connection() as db:
        db.execute(
            "DELETE FROM vs_records WHERE kind='session' AND key=%s",
            (token_key(token),),
        )


def load_site(sid):
    with pool.connection() as db:
        row = db.execute("SELECT data FROM vs_sites WHERE id=%s", (sid,)).fetchone()
        return row[0] if row else None


def list_sites(uid):
    with pool.connection() as db:
        return [
            r[0]
            for r in db.execute(
                "SELECT data FROM vs_sites WHERE owner_id=%s ORDER BY id", (uid,)
            )
        ]


def delete_site(sid, uid):
    with pool.connection() as db:
        if db.execute(
            """DELETE FROM vs_sites WHERE id=%s AND owner_id=%s
                AND NOT coalesce((data->>'is_public_demo')::boolean,false) RETURNING id""",
            (sid, uid),
        ).fetchone():
            return "deleted"
        return (
            "forbidden"
            if db.execute("SELECT 1 FROM vs_sites WHERE id=%s", (sid,)).fetchone()
            else None
        )


def chunks(site):
    pages = site.get("pages") or site.get("sections") or site.get("chunks") or []
    for item in [*pages, *site.get("faqs", [])]:
        title = item.get("title") or item.get("q") or ""
        body = item.get("text") or item.get("summary") or item.get("a") or ""
        if body.strip():
            text = (title + "\n" + body).strip()[:4000]
            yield hashlib.sha256(text.encode()).hexdigest(), text, item


def save_site(db, site):
    sid, uid = site["id"], site["owner_id"]
    if not db.execute(
        """INSERT INTO vs_sites VALUES (%s,%s,%s)
            ON CONFLICT(id) DO UPDATE SET data=excluded.data
            WHERE vs_sites.owner_id=excluded.owner_id RETURNING id""",
        (sid, uid, Jsonb(site)),
    ).fetchone():
        raise ValueError("Assistant ownership conflict")
    # Preserve vectors on profile edits and remove disabled or superseded text atomically.
    current = {key: body for key, body, _ in chunks(site)}
    existing = {
        r[0]
        for r in db.execute("SELECT digest FROM vs_chunks WHERE site_id=%s", (sid,))
    }
    stale = existing - current.keys()
    if stale:
        db.execute(
            "DELETE FROM vs_chunks WHERE site_id=%s AND digest=ANY(%s)",
            (sid, list(stale)),
        )
    new = current.keys() - existing
    if new:
        with db.cursor() as cur:
            cur.executemany(
                "INSERT INTO vs_chunks(site_id,owner_id,digest,body) VALUES (%s,%s,%s,%s)",
                [(sid, uid, k, current[k]) for k in new],
            )
