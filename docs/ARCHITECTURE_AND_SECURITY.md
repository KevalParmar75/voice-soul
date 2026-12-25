# Voice Soul — Architecture, Security Audit & Hackathon Deliverables

## 1. System Architecture

```text
[Any Website]
  └─ <script src="/widget.js" data-site-id="...">   (Shadow DOM, XSS-safe, MediaRecorder MIME negotiation)
         │
         ▼  POST /api/voice-ask  (rate-limited per IP & per site)
[FastAPI Backend — backend/main.py]
  ├─ 1. Input & Audio Guard     → security.validate_audio_upload / empty STT guard
  ├─ 2. Language Detection      → multilingual.detect_script_language + history continuity
  ├─ 3. Prompt-Injection Guard  → retrieval.detect_prompt_injection (blocks override & XML breakouts)
  ├─ 4. Parallel Triage         → mayura:v1 translate-to-EN  ∥  sarvam-prism (~44ms System-1 intent/scope)
  ├─ 5. Weighted BM25 Retrieval → retrieval.retrieve (EN/HI/GU aliases, brand filter, dedupe, threshold)
  ├─ 6. Abstention Gate         → returns polite localized abstention + contact if evidence < threshold
  ├─ 7. Grounded Generation     → sarvam-105b-conversations (delimited XML evidence, cacheable prefix, multi-turn)
  ├─ 8. Citation Verification   → retrieval.filter_used_citations (evidence overlap check)
  └─ 9. Graceful Voice Output   → bulbul:v4-flash (language-matched speaker; never drops text on TTS failure)
```

### Ingestion Pipeline (`POST /api/sites` & `POST /api/sites/{id}/documents`)
- **URL validation (SSRF-safe):** `security.validate_public_url` resolves DNS and blocks loopback, private, link-local, multicast, reserved, and cloud-metadata IPs on initial request and every redirect hop.
- **Crawler:** Sitemap-first (`robots.txt` + `/sitemap.xml` + `<sitemapindex>`) with Scrapling/httpx fallback, cross-page boilerplate removal, duplicate content-hash skip, and structural FAQ extraction (`FAQPage` JSON-LD, `<details>`, `<dl>`, question headings).
- **Document AI:** Optional PDF/image uploads (`<= 15 MB`, allowlisted extensions + magic-byte check) parsed via `POST /doc-ai/v1/job/parse`.
- **Per-site JSON storage:** Atomic temp-file + `os.replace` writes to `backend/data/sites/<site_id>.json` with mtime-aware in-memory caching.

---

## 2. Security Audit Summary (Implemented & Tested)

| Risk | Status | Mitigation |
| --- | --- | --- |
| SSRF / localhost / cloud metadata crawl | Fixed & tested | `security.validate_public_url` + per-hop `safe_httpx_get` (2 MB cap) |
| Public `/api/voice-ask` abuse / cost drain | Fixed & tested | Sliding-window per-IP & per-site `RateLimiter` (HTTP 429 + `Retry-After`) |
| Auth brute-force & timing side-channel | Fixed & tested | Per-IP rate limit + dummy `scrypt` check on unknown emails |
| Infinite session tokens | Fixed & tested | `SESSION_TTL_HOURS` (default 168h) expiration + pruning |
| Concurrent JSON corruption | Fixed & tested | Atomic temp write + `fsync` + `os.replace` |
| CORS `*` with `allow_credentials=True` | Fixed & tested | `security.parse_cors_origins` disables credentials when wildcard is used |
| `widget.js` XSS via `data-greeting` / links | Fixed | Rendered via `textContent` + `http(s):` / email validation |
| Malicious document / audio uploads | Fixed & tested | Extension allowlist, magic bytes, MIME checks, size caps, filename sanitisation |
| Prompt injection (query & crawled site) | Fixed & tested | Regex/tag guard + `<website_evidence>` / `<visitor_question>` XML delimiters |
| Private workspace leakage | Fixed | Owner-scoped `GET`/`POST`/`DELETE /api/sites*` with Bearer auth |

---

## 3. Running Tests & Reproducible Benchmarks

```powershell
# All automated unit & regression tests
e:\sarvam\backend\.venv\Scripts\python.exe -m unittest discover -s e:\sarvam\backend\tests -v

# Reproducible multilingual benchmark (offline deterministic mode — zero API spend)
e:\sarvam\backend\.venv\Scripts\python.exe e:\sarvam\backend\eval\run_eval.py `
  --out-json e:\sarvam\backend\eval\results.json `
  --out-md e:\sarvam\backend\eval\results.md

# Optional live end-to-end eval (requires SARVAM_API_KEY)
e:\sarvam\backend\.venv\Scripts\python.exe e:\sarvam\backend\eval\run_eval.py --live

# Frontend TypeScript check
e:\sarvam\frontend\node_modules\.bin\tsc.cmd -p e:\sarvam\frontend\tsconfig.json --noEmit
```

---

## 4. Deployment & Environment Variables

**Backend (`backend/.env`):**
- `SARVAM_API_KEY` — Sarvam AI API subscription key
- `CORS_ORIGINS` — comma-separated allowed origins (avoid `*` in production)
- `SESSION_TTL_HOURS` — default `168`
- `RETRIEVAL_MIN_SCORE` — default `0.35`
- `MAX_CRAWL_PAGES` — default `25`
- `ENABLE_BROWSER_FALLBACK` — `false` (enable only if `scrapling[fetchers]` + Playwright are installed)

**Frontend (`frontend/.env.local`):**
- `NEXT_PUBLIC_API_URL` — deployed HTTPS FastAPI base URL

---

## 5. Known Limitations (Honest Disclosure)
- Rate limiter and mtime caches are **in-memory per process** — multi-worker production deployments should move them to Redis / Postgres.
- Latin-script code-switched queries (e.g., Hinglish/Gujlish typed without a language pill) rely on the UI selector or Mayura translation during live calls; deterministic offline script detection marks them as `en-IN`.
- `backend/eval` offline mode verifies retrieval, abstention, prompt-injection blocking, URL citation plumbing, and script detection without incurring live LLM/TTS costs; semantic answer faithfulness requires running `--live` with a funded `SARVAM_API_KEY`.
- `python-dotenv` / `SARVAM_API_KEY` live endpoint checks depend on external Sarvam API availability.

---

## 6. 3-Minute Hackathon Demo Script
1. **Landing (`/`):** Show the morphing multilingual ASCII **VOICE** background, tap the hero mic, ask *"What are PayFlow's UPI fees?"* in Hindi or Gujarati — show transcript, spoken teal reply, and zero flicker.
2. **Builder (`/builder`):** Sign in → show private 3-column workspace, add a URL (sitemap-first crawler) or attach a PDF via **Document AI**, copy the 1-line `<script>` tag.
3. **Preview (`/preview/[siteId]`):** Open the tabbed view — show crawled pages, structured summaries, auto-extracted FAQs, and raw JSON.
4. **Intelligence Lab (`/lab`):** Click **Run benchmark suite** — show EN, HI, GU, Hinglish, unanswerable abstention, human escalation contact handoff, prompt-injection blocking, BM25 scores, citations, and per-stage latency bars live!
