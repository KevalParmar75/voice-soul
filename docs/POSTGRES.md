# PostgreSQL and pgvector on Render

## Supabase database with a Render backend

Back up the live data first as described below. Use a dedicated Supabase project instead of creating a Render database. In Supabase open Connect and copy the **Session pooler** URI (port 5432). Replace the password placeholder with your URL-encoded database password. Append `?sslmode=require` or use `&sslmode=require` if there are already query parameters. Use this URL for both the importer and the Render backend. The Render internal and external URL distinction below applies only to Render-hosted Postgres.

Use the default pooler database owner for setup and runtime. Startup enables the vector extension, creates the tables and enables row-level security with no client policies. Keep these tables private. No frontend Supabase keys are required. On Render, add DATABASE_URL under the backend service's Environment tab and choose Save only until the backup and import are verified. Deploy the new code and check /api/health for storage=postgres.

## Before the first deployment

**Back up the currently running service before triggering any redeploy, restart or environment change.** Render's ephemeral disk can disappear on all three. Check whether backend/data actually contains production data or sits on an existing persistent disk. If the deployed version already uses another database, back that up separately. The importer handles Voice Soul JSON only.

1. Pause writes to the existing site. Copy the complete data directory from the running backend to private storage. Include users.json, sessions.json, sites/, usage/ and voices/ where present. Verify the backup opens and compare counts with the running app. Treat it as sensitive. Never commit it, place it in public assets or print it to build logs. If the current instance has already lost its files, only an existing backup can restore them.
2. Create a durable Render Postgres database in the API's region. Choose a plan with suitable retention and backups. [Free Render databases expire after 30 days](https://render.com/docs/free). A persistent database is independent of the web service deployment.
3. From a trusted workstation with the backup, install backend/requirements.txt and set DATABASE_URL in the shell to the database's **external** connection URL with TLS. Use a restricted network allowlist. From backend run the following command **before starting the new API**. Skip it only for a fresh installation.

```sh
python import_data.py /private/backup/data
```

The command initializes the schema and imports in a single data transaction. It requires users.json and rejects nonempty destinations other than built-in demos. Session identifiers become SHA-256 digests. Orphaned sessions are skipped. sites.json is read only if sites/ is absent to avoid restoring deleted legacy records. Unknown owners and duplicate assistant IDs abort the import. Verify the printed counts. The backup is untouched. Do not auto-run the import on every deploy.

4. Set DATABASE_URL on the backend service to the **internal** Render connection URL. Keep the same SARVAM_API_KEY organization for existing custom voices. Do not expose these values to Next.js. Deploy with backend as root, build command `pip install -r requirements.txt`, start command `uvicorn main:app --host 0.0.0.0 --port $PORT --workers 1`. Use one instance because existing configuration and quota locks are process-local. Render startup refuses missing DATABASE_URL. Set REQUIRE_POSTGRES=1 for that protection on other hosts. A connection or schema error stops startup.
5. Check /api/health for storage=postgres. Sign in with a migrated account, compare assistants, sources, usage and voice profiles, and test an existing embed. Restart the new service and verify again before reopening writes. Retain the private backup until verified. Restrict external database access when done. Test database restores periodically.

## Storage

The API enables [pgvector on Render](https://render.com/docs/postgresql-extensions) with `CREATE EXTENSION IF NOT EXISTS vector`. Initialize with the database owner if the application role cannot enable extensions. The schema is defined in backend/database.py.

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
