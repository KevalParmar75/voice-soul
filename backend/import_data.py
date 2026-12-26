"""One-time, insert-only migration. Run with a private snapshot and the API stopped."""

import argparse
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from psycopg.types.json import Jsonb

import database


def read(file):
    data = json.loads(file.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("Expected JSON object in " + file.name)
    return data


def migrate(folder):
    if not folder.is_dir():
        raise ValueError("Backup directory does not exist")
    users = read(folder / "users.json")
    sessions = (
        read(folder / "sessions.json") if (folder / "sessions.json").exists() else {}
    )
    sites = [read(f) for f in (folder / "sites").glob("*.json")]
    if not (folder / "sites").exists() and (folder / "sites.json").exists():
        sites = list(read(folder / "sites.json").values())
    records = []
    for key, user in users.items():
        if user["id"] != key or not user.get("email") or not user.get("password_hash"):
            raise ValueError("Invalid user record")
        records.append(("user", key, Jsonb(user)))
    for token, session in sessions.items():
        if session["user_id"] in users:
            records.append(("session", database.token_key(token), Jsonb(session)))
    for kind in ("usage", "voices"):
        for file in (folder / kind).glob("*.json"):
            if file.stem not in users and not (
                kind == "usage" and file.stem == "public"
            ):
                raise ValueError("Unknown owner for " + kind)
            records.append((kind, file.stem, Jsonb(read(file))))
    with database.pool.connection() as db:
        if (
            db.execute("SELECT 1 FROM vs_records LIMIT 1").fetchone()
            or db.execute(
                "SELECT 1 FROM vs_sites WHERE owner_id <> 'public' LIMIT 1"
            ).fetchone()
        ):
            raise ValueError(
                "Destination contains application data. Import into an empty database."
            )
        with db.cursor() as cur:
            cur.executemany("INSERT INTO vs_records VALUES (%s,%s,%s)", records)
        count = 0
        seen = set()
        for site in sites:
            if site["id"] in ("voice-soul", "demo-payflow") and site.get(
                "is_public_demo"
            ):
                continue
            if site["owner_id"] not in users or site["id"] in seen:
                raise ValueError("Unknown assistant owner or duplicate assistant ID")
            seen.add(site["id"])
            database.save_site(db, site)
            count += 1
    return {"users": len(users), "assistants": count, "records": len(records)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path)
    args = parser.parse_args()
    load_dotenv()
    if not os.getenv("DATABASE_URL"):
        parser.error("Set DATABASE_URL to the destination Postgres instance")
    database.start()
    try:
        print(migrate(args.backup))
    finally:
        database.stop()
