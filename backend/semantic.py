"""Optional OpenAI-compatible embeddings. The active pgvector rows are the work queue."""

import asyncio
import hashlib
import logging
import math
import os
from urllib.parse import urlsplit

import httpx

import database

log = logging.getLogger(__name__)


def config():
    url = os.getenv("EMBEDDING_URL", "").strip()
    model = os.getenv("EMBEDDING_MODEL", "").strip()
    if not url and not model:
        return None
    if (
        not database.pool
        or not model
        or urlsplit(url).scheme != "https"
        or not urlsplit(url).hostname
    ):
        raise ValueError(
            "Set DATABASE_URL, HTTPS EMBEDDING_URL and EMBEDDING_MODEL together."
        )
    threshold = float(os.getenv("VECTOR_MIN_SIMILARITY", "0.55"))
    if not 0 < threshold <= 1:
        raise ValueError("VECTOR_MIN_SIMILARITY must be in (0,1].")
    return (
        url,
        model,
        hashlib.sha256((url + "\n" + model).encode()).hexdigest(),
        threshold,
    )


async def embed(inputs, settings, timeout):
    url, model, _, _ = settings
    key = os.getenv("EMBEDDING_API_KEY")
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            url, headers=headers, json={"model": model, "input": inputs}
        )
        response.raise_for_status()
        rows = sorted(response.json()["data"], key=lambda r: r["index"])
    if [r["index"] for r in rows] != list(range(len(inputs))):
        raise ValueError("Invalid embedding batch")
    vectors = [[float(x) for x in row["embedding"]] for row in rows]
    if len({len(v) for v in vectors}) != 1 or any(
        not 1 <= len(v) <= 16000 or not any(v) or not all(math.isfinite(x) for x in v)
        for v in vectors
    ):
        raise ValueError("Invalid embedding values")
    return vectors


async def index_batch(settings):
    fingerprint = settings[2]
    with database.pool.connection() as db:
        batch = db.execute(
            """SELECT site_id, digest, body FROM vs_chunks
            WHERE model IS DISTINCT FROM %s OR embedding IS NULL
            ORDER BY site_id,digest LIMIT 16""",
            (fingerprint,),
        ).fetchall()
    if not batch:
        return False
    vectors = await embed([row[2] for row in batch], settings, 30)
    with database.pool.connection() as db:
        with db.cursor() as cursor:
            cursor.executemany(
                """UPDATE vs_chunks SET model=%s,embedding=%s::vector
                WHERE site_id=%s AND digest=%s""",
                [
                    (fingerprint, str(v), sid, digest)
                    for (sid, digest, _), v in zip(batch, vectors)
                ],
            )
    return True


async def worker(settings):
    while True:
        try:
            delay = 0.5 if await index_batch(settings) else 10
        except Exception as exc:
            log.warning(
                "Embedding batch failed (%s). Retrying in 60 seconds.",
                type(exc).__name__,
            )
            delay = 60
        await asyncio.sleep(delay)


async def augment(site, question, result):
    if not database.pool or not (settings := config()):
        return
    scope = (site["id"], site["owner_id"], settings[2])
    try:
        with database.pool.connection() as db:
            if not db.execute(
                "SELECT 1 FROM vs_chunks WHERE site_id=%s AND owner_id=%s AND model=%s LIMIT 1",
                scope,
            ).fetchone():
                return
        (vector,) = await embed([question], settings, 5)
        with database.pool.connection() as db:
            matches = db.execute(
                """SELECT digest, 1-(embedding <=> %s::vector) AS similarity
                FROM vs_chunks WHERE site_id=%s AND owner_id=%s AND model=%s
                AND vector_dims(embedding)=%s ORDER BY similarity DESC LIMIT 4""",
                (str(vector), *scope, len(vector)),
            ).fetchall()
    except Exception as exc:
        log.warning(
            "Vector search unavailable (%s). Using keyword results.", type(exc).__name__
        )
        return
    # Resolve only against this request's active snapshot. Never include stale database text.
    active = {key: item for key, _, item in database.chunks(site)}
    for digest, score in matches:
        if score < settings[3] or digest not in active:
            continue
        item = active[digest]
        group = "faqs" if "q" in item else "items"
        rows = result[group]
        if any(
            all(row.get(k) == item.get(k) for k in ("url", "title", "text", "q"))
            for row in rows
        ):
            continue
        if len(rows) < 6:
            rows.append(dict(item, _score=score))
            result["has_sufficient_evidence"] = True
            result["top_score"] = max(result["top_score"], score)
