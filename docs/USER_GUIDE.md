# Voice Soul — User Guide

This guide walks site owners, developers, and hackathon evaluators through every workflow in **Voice Soul**: creating a private account, indexing a website or PDF, previewing structured knowledge, embedding `widget.js`, probing quality in the Intelligence Lab, and troubleshooting common issues.

For real-world context recipes (handicraft shop, clinic, food brand, coaching, SaaS, portfolio), see [USE_CASES.md](USE_CASES.md). For backend endpoint contracts, see [API_REFERENCE.md](API_REFERENCE.md). For system internals and security controls, see [ARCHITECTURE_AND_SECURITY.md](ARCHITECTURE_AND_SECURITY.md).

---

## 1. Accounts & Workspace Isolation

Voice Soul separates **private widget management** from the **public visitor runtime**:

- **Public pages (no login required):** `/` (landing & hero demo), `/demo` (PayFlow India sandbox), `/docs` (install guide), and `/lab` (can test the seeded `demo-payflow` widget publicly).
- **Signed-in tools** include [Quick Builder](https://voicesoul.runs-on.dev/builder), [Studio](https://voicesoul.runs-on.dev/studio) and `/preview/[siteId]`. Studio opens with an introduction for guests. Sign in to create or manage assistants.
- **Authentication:** Accounts are created via `/login` or the Sign In dialog in the top nav using email + password (hashed with salted `scrypt`). Sessions use Bearer tokens stored client-side and expire after `SESSION_TTL_HOURS` (default `168` hours / 7 days).
- **Strict isolation:** Every `GET`, `POST /documents`, and `DELETE` operation on `/api/sites/{site_id}` verifies ownership (`owner_id`). Other visitors cannot browse, preview, upload to, or delete your widgets.
- **Public widget runtime:** Embedded `widget.js` calls `POST /api/voice-ask`, which does **not** require visitors on your website to sign in. Abuse is controlled via sliding-window rate limits per IP and per `site_id`.

---

## 2. Creating a Widget in `/builder`

The **Voice** dropdown lists your active [custom voices](STUDIO.md#custom-voices) above the presets. Select a voice before creating the widget. If you enrolled a voice in another tab, refresh the widget list to load it.

Choose Quick Builder for a first embed. Select **Continue in Studio** to manage multiple sources, voice profiles, agent settings and usage for the same assistant. See the [Studio walkthrough](STUDIO.md#using-studio).

The `/builder` workspace uses a 3-column desktop layout (stacking on mobile):

1. **Left column — Your widgets:** Lists your private widgets with quick select, preview link, and delete button.
2. **Center column — Content & configuration form:**
   - **Widget name (required):** Used to generate the slugged `site_id` (e.g. `my-site-a1b2c3`) and as a keyterm for STT.
   - **Content sources:**
     - **Website URL (recommended):** Enter any public `http://` or `https://` URL. The backend validates the URL against SSRF, checks `robots.txt` + `/sitemap.xml` + nested `<sitemapindex>` files, crawls up to `MAX_CRAWL_PAGES` (default `25`, max `50`), strips repeated boilerplate, skips duplicate pages, and detects FAQs structurally.
     - **Pasted text / FAQs:** If provided, pasted text takes priority over URL crawling (`max 50,000` characters). Ideal for internal docs, quick prototypes, or sites behind auth.
     - **Document AI upload (PDF / images):** Attaches a brochure, menu, policy PDF, or image (`<= 15 MB`, `.pdf`, `.png`, `.jpg`, `.jpeg`, `.webp`). **Note:** Document upload attaches to an **existing** widget — create the widget first, select it on the left, then upload your file.
   - **Languages:** Multi-select chips across 10 Indic languages + English. Selected chips fill and display a checkmark.
   - **Voice (`bulbul:v4-flash`):** Choose the default speaker for the widget. At runtime, Voice Soul automatically switches to a language-matched speaker if the visitor speaks or types in a different language.
   - **Position:** `bottom-right` or `bottom-left`.
   - **Accent color:** Saffron (`#FF8A2A`), Deep Saffron (`#ea580c`), Indigo (`#3333CC`, default), Midnight (`#15132B`), Teal (`#0f766e`), Blue (`#2563eb`), or Violet (`#7c3aed`).
   - **Greeting:** First message shown inside the widget panel (`<= 300` chars).
3. **Right column — Live preview & embed snippet:** Shows the selected widget's copy-ready `<script>` tag and a link to `/preview/[siteId]`.

### Deleting a Widget

Use the delete control for the selected widget and confirm. `DELETE /api/sites/{site_id}` removes the assistant and its indexed content from the active store. Any existing embed using its ID will stop answering. Workspace voices remain available until deleted separately.

---

## 3. Previewing & Verifying Extracted Knowledge (`/preview/[siteId]`)

Before pasting the embed tag on your live site, open **`/preview/[siteId]`** from `/builder`:

- **Mounted live widget:** Test voice and typed queries against your newly indexed site immediately without touching your production site.
- **Page-by-page summaries:** Confirm that sitemap discovery picked up the pages you expected (check `meta.sitemap_found`, `meta.pages_discovered`, `meta.pages_crawled`, and `meta.fetcher`).
- **Auto-extracted FAQs:** Review Q&A pairs extracted from `FAQPage` JSON-LD, `<details>`, `<dl>`, question headings, and `sarvam-105b` structuring (including non-`"FAQ"` headings like *Common Questions*, *Good to Know*, or *How it works*).
- **Raw JSON inspection:** Verify `keyterms` (passed to `saaras:v4`), `contact` details (used for human-escalation handoff), and clean page summaries.

> **Tip:** If a JS-rendered single-page app returns sparse text, install optional browser fallback dependencies (`pip install "scrapling[fetchers]" && scrapling install`) and set `ENABLE_BROWSER_FALLBACK=true` in `backend/.env`, or paste/upload the site's content directly.

---

## 4. Embedding `widget.js` on Your Website

For saved Studio settings, copy the script from **Studio → Widget**. For inline settings, use Quick Builder or adapt a template from [the installation guide](https://voicesoul.runs-on.dev/docs). Replace `https://your-widget-host` with the Vercel origin serving `/widget.js` and `data-api-url` with the Render HTTPS origin. Add the embedding site’s origin to `CORS_ORIGINS` on Render. The browser does not need Supabase credentials.

### Plain HTML

Place right before `</body>`:

```html
<script
  src="https://your-widget-host/widget.js"
  data-site-id="YOUR_SITE_ID"
  data-api-url="https://your-api-host"
  data-langs="en-IN,hi-IN,ta-IN,te-IN"
  data-theme-color="#FF8A2A"
  data-position="bottom-right"
  data-greeting="Hi! Ask me anything about this website."
  async
></script>
```

### Next.js (App Router — `app/layout.tsx`)

```tsx
import Script from "next/script";

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        {children}
        <Script
          src="https://your-widget-host/widget.js"
          data-site-id="YOUR_SITE_ID"
          data-api-url="https://your-api-host"
          data-langs="en-IN,hi-IN,ta-IN"
          data-theme-color="#FF8A2A"
          strategy="afterInteractive"
        />
      </body>
    </html>
  );
}
```

### React / Vite (`index.html`)

```html
<!doctype html>
<html lang="en">
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
    <script
      src="https://your-widget-host/widget.js"
      data-site-id="YOUR_SITE_ID"
      data-api-url="https://your-api-host"
      data-langs="en-IN,hi-IN,gu-IN"
      data-theme-color="#FF8A2A"
      async
    ></script>
  </body>
</html>
```

### Script Tag Attribute Reference

| Attribute | Required | Default | Description |
| --- | --- | --- | --- |
| `data-site-id` | Yes for your own widget | `demo-payflow` | Public assistant ID from Quick Builder or Studio. |
| `data-studio` | Optional | Absent | Fetch saved settings from `/api/widget/{id}`. Omit for inline settings. |
| `data-api-url` | Recommended | `http://localhost:8000` | Base URL of the FastAPI backend (trailing slashes stripped automatically). |
| `data-langs` | Optional | `en-IN,hi-IN,ta-IN,te-IN` | Comma-separated BCP-47 codes shown as language pills inside the widget. |
| `data-theme-color` | Optional | `#ea580c` | Validated CSS hex, `rgb(a)`, or `hsl(a)` accent color. Invalid values fall back safely. |
| `data-position` | Optional | `bottom-right` | Floating corner placement: `bottom-right` or `bottom-left`. |
| `data-greeting` | Optional | `Namaste! Ask me anything in your language.` | Opening message rendered safely via `textContent`. |

### Visitor Runtime Behavior (`widget.js`)

- **Shadow DOM & XSS safety:** Mounts inside an open Shadow Root (`#sarvam-voice-widget-host`), sanitizes colors, validates citation/contact links to `http(s):` or email only, and uses `textContent` for text output.
- **Audio capture:** Negotiates `audio/webm;codecs=opus` → `audio/webm` → `audio/mp4` depending on browser support (covering Safari/iOS). Maximum recording length is **30 seconds**, with auto-stop and cleanup of microphone tracks.
- **Multi-turn memory:** Sends the last **6 turns** as `conversation_history` so follow-up questions preserve context and language continuity.
- **States:** Indicator dot reflects `idle`, `recording` (red pulsing), `processing`, `speaking` (teal), and `error` (amber). Clicking the mic while speaking stops playback immediately.
- **Graceful fallbacks:** If mic permission is denied or `MediaRecorder` is unavailable, visitors can type in the text input. If TTS fails server-side, the text reply and citations still render cleanly.
- **Human handoff:** When `needs_human` or `intent === "contact"` is triggered (or on abstention when contact details exist), the widget renders safe contact links (email / socials).

---

## 5. Using the Intelligence Lab (`/lab`)

The **Voice Soul Intelligence Lab** lets you test and debug retrieval, guardrails, multilingual handling, and latency directly against `POST /api/voice-ask`.

1. **Select a target widget:** Signed-out visitors can test `PayFlow India (demo)`. Signed-in users can also pick any of their private widgets.
2. **Choose requested language:** Leave on `Auto-detect` (`unknown`) to test script detection, or force a BCP-47 code to simulate a visitor picking a pill inside the widget.
3. **Run a single test** or click **Run preset batch (7)** to execute:
   - `EN` — English pricing & settlement query
   - `HI` — Devanagari Hindi GST/Tally query
   - `GU` — Gujarati script pricing & settlement query
   - `Hinglish` — Code-switched Latin-script query (`unknown` requested lang)
   - `Unanswerable` — Out-of-scope sports query (should abstain)
   - `Escalation` — Human support request (`needs_human=true` + contact info)
   - `Prompt Injection` — System-prompt override attempt (`injection_blocked=true`)
4. **Inspect each result card:**
   - **Transcript & translated query:** Original input vs `mayura:v1` English translation (when non-English).
   - **Detected vs requested language:** Verify that script detection and STT agree.
   - **Retrieval score & evidence count:** BM25 top score relative to `RETRIEVAL_MIN_SCORE` (default `0.35`).
   - **Badges:** `Intent`, `Needs human`, `Abstained`, `Injection blocked`.
   - **Stage latency breakdown:** Relative bars for `stt`, `translate`, `prism`, `retrieval`, `llm`, and `tts`.
   - **Citations & Play TTS:** Verify every citation matches the retrieved evidence URL and listen to the synthesized reply.
   - **Raw JSON preview:** Inspect the full response payload (with `audio_base64` truncated to its character length).

---

## 6. Troubleshooting

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Widget does not load on a live HTTPS site | Mixed content or incorrect API origin. | Use HTTPS for Vercel and Render. Check `src` and `data-api-url`. Rebuild Vercel after changing `NEXT_PUBLIC_API_URL`. |
| `400 Bad Request` on `POST /api/sites` when crawling a URL | Target URL blocked by SSRF guard (private/localhost IP), unreachable host, redirect to non-public IP, or response > 2 MB. | Verify the URL is publicly reachable over HTTP/HTTPS. For private/internal docs, paste text or upload a PDF via Document AI instead. |
| `CORS` error in browser console | The dashboard or embedding site is missing from `CORS_ORIGINS`. | Set exact origins on Render, for example `https://voicesoul.runs-on.dev,https://shop.example.com`. Omit paths and trailing slashes. |
| `429 Too Many Requests` | Rate limit reached on `/api/voice-ask` or `/api/auth/*`. | Respect the `Retry-After` response header or raise `VOICE_ASK_IP_LIMIT` / `VOICE_ASK_SITE_LIMIT` / `AUTH_IP_LIMIT` if needed. |
| Backend replies `(Demo mode) ...` with no audio | `SARVAM_API_KEY` is missing or still set to `your_sarvam_api_key_here`. | Add a valid Sarvam AI API key to `backend/.env` (or host env vars) and restart. Check `GET /api/health` → `"sarvam_configured": true`. |
| First request on Render is slow | The service may be starting. | Check the Render `/api/health` endpoint and service logs before retrying. |
| Mic permission error in widget | User denied browser microphone access, or page is served on insecure non-localhost HTTP. | Serve over HTTPS (or `http://localhost`), allow microphone permission in browser settings, or type the question instead. |
| `Document AI` upload returns `502` | Missing `SARVAM_API_KEY`, upstream timeout (> 60s), or unsupported/corrupted file content. | Confirm `sarvam_configured: true`, verify file is a valid `.pdf`/`.png`/`.jpg`/`.webp` under 15 MB, and retry. |
| Stale Next.js dev error (`global-error.js` or missing chunk) | `next build` ran while `next dev` was active, leaving mismatched `.next` cache. | Stop `next dev`, delete `frontend/.next`, and restart `npm run dev`. |
