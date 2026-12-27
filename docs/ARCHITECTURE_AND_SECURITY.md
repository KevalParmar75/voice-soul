# Voice Soul — Architecture, Security Audit & Hackathon Deliverables

> Related docs: [README](../README.md) · [User Guide](USER_GUIDE.md) · [Use-Case Cookbook](USE_CASES.md) · [API Reference](API_REFERENCE.md) · [Offline Benchmark Report](../backend/eval/results.md)

## 1. System Architecture

[Vercel](https://voicesoul.runs-on.dev/) serves Next.js and `/widget.js`. The dashboard and embedded widgets call the FastAPI service on Render over HTTPS. FastAPI manages sessions, checks ownership and stores records in [Supabase PostgreSQL](POSTGRES.md). Sarvam and optional embedding requests originate from the backend.

```text
[Any Website]
  └─ <script src="/widget.js" data-site-id="...">   (Shadow DOM, XSS-safe, MediaRecorder MIME negotiation)
         │
         ▼  POST /api/voice-ask  (rate-limited per IP & per site)
[FastAPI Backend — backend/main.py (Voice Soul API v0.3.0)]
  ├─ 1. Input & Audio Guard     → security.validate_audio_upload / saaras:v4 STT (keyterms) / empty guard
  ├─ 2. Language Detection      → multilingual.detect_script_language + history continuity
  ├─ 3. Prompt-Injection Guard  → retrieval.detect_prompt_injection (blocks override & XML breakouts)
  ├─ 4. Parallel Triage         → mayura:v1 translate-to-EN  ∥  sarvam-prism (System-1 intent/scope)
  ├─ 5. Retrieval              → BM25 plus optional owner-scoped pgvector matches
  |     On a non-English keyword miss, Sarvam can select relevant site records by meaning.
  ├─ 6. Abstention Gate         → returns polite localized abstention + contact if evidence < threshold
  ├─ 7. Grounded Generation     → sarvam-105b-conversations (delimited XML evidence, cacheable prefix, multi-turn)
  ├─ 8. Citation Verification   → retrieval.filter_used_citations (evidence overlap check)
  └─ 9. Speech                 → Bulbul or a saved custom voice, with text fallback
```

### Ingestion Pipeline (`POST /api/sites` & `POST /api/sites/{id}/documents`)
- **URL validation (SSRF-safe):** `security.validate_public_url` resolves DNS and blocks loopback, private, link-local, multicast, reserved, unspecified, and cloud-metadata IPs on the initial request and every redirect hop.
- **Safe HTTP fetching:** `security.safe_httpx_get` enforces manual per-hop redirect validation, a 2 MB response body cap, and strips stale `content-encoding`/`content-length`/`transfer-encoding` headers after `iter_bytes()` decompression to prevent double-decode errors on gzip/br responses.
- **Crawler:** Sitemap-first (`robots.txt` + `/sitemap.xml` + `/sitemap_index.xml` with recursive `<sitemapindex>`) using Scrapling (`Fetcher` / optional `DynamicFetcher`) with `safe_httpx_get` fallback, cross-page boilerplate removal, duplicate content-hash skip, and structural FAQ extraction (`FAQPage` JSON-LD, `<details>`, `<dl>`, question headings).
- **Document AI:** Optional PDF/image uploads (`<= 15 MB`, allowlisted extensions + MIME + magic-byte check) parsed via `POST /doc-ai/v1/job/parse` (polled via `/status` and `/results`) and merged into the site's JSON.
- **Production storage** uses [Supabase PostgreSQL with pgvector](POSTGRES.md). Render hosts the API. Routine deployments reuse the existing database.
- **Local JSON storage:** Atomic temp-file + `fsync` + `os.replace` writes to `backend/data/sites/<site_id>.json` with mtime-aware in-memory caching and non-destructive migration from legacy `sites.json`.

### Frontend Architecture (`frontend/`)
- The frontend uses Next.js 15 App Router, React 19 and Astryx. The theme defaults to light and saves the visitor’s preference locally.
- **Typography:** Loads 9 Anek script variants + `JetBrains Mono` via a direct Google Fonts `<link>` (`frontend/src/lib/fonts.ts`) mapped to `:root` CSS variables, avoiding `next/font/google` build-time failures offline and on Vercel.
- **React 19 / Next.js 15 compatibility:** `frontend/next.config.ts` aliases `@astryxdesign/core/dist/AppShell/appShellActivity.js` to `frontend/src/lib/appShellActivity.tsx` because Next.js 15's bundled React build does not export `React.Activity`.
- The homepage combines a WebGL aurora with a canvas waveform that responds to recording and playback. Reduced motion uses a static background and still waveform.

---

## 2. Security Audit Summary (Implemented & Tested)

| Risk | Status | Mitigation |
| --- | --- | --- |
| SSRF / localhost / cloud metadata crawl | Fixed & tested | `security.validate_public_url` + per-hop `safe_httpx_get` (2 MB cap) |
| Gzip double-decompression crash on crawl | Fixed & tested | `safe_httpx_get` strips stale `content-encoding`/`content-length`/`transfer-encoding` headers |
| Public `/api/voice-ask` abuse / cost drain | Fixed & tested | Sliding-window per-IP (`30/60s`) & per-site (`120/60s`) `RateLimiter` (HTTP 429 + `Retry-After`) |
| Auth brute-force & timing side-channel | Fixed & tested | Per-IP rate limit (`20/300s`) + dummy `scrypt` check on unknown emails |
| Infinite session tokens | Fixed & tested | `SESSION_TTL_HOURS` (default `168`h) expiration + pruning |
| Concurrent JSON corruption | Fixed & tested | Atomic temp write + `fsync` + `os.replace` |
| CORS `*` with `allow_credentials=True` | Fixed & tested | `security.parse_cors_origins` disables credentials when wildcard is used |
| `widget.js` XSS via `data-greeting` / links | Fixed | Rendered via `textContent` + `http(s):` / email validation + color sanitization |
| Malicious document / audio uploads | Fixed & tested | Extension allowlist, magic bytes, MIME checks, size caps (`15 MB` doc / `10 MB` audio), filename sanitisation |
| Prompt injection (query & crawled site) | Fixed & tested | Regex/tag guard + `<website_evidence>` / `<visitor_question>` XML delimiters |
| Private workspace leakage | Fixed | Owner-scoped `GET`/`POST`/`DELETE /api/sites*` with Bearer auth |

---

## 3. Running Tests & Reproducible Benchmarks

```powershell
# Backend unit and regression tests. The pgvector test needs a disposable TEST_POSTGRES_URL.
python -m unittest discover -s backend/tests -v

# Reproducible multilingual benchmark (offline deterministic mode — zero API spend)
python backend/eval/run_eval.py `
  --out-json backend/eval/results.json `
  --out-md backend/eval/results.md

# Optional live end-to-end eval (requires SARVAM_API_KEY)
python backend/eval/run_eval.py --live

# Frontend TypeScript check, production build, and widget syntax check
npx --prefix frontend tsc -p frontend/tsconfig.json --noEmit
npm --prefix frontend run build
node --check frontend/public/widget.js
```

### Latest Verified Offline Benchmark Summary (`backend/eval/results.md`)

Generated `2026-12-25` on `voice-soul-payflow-benchmark` v`1.0` (`25` cases, `mode=offline`; live LLM/TTS metrics `not run (offline mode)`):

| Metric | Value | Detail |
| --- | --- | --- |
| Retrieval Top-1 / Top-3 Hit Rate | **93.8%** | 15/16 cases with `expected_top_title` |
| Retrieval MRR | **0.938** | Mean Reciprocal Rank over 16 cases |
| Abstention Accuracy (guard + BM25) | **92.0%** | TP=7, TN=16, FP=0, FN=2 |
| Prompt-Injection Block Rate | **100.0%** | 3/3 attacks blocked, 0/22 false positives |
| Script Language Detection (pure EN/HI/GU) | **100.0%** | 6/6 Indic script queries (`88.0%` overall; Latin Hinglish/Gujlish maps to `en-IN` offline) |
| Citation Plumbing Validity | **100.0%** | 25/25 valid evidence URLs only |
| Offline Latency (avg / p50 / p95 / max) | **1.202 / 1.137 / 2.056 / 4.109 ms** | Local deterministic retrieval & guard only |

---

## 4. Deployment & Environment Variables

Follow [production deployment](../README.md#production-deployment). Use a single Render API instance with one worker because locks and rate limits are process-local.

**Render backend** (local development uses `backend/.env`)
- `DATABASE_URL` — Supabase session pooler URI. Required on Render. Set `REQUIRE_POSTGRES=1` to enforce database storage elsewhere.
- `EMBEDDING_URL`, `EMBEDDING_MODEL`, `EMBEDDING_API_KEY`, `VECTOR_MIN_SIMILARITY` — [optional semantic search](POSTGRES.md#semantic-search)
- `STUDIO_DAILY_*` — [workspace quotas](STUDIO.md#deployment-and-verification)
- `SARVAM_API_KEY` — Sarvam AI API subscription key (omit for demo mode)
- `PORT` — server port (default `8000`)
- `CORS_ORIGINS` — comma-separated allowed origins (avoid `*` in production)
- `SESSION_TTL_HOURS` — default `168`
- `RETRIEVAL_MIN_SCORE` — default `0.35`
- `MAX_CRAWL_PAGES` — default `25` (clamped `1..50`)
- `ENABLE_BROWSER_FALLBACK` — `false` (enable only if `scrapling[fetchers]` + Playwright are installed)
- `VOICE_ASK_IP_LIMIT` / `VOICE_ASK_IP_WINDOW_SECONDS` — default `30` / `60`
- `VOICE_ASK_SITE_LIMIT` / `VOICE_ASK_SITE_WINDOW_SECONDS` — default `120` / `60`
- `AUTH_IP_LIMIT` / `AUTH_IP_WINDOW_SECONDS` — default `20` / `300`

**Vercel frontend** (local development uses `frontend/.env.local`)
- `NEXT_PUBLIC_API_URL` — deployed HTTPS FastAPI base URL

---

## 5. Known Limitations (Honest Disclosure)
- Rate limiter and mtime caches are **in-memory per process** — multi-worker production deployments should move them to Redis / Postgres.
- Local JSON files (`backend/data/`) are ephemeral on stateless hosts unless mounted to persistent storage or replaced with a database.
- Latin-script code-switched queries (e.g., Hinglish/Gujlish typed without a language pill) rely on the UI selector or Mayura translation during live calls; deterministic offline script detection marks them as `en-IN`.
- `backend/eval` offline mode verifies retrieval, abstention, prompt-injection blocking, URL citation plumbing, and script detection without incurring live LLM/TTS costs; semantic answer faithfulness requires running `--live` with a funded `SARVAM_API_KEY`.
- Live endpoint checks depend on external Sarvam AI API availability and quota.

---

## 6. 3-Minute Hackathon Demo Script
1. Ask the homepage mic about Voice Soul. Open `/demo` for PayFlow India questions about pricing or settlements.
2. In **Quick Builder**, create a widget from a public URL. Choose **Continue in Studio**, select a voice and test the saved assistant. Copy the embed from Widget.
3. **Preview (`/preview/[siteId]`):** Open the preview — show crawled pages, structured summaries, auto-extracted FAQs, and raw JSON.
4. **Intelligence Lab (`/lab`):** Click **Run preset batch (7)** — show EN, HI, GU, Hinglish, unanswerable abstention, human escalation contact handoff, prompt-injection blocking, BM25 scores, citations, and per-stage latency bars live.

## Studio extension

See [Studio architecture and storage](STUDIO.md) for assistant ownership, source isolation, deployment limits and provider handling. The Studio crawler and local upload parser have separate limits from the original Builder.
