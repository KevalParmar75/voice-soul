# Supabase PostgreSQL and pgvector

## Production connections

Vercel serves the frontend and widget. Both call FastAPI on Render. Only the backend connects to Supabase during normal operation. See [production deployment](../README.md#production-deployment) for build commands and environment settings.

In Supabase, open **Connect** and copy the **Session pooler** URI on port `5432`. Replace the password placeholder with the URL-encoded database password and append `?sslmode=require` (or `&sslmode=require` if the URI already has parameters). Set this URI as `DATABASE_URL` on Render. Never put it in a public frontend variable.

For a fresh database, start the API with a role that can initialize the schema and access the tables. Startup enables pgvector and row-level security without client policies. Check `GET /api/health` for `"storage": "postgres"`. A missing database URL on Render or a failed database initialization stops startup. For an existing Supabase deployment, keep the same database and skip the JSON importer.

## One-time migration from local JSON

Follow these steps only when moving existing Voice Soul files into an empty Supabase database. Back up the running instance before any restart or deployment. Render's temporary filesystem can disappear during either operation.

1. Pause writes to the existing site. Copy the complete data directory from the running backend to private storage. Include users.json, sessions.json, sites/, usage/ and voices/ where present. Verify the backup opens and compare counts with the running app. Treat it as sensitive. Never commit it, place it in public assets or print it to build logs. If the current instance has already lost its files, only an existing backup can restore them.
2. Prepare a dedicated Supabase database and copy its session pooler URI as above. Keep the old service unchanged until the import is verified.
3. On a trusted workstation, install `backend/requirements.txt` and set `DATABASE_URL` in the shell to that URI. From `backend`, run the following command before starting the new API.

```sh
python import_data.py /private/backup/data
```

The command initializes the schema and imports in a single data transaction. It requires users.json and rejects nonempty destinations other than built-in demos. Session identifiers become SHA-256 digests. Orphaned sessions are skipped. sites.json is read only if sites/ is absent to avoid restoring deleted legacy records. Unknown owners and duplicate assistant IDs abort the import. Verify the printed counts. The backup is untouched. Do not auto-run the import on every deploy.

4. Set the same Supabase URI on Render. Keep the same Sarvam organization for existing custom voices. Follow the [deployment steps](../README.md#production-deployment) and use one API worker and one instance.
5. Check /api/health for storage=postgres. Sign in with a migrated account, compare assistants, sources, usage and voice profiles, and test an existing embed. Restart the new service and verify again before reopening writes. Retain the private backup until verified. Restrict external database access when done. Test database restores periodically.

## Storage

The API runs `CREATE EXTENSION IF NOT EXISTS vector` at startup. See [database.py](../backend/database.py) for the schema.

- vs_records stores JSONB per user, session, workspace usage and private voice registry. The user email index enforces uniqueness.
- vs_sites stores each assistant, its owner, audit log, sources and configuration. Original IDs and widget snippets remain valid.
- vs_chunks stores active content per assistant and text digest, with a composite owner and site foreign key. Disabling, excluding or deleting content removes obsolete rows in the same transaction. Identical active text shares one vector within an assistant. Assistant deletion cascades. Editing an unrelated setting preserves existing vectors.

Local development without DATABASE_URL still uses backend/data. Switching between modes does not synchronize data. The API only initializes PostgreSQL during its normal FastAPI lifespan. Leave lifespan enabled.

## Semantic search

PostgreSQL stores vectors. An embedding model generates them. By default the system keeps the existing BM25 and multilingual fallback. To enable semantic retrieval, configure these backend variables together.

| Variable | Meaning |
| --- | --- |
| EMBEDDING_URL | Full HTTPS URL of a trusted OpenAI-compatible embeddings endpoint |
| EMBEDDING_MODEL | Multilingual model identifier supporting batches of 16 and the site's languages |
| EMBEDDING_API_KEY | Bearer key if required by that endpoint |
| VECTOR_MIN_SIMILARITY | Minimum cosine similarity, initially 0.55. Tune against representative questions and unrelated queries. |

Enabling this sends active chunk text and visitor questions to the configured service and can incur charges, including an initial backfill of existing assistants and demos. Confirm privacy and billing terms first. No new model is downloaded. Use a stable versioned model ID. A URL or model change triggers a new backfill.

A background worker polls for missing embeddings and retries failed batches after a minute. The API retrieves exact cosine matches inside the current owner and assistant scope, resolves matches against the active source snapshot and supplements keyword results. Model or API failures leave keyword search available. No approximate index is required at current scale. A larger installation should benchmark [pgvector indexing options](https://github.com/pgvector/pgvector) and move the worker and locks out of the API process.

Check embeddings_configured on /api/health and verify actual coverage in Postgres. Configuration alone does not prove the provider works. After a model change group by model fingerprint to check remaining old rows.

```sql
SELECT model, count(*) AS chunks, count(embedding) AS embedded
FROM vs_chunks GROUP BY model;
```

For integration tests set TEST_POSTGRES_URL to a **disposable empty database** distinct from DATABASE_URL and run `python -m unittest discover -s tests` from backend. The test leaves fixture records in that database. It uses real pgvector operations and deterministic test vectors without external AI charges.
