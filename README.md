# Voice Soul

**One `<script>` tag that gives any website a grounded, multilingual Indic voice assistant** — powered end-to-end by **Sarvam AI** (`saaras:v4`, `mayura:v1`, `sarvam-prism`, `sarvam-105b`, `sarvam-105b-conversations`, `bulbul:v4-flash`, and Document AI).

Visitors tap a floating button, ask a question by voice or text in **11 languages** (10 Indian languages and English) (plus code-switched Hinglish/Gujlish), and hear a concise, cited answer spoken back in their own language — with zero CSS conflicts thanks to Shadow DOM isolation.

Built for the **Sarvam AI Year-End Hackathon (Open Initiative Track)** by **Keval Parmar**.

---

## Documentation

**Deploying on Render?** [Back up and migrate to Postgres before redeploying](docs/POSTGRES.md). Set server-side `DATABASE_URL` for durable application storage and configure a multilingual embedding endpoint for pgvector search.

[Studio setup, API and deployment](docs/STUDIO.md) covers Content, Voice Identity, Agent and Widget Studio, daily usage limits and storage. [Custom voices](docs/STUDIO.md#custom-voices) support recording, spoken consent, multilingual preview and workspace-wide revocation through Sarvam Instant Voice Cloning.

| Guide | What it covers |
| --- | --- |
| **[User Guide](docs/USER_GUIDE.md)** | Step-by-step walkthrough: creating a private widget, sitemap crawling, Document AI uploads, previewing JSON, embedding on HTML/Next.js/React, Intelligence Lab, and troubleshooting. |
| **[Use-Case Cookbook](docs/USE_CASES.md)** | Practical blueprints (handicraft shop, clinic, D2C food, coaching, SaaS docs, portfolio) showing what context to add so your voice assistant answers accurately. |
| **[API Reference](docs/API_REFERENCE.md)** | Complete REST contract matching `backend/main.py` (auth, rate limits, request/response schemas, `curl` examples, and per-site JSON format). |
| **[Architecture & Security](docs/ARCHITECTURE_AND_SECURITY.md)** | Pipeline design, SSRF/prompt-injection/upload audit, test & benchmark instructions, frontend build notes, limitations, and 3-minute demo script. |
| **[Offline Benchmark Report](backend/eval/results.md)** | Auto-generated evaluation report from `backend/eval/run_eval.py` (25 multilingual & adversarial cases). |

---

## Key Features

- **One-line Shadow DOM embed (`widget.js`):** Zero style leakage onto host pages, XSS-safe DOM rendering (`textContent` + URL validation), `MediaRecorder` MIME negotiation, 30-second recording cap, request cancellation, multi-turn history (last 6 turns), contact handoff chips, and graceful TTS fallback (never drops a text answer if speech synthesis fails).
- **Private workspaces + public runtime:** Email/password accounts use salted `scrypt` hashing and expiring Bearer tokens (`SESSION_TTL_HOURS`, default `168`h). Only the owner can inspect, upload documents to, preview, or delete their widgets, while `POST /api/voice-ask` stays publicly callable for visitors on embedded sites.
- **Sitemap-first, page-wise crawler:** Discovers URLs from `robots.txt`, `/sitemap.xml`, and nested `<sitemapindex>` files; fetches via Scrapling with `safe_httpx_get` fallback; removes cross-page boilerplate; skips duplicate content hashes; and detects FAQs structurally (`FAQPage` JSON-LD, `<details>`, `<dl>`, question headings).
- **Document AI ingestion:** Attach PDFs or images (`<= 15 MB`, validated by extension, MIME type, and magic bytes) to an existing widget to extract text via Sarvam Document AI and merge it directly into the site's JSON knowledge base.
- **Hybrid BM25 retrieval & guardrails:** Field-weighted BM25 across English and Indic scripts with transliterated EN/HI/GU aliases, brand-token filtering, duplicate suppression, configurable abstention threshold (`RETRIEVAL_MIN_SCORE`), XML-delimited evidence, prompt-injection blocking, and post-generation citation verification.
- **Multilingual intelligence:** Unicode script detection (including Marathi disambiguation in Devanagari), conversation-turn language continuity, automatic language-matched `bulbul:v4-flash` speaker selection, and localized abstention/guard messages.
- **Voice Soul Intelligence Lab (`/lab`):** Interactive QA console to run single questions or a 7-case multilingual & adversarial batch against any widget, inspecting transcripts, translated queries, BM25 scores, citations, intent, abstention/injection flags, per-stage latency bars, and raw JSON.

---

## Sarvam AI Stack

| Capability | Model / Endpoint | Where it's used |
| --- | --- | --- |
| Speech-to-Text (STT) | `saaras:v4` (`POST /speech-to-text`, `mode="transcribe"`) | Transcribes visitor audio with optional site-specific `keyterms` prompting (up to 50 terms, <= 64 chars each; auto-retries without keyterms on error). |
| Cross-lingual Translation | `mayura:v1` (`POST /translate`, `mode="modern-colloquial"`) | Translates non-English queries to `en-IN` in parallel with Prism triage to boost retrieval against English websites. |
| System-1 Triage & Guardrail | `sarvam-prism` (`POST /v2/systemone`) | Fast scope check, intent classification (`info`, `pricing`, `contact`, `support`, `off_topic`), and human-escalation detection (`needs_human`). |
| Page Structuring | `sarvam-105b` (`POST /v2/chat/completions`) | Normalizes each crawled page or Document AI output into deduplicated JSON (`title`, `category`, `summary`, `key_points`, `keywords`, `faqs`). |
| Voice Q&A Generation | `sarvam-105b-conversations` (`POST /v2/chat/completions`) | Generates 1–3 spoken-friendly sentences using a cacheable site prefix, XML-delimited evidence, multi-turn history, and strict `[ABSTAIN]` protocol. |
| Text-to-Speech (TTS) | `bulbul:v4-flash` (`POST /text-to-speech`) | Synthesizes base64 WAV audio using language-matched speakers (`multilingual.resolve_speaker`). |
| Document Parsing | Document AI (`POST /doc-ai/v1/job/parse`) | Asynchronous PDF/image parsing polled via `/status` and `/results` for widget brochure/doc uploads. |

---

## Architecture Overview

```text
Host Website
  └─ <script src=".../widget.js" data-site-id="...">   (Shadow DOM, XSS-safe, EN + 9 Indic languages)
         │
         ▼  POST /api/voice-ask  (sliding-window rate limit per IP & per site)
FastAPI Backend (backend/main.py — Voice Soul API v0.3.0)
  ├─ 1. Audio/Text Validation   → size/MIME checks + Saaras v4 STT (keyterms) + empty-audio guard
  ├─ 2. Language Detection      → Unicode script + Marathi hints + history continuity
  ├─ 3. Prompt-Injection Guard  → blocks instruction overrides & XML tag breakouts before LLM
  ├─ 4. Parallel Triage         → Mayura translate-to-EN  ∥  Sarvam Prism (intent / scope / needs_human)
  ├─ 5. Weighted BM25 Retrieval → EN/HI/GU aliases, brand filter, dedupe, RETRIEVAL_MIN_SCORE gate
  |     On a non-English keyword miss, Sarvam can select relevant site records by meaning.
  ├─ 6. Abstention Gate         → polite localized fallback + contact links when evidence is weak
  ├─ 7. Grounded Generation     → sarvam-105b-conversations (XML evidence + [ABSTAIN] + multi-turn)
  ├─ 8. Citation Verification   → retrieval.filter_used_citations (evidence-matched URLs only)
  └─ 9. Graceful Voice Output   → bulbul:v4-flash (preserves text answer even if TTS fails)
```

Ingestion runs through `POST /api/sites` (SSRF-safe sitemap crawler or pasted text) and `POST /api/sites/{site_id}/documents` (Document AI upload), persisting assistants and searchable chunks in PostgreSQL, with JSON files available for local development.

---

## Application Routes

| Route | Access | Purpose |
| --- | --- | --- |
| `/` | Public | Voice demo, 11-language greeting preview, Gujarati conversation, use cases and installation preview. |
| `/studio` | Signed-in | Manage assistants, sources, voice profiles, agent behavior, widget previews, deployment and usage. |
| `/builder` | Signed-in | 3-column widget workspace: widget list (left), unified Content & style form + Document AI upload (center), live preview link & embed snippet (right). |
| `/docs` | Public | Copy-ready install guide (HTML, Next.js, React / Vite) and script tag attribute reference. |
| `/lab` | Public (demo) / Signed-in (own widgets) | Voice Soul Intelligence Lab: single query or 7-case batch probe with scores, citations, flags, stage latency bars, and raw JSON. |
| `/demo` | Public | PayFlow India sandbox embedding `/widget.js` live. |
| `/login` | Public | Dedicated Sign In / Create Account page. |
| `/preview/[siteId]` | Owner (or demo) | Live preview of an indexed widget with its pages, summaries, auto-extracted FAQs, and raw JSON. |

---

## Supported Languages & Default Voices

`en-IN` (English · `ishita_en_customer`), `hi-IN` (हिन्दी · `roopa_hi_conversational`), `gu-IN` (ગુજરાતી · `pooja_gu_customer`), `ta-IN` (தமிழ் · `nila_ta_customer`), `te-IN` (తెలుగు · `sravani_te_companion`), `kn-IN` (ಕನ್ನಡ · `sahana_kn_customer`), `bn-IN` (বাংলা · `arnab_bn_conversation`), `mr-IN` (मराठी · `ishita_mr_conversational`), `ml-IN` (മലയാളം · `anagha_ml_companion`), `pa-IN` (ਪੰਜਾਬੀ · `anand_pa_conversation`), `od-IN` (Odia / ଓଡ଼ିଆ · `ipsita_or_customer`).

When a visitor speaks or types in a different language than the widget's configured default voice, `multilingual.resolve_speaker()` automatically switches to a compatible `bulbul:v4-flash` speaker (keeping `_enhi_` voices for Hindi/English).

---

## Repository Layout

```text
voice-soul/
├── backend/
│   ├── main.py              # FastAPI app (v0.3.0), routes, rate limits, voice pipeline
│   ├── sarvam_client.py     # Pooled retry-backed Sarvam AI client (STT/Translate/Prism/LLM/TTS/Doc AI)
│   ├── extractor.py         # SSRF-safe sitemap-first Scrapling/httpx crawler + FAQ detector
│   ├── retrieval.py         # Weighted BM25, Indic aliases, injection guard, citation filter
│   ├── multilingual.py      # Script detection, history continuity, speaker mapping, localized fallbacks
│   ├── security.py          # URL/SSRF guard, safe_httpx_get, RateLimiter, upload & CORS checks
│   ├── auth.py              # scrypt auth, expiring Bearer sessions, mtime-cached atomic JSON
│   ├── store.py             # Site storage, JSON compatibility and default demos
│   ├── requirements.txt
│   ├── .env.example
│   ├── eval/                # benchmark_dataset.json, run_eval.py, results.json, results.md
│   └── tests/               # 32 unit & regression tests (retrieval, pipeline, security, eval)
├── frontend/
│   ├── public/widget.js     # Standalone Shadow DOM embed script
│   ├── src/app/             # Next.js 15 App Router pages (/, /builder, /docs, /lab, /demo, /login, /preview/[siteId])
│   ├── src/components/      # Astryx-powered UI components + animated waveform + Intelligence Lab
│   ├── src/lib/             # Google Fonts link config & Next 15 React.Activity shim
│   ├── next.config.ts
│   └── .env.example
└── docs/
    ├── USER_GUIDE.md
    ├── API_REFERENCE.md
    └── ARCHITECTURE_AND_SECURITY.md
```

---

## Quickstart (Run Locally)

### Prerequisites

- **Python 3.11+** (tested on Python 3.12)
- **Node.js 20+** and `npm`
- Optional: a **Sarvam AI API key** (`SARVAM_API_KEY`). If left blank, the backend runs in **demo mode** (fallback retrieval summaries, no live STT/Translate/Prism/TTS/Document AI calls).

### 1. Backend (FastAPI)

**Windows (PowerShell):**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Edit .env and add SARVAM_API_KEY (or leave blank for demo mode)
uvicorn main:app --reload --port 8000
```

**macOS / Linux:**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn main:app --reload --port 8000
```

Optional SPA / JS-rendered crawling fallback:

```bash
pip install "scrapling[fetchers]" && scrapling install
```

Then set `ENABLE_BROWSER_FALLBACK=true` in `backend/.env`.

### 2. Frontend (Next.js 15 + Astryx)

**Windows (PowerShell):**

```powershell
cd frontend
npm install
copy .env.example .env.local
npm run dev
```

**macOS / Linux:**

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open `http://localhost:3000`. Verify backend health at `http://localhost:8000/api/health`.

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Default | Description |
| --- | --- | --- |
| `SARVAM_API_KEY` | *(unset → demo mode)* | Sarvam AI `api-subscription-key` for STT, Translate, Prism, Chat, TTS, and Document AI. |
| `PORT` | `8000` | Port used when starting Uvicorn. |
| `CORS_ORIGINS` | `*` | Comma-separated allowed origins (e.g. `https://your-app.vercel.app`). Credentials are automatically disabled if `*` is used. |
| `MAX_CRAWL_PAGES` | `25` | Maximum pages crawled per site (clamped to `1..50`). |
| `ENABLE_BROWSER_FALLBACK` | `false` | Enables Scrapling `DynamicFetcher` for JS-heavy SPAs when `scrapling[fetchers]` is installed. |
| `SESSION_TTL_HOURS` | `168` | Bearer session lifetime in hours (7 days default). |
| `RETRIEVAL_MIN_SCORE` | `0.35` | Minimum BM25 score required before passing evidence to the LLM. |
| `VOICE_ASK_IP_LIMIT` / `VOICE_ASK_IP_WINDOW_SECONDS` | `30` / `60` | Per-IP rate limit on `POST /api/voice-ask`. |
| `VOICE_ASK_SITE_LIMIT` / `VOICE_ASK_SITE_WINDOW_SECONDS` | `120` / `60` | Per-site rate limit on `POST /api/voice-ask`. |
| `AUTH_IP_LIMIT` / `AUTH_IP_WINDOW_SECONDS` | `20` / `300` | Per-IP rate limit on `/api/auth/register` and `/api/auth/login`. |

### Frontend (`frontend/.env.local`)

| Variable | Default | Description |
| --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Base URL of the FastAPI backend (use HTTPS in production). |

---

## Embed Example

After creating a widget in `/builder`, paste the generated tag right before `</body>`:

```html
<script
  src="https://your-widget-host/widget.js"
  data-site-id="YOUR_SITE_ID"
  data-api-url="https://your-api-host"
  data-langs="en-IN,hi-IN,gu-IN"
  data-theme-color="#FF8A2A"
  data-position="bottom-right"
  data-greeting="Hi! Ask me anything about this website."
  async
></script>
```

See [docs/USER_GUIDE.md](docs/USER_GUIDE.md) for Next.js (`next/script`), React / Vite, and all attribute options.

---

## Testing & Reproducible Benchmark

### Automated Test Suite

```powershell
# Backend unit & regression tests (retrieval, multilingual, pipeline, security, gzip decoding, eval)
python -m unittest discover -s backend/tests -v

# Frontend TypeScript check & production build
cd frontend
npx tsc --noEmit
npm run build

# Widget syntax check
node --check public/widget.js
```

Latest verified status: **32/32 backend tests passing**, `tsc --noEmit` exit `0`, `next build` exit `0`, `node --check widget.js` exit `0`.

### Reproducible Multilingual Benchmark

```powershell
# Offline deterministic benchmark (zero API spend)
python backend/eval/run_eval.py `
  --out-json backend/eval/results.json `
  --out-md backend/eval/results.md

# Optional live end-to-end eval (requires SARVAM_API_KEY)
python backend/eval/run_eval.py --live
```

Latest measured **offline deterministic** results (`backend/eval/results.md`, 25 cases on `demo-payflow` — live LLM/TTS metrics are `not run (offline mode)`):

| Metric | Result | Detail |
| --- | --- | --- |
| Retrieval Top-1 / Top-3 Hit Rate | **93.8%** | 15/16 cases with `expected_top_title` |
| Retrieval MRR | **0.938** | Mean Reciprocal Rank over 16 cases |
| Abstention Accuracy (guard + BM25) | **92.0%** | TP=7, TN=16, FP=0, FN=2 |
| Prompt-Injection Block Rate | **100.0%** | 3/3 attacks blocked, 0/22 false positives |
| Script Language Detection (pure EN/HI/GU) | **100.0%** | 6/6 non-Latin Indic queries (`88.0%` overall; Latin Hinglish/Gujlish maps to `en-IN` offline) |
| Citation Plumbing Validity | **100.0%** | 25/25 valid evidence URLs only |
| Offline Latency (avg / p50 / p95 / max) | **1.202 / 1.137 / 2.056 / 4.109 ms** | Local deterministic retrieval & guard only |

---

## Deployment Overview

- **Frontend (Vercel):** Set Root Directory to `frontend` and configure `NEXT_PUBLIC_API_URL` to your HTTPS backend URL. Fonts load directly via Google Fonts `<link>` (see `frontend/src/lib/fonts.ts`) to avoid `next/font/google` build issues.
- **Backend (Render / Railway / Fly.io):** Set Root Directory to `backend`, start command `uvicorn main:app --host 0.0.0.0 --port $PORT`, and configure `SARVAM_API_KEY` plus an explicit `CORS_ORIGINS` list (avoid `*` in production).
- **HTTPS / Mixed Content:** Browsers block `http://localhost` scripts and API calls from `https://` websites. Always serve both `widget.js` and the FastAPI backend over HTTPS when embedding on live sites.
- **Secrets & data:** `.gitignore` excludes `.env`, `.env.*` (except `.env.example`), and `backend/data/`. Never commit API keys, session files, or user site stores.

---

## Known Limitations

- Rate limits and mtime caches are in-memory per process; multi-worker deployments should back them with Redis or Postgres.
- Local JSON files (`backend/data/`) are ephemeral on serverless or free-tier hosts unless backed by a persistent disk or database.
- Pure Unicode script detection labels Latin-script code-switched text (Hinglish/Gujlish) as `en-IN` when no language is selected; live calls rely on Mayura translation and `saaras:v4` STT.
- Offline benchmarks verify retrieval, abstention threshold, injection blocking, script detection, and citation URL plumbing — run `--live` with a funded `SARVAM_API_KEY` to evaluate end-to-end LLM faithfulness and TTS latency.

---

## Credits & Attribution

© 2026 Keval Parmar. All rights reserved.  
Built with **Sarvam AI** and **Astryx**.
