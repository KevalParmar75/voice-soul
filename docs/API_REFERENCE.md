# Voice Soul — API Reference

Base URL (local): `http://localhost:8000`  
OpenAPI / Swagger UI: `http://localhost:8000/docs`  
Service: `Voice Soul API` v`0.3.0` (`backend/main.py`)

The live frontend and widget run on Vercel. Use the Render service origin as the API base URL. Its `/docs` serves FastAPI Swagger UI, while [the website’s `/docs`](https://voicesoul.runs-on.dev/docs) explains widget installation. See [deployment](../README.md#production-deployment) and the [user guide](USER_GUIDE.md).

---

## Authentication

Private workspace endpoints require a Bearer session token returned by `/api/auth/register` or `/api/auth/login`:

```http
Authorization: Bearer <token>
```

- Passwords are hashed with salted `scrypt` (`n=2^14, r=8, p=1`).
- Tokens expire after `SESSION_TTL_HOURS` (default `168` hours / 7 days) and are automatically pruned on lookup.
- Missing, invalid, or expired tokens return `401 Unauthorized`.

## Rate Limits & Errors

Sliding-window rate limits are enforced in memory per process. Exceeding a limit returns **`429 Too Many Requests`** with a `Retry-After` header (seconds):

| Scope | Default Limit | Env Overrides | Applies To |
| --- | --- | --- | --- |
| Auth per IP | `20` req / `300`s | `AUTH_IP_LIMIT`, `AUTH_IP_WINDOW_SECONDS` | `POST /api/auth/register`, `POST /api/auth/login` |
| Voice per IP | `30` req / `60`s | `VOICE_ASK_IP_LIMIT`, `VOICE_ASK_IP_WINDOW_SECONDS` | `POST /api/voice-ask` |
| Voice per site | `120` req / `60`s | `VOICE_ASK_SITE_LIMIT`, `VOICE_ASK_SITE_WINDOW_SECONDS` | `POST /api/voice-ask` |

Error responses use FastAPI's standard JSON body:

```json
{ "detail": "Human-readable error message" }
```

Common status codes: `400` (validation/SSRF/upload error), `401` (auth required or invalid credentials), `403` (not site owner), `404` (site not found), `429` (rate limited), `502` (upstream Sarvam STT or Document AI failure).

---

## System & Public Demo Endpoints

### `GET /api/health`

Shows the storage mode and provider configuration. Local JSON mode returns `"storage": "files"`. The following example uses Supabase without an embedding provider. Configuration flags do not test live provider access.

**Response (`200 OK`):**

```json
{
  "status": "ok",
  "sarvam_configured": true,
  "storage": "postgres",
  "embeddings_configured": false
}
```

### `GET /api/demo-site`

Returns public metadata for the seeded `demo-payflow` sandbox site (no auth required).

**Response (`200 OK`):**

```json
{
  "id": "demo-payflow",
  "name": "PayFlow India",
  "url": "https://payflow.example.in",
  "description": "Instant UPI, payout automation, and GST-ready invoicing for Indian SMEs.",
  "languages": ["en-IN", "hi-IN", "ta-IN", "te-IN", "kn-IN", "bn-IN", "od-IN"],
  "voice": "ishita_en_customer",
  "greeting": "Namaste! Ask me anything about PayFlow pricing, UPI settlements, or API integration.",
  "theme_color": "#ea580c",
  "position": "bottom-right",
  "is_public_demo": true,
  "chunk_count": 5
}
```

---

## Authentication Endpoints

### `POST /api/auth/register`

Creates a new user account and immediately issues a session token. **Rate limited (auth per IP).**

**Request (`application/json`):**

| Field | Type | Constraints | Description |
| --- | --- | --- | --- |
| `email` | `string` | Required, 3–254 chars, valid email | Stored lowercased and trimmed. |
| `password` | `string` | Required, 6–256 chars | Hashed with salted `scrypt`. |
| `name` | `string` | Optional, max 120 chars | Defaults to the local part of `email`. |

**Response (`200 OK`):**

```json
{
  "token": "<urlsafe-token>",
  "user": {
    "id": "usr_a1b2c3d4e5f6",
    "email": "you@example.com",
    "name": "Your Name",
    "created_at": "2026-12-25T15:00:00+00:00"
  }
}
```

### `POST /api/auth/login`

Verifies credentials (with dummy `scrypt` check on unknown emails to reduce timing leaks) and issues a session token. **Rate limited (auth per IP).**

**Request (`application/json`):** `{ "email": "you@example.com", "password": "..." }` (`password` 1–256 chars).

**Response (`200 OK`):** Same `{ "token", "user" }` shape as `/api/auth/register`. Returns `401` on invalid credentials.

### `POST /api/auth/logout`

Revokes the Bearer token from the `Authorization` header (idempotent).

**Response (`200 OK`):** `{ "status": "logged_out" }`

### `GET /api/auth/me`

**Auth required.** Returns the currently authenticated user:

```json
{
  "user": {
    "id": "usr_a1b2c3d4e5f6",
    "email": "you@example.com",
    "name": "Your Name",
    "created_at": "2026-12-25T15:00:00+00:00"
  }
}
```

---

## Private Workspace / Site Endpoints

### `GET /api/sites`

**Auth required.** Lists only widgets owned by the authenticated user (excludes `is_public_demo`).

The response includes `sites` and `custom_voices`. The latter maps active workspace voice handles to display names. Pass a handle as `voice` when creating a site. Revoked or unavailable handles return 404.

**Response (`200 OK`):** `{ "sites": [ /* SiteRecord[] */ ] }`

### `GET /api/sites/{site_id}`

**Auth required.** Returns the full site record (including `pages`, `faqs`, `keyterms`, `contact`, `meta`, and compatibility `sections`/`chunks` views). Accessible to the owner or if `is_public_demo` is `true`; returns `403` otherwise, `404` if missing.

### `POST /api/sites`

**Auth required.** Creates a widget from either pasted text (`raw_text`), a crawled website (`url`), or `description` fallback, then structures pages with `sarvam-105b` (or deterministic fallback in demo mode).

> Precedence: if `raw_text` is non-empty, it is used instead of crawling `url`. Otherwise, if `url` is non-empty, SSRF validation and sitemap-first crawling run (up to `MAX_CRAWL_PAGES`, clamped `1..50`).

**Request (`application/json`):**

| Field | Type | Constraints / Default | Description |
| --- | --- | --- | --- |
| `name` | `string` | Required, 1–120 chars | Widget display name (slugged into `id`). |
| `url` | `string` | Default `""`, max 1000 chars | Public `http://` or `https://` URL to crawl. |
| `description` | `string` | Default `""`, max 1000 chars | Optional tagline / fallback content. |
| `raw_text` | `string` | Default `""`, max 50,000 chars | Direct text/FAQ content (skips crawling). |
| `languages` | `string[]` | Default `["en-IN","hi-IN","ta-IN"]`, max 12 | Supported BCP-47 language codes. |
| `voice` | `string` | Default `"ishita_en_customer"`, max 80 chars | Default `bulbul:v4-flash` speaker ID. |
| `greeting` | `string` | Default `"Namaste! Ask me anything about this website."`, max 300 chars | Opening widget greeting. |
| `theme_color` | `string` | Default `"#FF8A2A"`, max 20 chars | Widget accent color. |
| `position` | `string` | `"bottom-right"` \| `"bottom-left"` | Corner placement. |

**Response (`200 OK`):** Full saved `SiteRecord` JSON (see [Per-Site JSON Schema](#per-site-json-schema)).

```bash
curl -X POST http://localhost:8000/api/sites \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "My Docs",
    "url": "https://docs.example.com",
    "languages": ["en-IN", "hi-IN", "gu-IN"],
    "voice": "ishita_en_customer",
    "position": "bottom-right"
  }'
```

### `POST /api/sites/{site_id}/documents`

**Auth required (owner only).** Sarvam Document AI extracts text from the PDF or image. Quick Builder saves up to 120,000 extracted characters as a separate document source. Larger results are rejected so you can split the file. Include the optional multipart field `replace_id` with an existing document source ID to replace that file while keeping its enabled or disabled state.

**Request (`multipart/form-data`):**

| Field | Type | Validation |
| --- | --- | --- |
| `file` | `file` | Required. Max `15 MB`. Allowed extensions: `.pdf`, `.png`, `.jpg`, `.jpeg`, `.webp`. Validated against MIME type and file magic bytes. |

**Errors:** `400` (empty/invalid/oversized file or no readable text), `403` (not owner), `404` (site not found), `502` (missing `SARVAM_API_KEY` or Document AI failure/timeout).

**Response (`200 OK`):** Updated `SiteRecord` JSON with the document indexed in overlapping passages (`source_type: "document-ai"`).

```bash
curl -X POST http://localhost:8000/api/sites/my-docs-a1b2c3/documents \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@./pricing-brochure.pdf"
```

### `DELETE /api/sites/{site_id}`

**Auth required (owner only).** Deletes the assistant and its indexed content. Public demos cannot be deleted. Workspace custom voices are managed separately.

**Response (`200 OK`):** `{ "deleted": "my-docs-a1b2c3" }`

---

## Public Runtime Voice Endpoint

### `POST /api/voice-ask`

**Public (no auth). Rate limited per IP and per `site_id`.** Powers embedded `widget.js`, the hero mic demo, `/demo`, `/preview/[siteId]`, and `/lab`.

**Request (`multipart/form-data`):**

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `site_id` | `string` | Yes | Target widget ID (e.g. `demo-payflow` or your widget ID). |
| `language_code` | `string` | Optional (`"unknown"`) | Visitor's selected BCP-47 language pill (max 16 chars used). |
| `text_query` | `string` | Either `text_query` or `audio` | Typed query (trimmed and capped to 1000 chars). Takes precedence if non-empty. |
| `conversation_history` | `string` | Optional | JSON-encoded array of prior turns (last 6 kept, each message capped to 500 chars): `[{"role":"user"\|"assistant","content":"...","language_code":"hi-IN"}]`. |
| `audio` | `file` | Either `audio` or `text_query` | Audio clip (`200 B` to `10 MB`). Allowed extensions: `webm`, `wav`, `mp3`, `mpeg`, `ogg`, `mp4`, `m4a`, `aac`, `flac` (and matching audio/video MIME types). |

**Example (text query):**

```bash
curl -X POST http://localhost:8000/api/voice-ask \
  -F "site_id=demo-payflow" \
  -F "language_code=gu-IN" \
  -F "text_query=PayFlow ના UPI ચાર્જ અને સેટલમેન્ટ સમય શું છે?"
```

**Response (`200 OK`):**

```json
{
  "site_id": "demo-payflow",
  "transcript": "PayFlow ના UPI ચાર્જ અને સેટલમેન્ટ સમય શું છે?",
  "original_transcript": "PayFlow ના UPI ચાર્જ અને સેટલમેન્ટ સમય શું છે?",
  "translated_query": "What are PayFlow's UPI charges and settlement time?",
  "requested_language": "gu-IN",
  "language_code": "gu-IN",
  "detected_language": "gu-IN",
  "language_source": "script",
  "answer": "...",
  "audio_base64": "<base64-encoded WAV or null>",
  "tts_error": null,
  "citations": [
    {
      "title": "Pricing & Transaction Fees",
      "url": "https://payflow.example.in/pricing"
    }
  ],
  "intent": "pricing",
  "needs_human": false,
  "contact": null,
  "abstained": false,
  "injection_blocked": false,
  "retrieval_score": 27.14,
  "evidence_count": 4,
  "prism": {
    "enabled": true,
    "in_scope": true,
    "in_scope_prob": 0.96,
    "needs_human": false,
    "needs_human_prob": 0.04,
    "intent": "pricing"
  },
  "stage_latency_ms": {
    "stt": 0,
    "translate": 180,
    "prism": 48,
    "retrieval": 2,
    "llm": 520,
    "tts": 310
  },
  "latency_ms": 1060,
  "mode": "live"
}
```

> *Note:* Field values above illustrate the response shape — exact latency and Prism probabilities vary per live call. When `SARVAM_API_KEY` is unset, `mode` is `"demo"`, `audio_base64` is `null`, and `prism.enabled` is `false`.

**Key response fields:**

- `language_source`: How language was determined (`script`, `script+hint`, `requested`, `continuity`, `site_default`, `default`, `stt`, `stt+script`, `stt+script+hint`).
- `abstained`: `true` when empty audio, prompt injection, Prism off-topic, weak BM25 evidence, or `[ABSTAIN]` LLM reply occurred.
- `injection_blocked`: `true` when blocked deterministically by `retrieval.detect_prompt_injection`.
- `contact`: Populated only when `needs_human` / `intent === "contact"` or abstention occurs and the site has contact info (`email` or `socials`).
- `tts_error`: Non-null string if `bulbul:v4-flash` failed; `answer` and `citations` are still returned cleanly.

---

## Per-Site JSON Schema

This example shows the shared record format. Production stores assistants in `vs_sites` and active search chunks in `vs_chunks` on Supabase. Local file mode writes `backend/data/sites/<site_id>.json`. Studio can add source, profile, agent, widget and audit fields.

```json
{
  "id": "my-docs-a1b2c3",
  "owner_id": "usr_a1b2c3d4e5f6",
  "is_public_demo": false,
  "name": "My Docs",
  "url": "https://docs.example.com",
  "description": "Concise tagline",
  "languages": ["en-IN", "hi-IN", "gu-IN"],
  "voice": "ishita_en_customer",
  "greeting": "Hi! Ask me anything about this website.",
  "theme_color": "#FF8A2A",
  "position": "bottom-right",
  "created_at": "2026-12-25T15:00:00+00:00",
  "meta": {
    "tagline": "Concise tagline",
    "sitemap_found": true,
    "pages_discovered": 18,
    "pages_crawled": 12,
    "page_urls": ["https://docs.example.com/"],
    "fetcher": "scrapling"
  },
  "keyterms": ["My Docs", "Getting Started"],
  "contact": { "email": "hello@example.com", "socials": { "github": "https://github.com/..." } },
  "pages": [
    {
      "id": "p1",
      "url": "https://docs.example.com/",
      "title": "Overview",
      "category": "overview",
      "source_type": "web",
      "summary": "2-3 complete sentences summarizing this page.",
      "key_points": ["Crisp fact 1", "Crisp fact 2"],
      "keywords": ["docs", "quickstart"],
      "faqs": [{ "q": "Question?", "a": "Answer.", "url": "https://docs.example.com/" }],
      "text": "Combined summary and key points"
    }
  ],
  "faqs": [{ "q": "Question?", "a": "Answer.", "url": "https://docs.example.com/" }]
}
```

When served via `store.py`, compatibility fields `sections` and `chunks` are derived on read from `pages` (if absent) so older UI consumers continue working cleanly.

## Assistant Studio

See [Studio API and deployment](STUDIO.md#api) for authenticated assistant and voice routes. Public embeds with `data-studio` call `GET /api/widget/{id}` to load saved display settings. The homepage mic uses `site_id=voice-soul`. The PayFlow sandbox uses `site_id=demo-payflow`.
