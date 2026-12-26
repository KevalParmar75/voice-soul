# Voice Soul Studio

## Architecture assessment and rollout

The existing Next.js 15 App Router and React 19 application uses Astryx, AppFrame and a bearer session in AppProvider. FastAPI uses [PostgreSQL and pgvector](POSTGRES.md) when DATABASE_URL is set. File paths below describe local JSON mode. The owner of a site already has access to multiple assistants. Team membership and distributed workers are outside this deployment. The standalone Shadow DOM script sends audio or typed queries to the public voice endpoint.

Keep the Builder, Lab, demos, site IDs and original script attributes. Extend each site in place. The main risks are stale copies of deleted knowledge, concurrent saves, public misuse of a paid endpoint and untrusted text in provider prompts. Use a single API worker, serialize mutations, check ownership at commit time, rebuild evidence on source changes, limit daily operations and keep private configuration out of public widget responses.

| Phase | Implementation | Check |
| --- | --- | --- |
| 1 | studio.py adds an owner-scoped view and atomic writes through store.py | Create a site, clear the cache and switch owners |
| 2 | knowledge.py uses the existing extractor and BM25 records | Crawl, exclude, upload, toggle, re-index and remove |
| 3 | Sarvam TTS supports explicit preview and profile pace | Verify unavailable credentials and live speech |
| 4 | Agent preferences go in the user message below fixed platform instructions | Inspect provider request and test saved settings |
| 5 | widget.js reads the public allowlist only with data-studio | Exercise preview and real embed in Chromium |
| 6 | main.py resolves the site before voice processing | Check matching language, speaker and pace |
| 7 | meter.py counts workspace operations and provider calls | Exercise daily refusal and tenant checks |
| 8 | Deploy the API and frontend together | Check health, login, Studio and a customer origin |

## Using Studio

Open /studio and sign in. Create an assistant or select a Builder site. Each panel saves independently. Save before switching panels. Add content, choose a preset, save the agent and ask a question in Test saved assistant. The response includes audio when synthesis succeeds and citations when matched. Use Widget to preview the actual script, save, then copy the tag before the closing body tag. The preview starts open. Visitor pages use the saved auto-open preference. Refresh open pages to load new display settings. Runtime settings apply to subsequent requests.

### Storage and access

* One authenticated account is one workspace. The API derives owner_id from the bearer token. Studio never accepts an owner ID. Public demos cannot be edited. A public assistant ID allows visitors to ask questions and see display information. Only add knowledge suitable for public answers. Never put secrets in instructions or sources.
* backend/data/sites/{id}.json retains existing fields and gains optional sources, profile, agent, widget, revision and audit (last 50 actions with UTC timestamps). Profiles are reusable by copying from another owned assistant. Copies are independent. Deleting the original assistant removes its copy. No SQL migration is required.
* An older site appears as one Original index source. Its existing records are preserved together on first source edit. Re-index rebuilds this snapshot locally. Add a website source to crawl again. Disabling or deleting removes derived pages, FAQs, keyterms, overview and contact data from subsequent retrieval. Existing conversations, in-flight requests and operator backups can still contain earlier information.
* Studio stores extracted text and metadata in local JSON. It does not retain raw uploaded files or voice samples. Protect the volume with OS permissions and disk encryption. Back up the entire data directory before upgrades. Restore a consistent backup with the API stopped.

### Content and retrieval

Studio accepts up to 30 sources per assistant. A crawl is a synchronous request with progress available in the dashboard. Use the final public URL. Same-origin static HTML only, depth 0–4, 1–25 attempted pages, 16,000 characters per page. Sitemap entries start at depth one. The crawler checks robots.txt, considers up to three sitemap files and honors noindex and nofollow metadata. It declines redirects and timed robots rules. Use network egress filtering to block private address ranges as a second layer behind URL validation. Scheduled jobs and browser rendering are unavailable in Studio. The older Builder retains its own ingestion flow.

Upload up to 5 MB and 120,000 extracted characters. Use text PDFs up to 100 pages, DOCX, UTF-8 TXT, Markdown or CSV. Only document text is indexed. No OCR, spreadsheet execution or remote document loading occurs in Studio. Use the legacy Document AI route for scans. Parsing is in-process. Before accepting high-volume untrusted files, isolate parsing and apply memory, request size and time limits at the service boundary.

Manual, FAQ and document re-indexing uses saved text. Website re-indexing fetches fresh pages. Entirely failed refreshes keep the prior snapshot. Partial crawls replace it with successful pages. Check the page report. Enabled sources become 1,000-character records in the existing BM25 index. With a configured embedding service, pgvector adds semantic matches. Saaras transcription, Mayura translation, Prism triage, multilingual semantic fallback and Sarvam conversation generation remain in the existing runtime. Strict grounding omits the additional site overview. Customer style and topic preferences are subordinate to fixed system policy. Model instructions are probabilistic. Authorization and retrieval isolation are server-side. There are no model-controlled tools.

### Voice and provider limits

The API serves a curated subset of [Bulbul v4 Flash personas](https://docs.sarvam.ai/api/api-guides-tutorials/models/bulbul), including the 11 existing language defaults and [additional documented examples](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/how-to/change-the-speaker-voice). The catalog is static. Configured means a server key is present. Preview checks actual synthesis on demand. Each preset has a native language and pace from 0.8 to 1.4. For other languages the runtime selects the existing language-specific default. Changing a voice never resets Agent language choices. Author greetings and custom fallback text in the intended language. Blank fallback uses existing localization.

### Custom voices

In Voice Identity Studio, select Create a custom voice. Speak the one-time English consent phrase first and continue in the chosen recording language. Record for 14 seconds in the browser or choose a 10–15 second mono PCM WAV (16-bit, 16–48 kHz, up to 1.5 MB). Review the clip, confirm you are its sole speaker and authorize public assistant use. Select Verify and create voice, then preview and save the profile. Custom voices use the assistant default language for previews and the resolved answer language for conversations. Only enroll yourself. Third-party or public figure impersonation is prohibited.

The server verifies a fresh ten-minute challenge through Saaras speech recognition before [creating the reference at Sarvam](https://docs.sarvam.ai/api-reference/voice-cloning/create-voice). Each workspace has one active phrase. This check and the speaker declaration provide consent evidence but cannot establish biometric identity, detect splicing or prevent all impersonation. Use independent speaker verification before opening enrollment to untrusted users. Recording requires HTTPS or localhost. STT and [cloned speech](https://docs.sarvam.ai/api-reference/voice-cloning/clone) can incur provider charges.

Voice Soul discards the submitted clip after processing. Sarvam stores the reference. The private backend/data/voices/{owner}.json registry contains provider IDs, display metadata, consent method, timestamps and revocation status. Keep it out of public assets, logs and source control. Only workspace-local handles reach the browser. Voices persist across assistant deletion for reuse. Delete them separately from Your voices. Deletion disables synthesis, resets affected assistants to presets and [removes the provider voice](https://docs.sarvam.ai/api-reference/voice-cloning/delete-voice). Retry any pending deletion. After an ambiguous creation timeout check Sarvam for orphaned references before retrying. Existing exported audio cannot be recalled.

## API

All Studio routes require Authorization Bearer. See /docs on the API host for complete Pydantic schemas. Unknown or unowned assistants return 404. Invalid inputs return 400 or 422, concurrent changes 409, quotas 429 and unavailable previews 502 or 503.

| Request | Input and result |
| --- | --- |
| GET /api/studio | Owned assistant summaries, source reports, voice map, provider configuration flag and daily usage |
| POST /api/studio | JSON name, returns new assistant |
| POST /api/studio/{id}/sources | JSON kind, name, text or url, depth, limit. Kinds include website, faq, manual, business, product and policy |
| POST /api/studio/{id}/documents | Multipart file |
| POST /api/studio/{id}/sources/{source} | JSON action toggle, delete, reindex or exclude. Supply url for page exclusion or restoration |
| PUT /api/studio/{id}/profile | Name, description, speaker and pace |
| POST /api/studio/voices/challenge | Issue a one-time consent phrase |
| POST /api/studio/voices | Multipart file, name, language and consent. Returns a workspace speaker handle |
| DELETE /api/studio/voices/{key} | Revoke workspace voice and remove the provider reference |
| POST /api/studio/{id}/preview | Profile plus sample up to 450 characters, returns audio_base64 |
| PUT /api/studio/{id}/agent | Identity, welcome and greeting_language, personality, instructions, boundaries, default, languages, length, fallback, unknown and grounding |
| PUT /api/studio/{id}/widget | Primary and accent hex colors, theme, position, launcher, width, greeting, auto_open, microphone, autoplay and permission |
| GET /api/widget/{id} | Public display configuration only |
| POST /api/voice-ask | Existing public multipart site_id, language_code and text_query or audio |

## Deployment and verification

Install backend/requirements.txt in the backend environment. Set SARVAM_API_KEY on the server only, CORS_ORIGINS to the dashboard and approved embedding origins and NEXT_PUBLIC_API_URL before building Next.js. Run uvicorn main:app --workers 1 from backend with DATABASE_URL set on Render. Run npm ci, npm run build and npm start from frontend. Use HTTPS for microphone access. Allow the script origin and API connection in the customer page CSP. Configure proxy upload limits, crawl timeouts and trusted forwarding headers. CORS alone does not control who can call the public API.

Usage lives in backend/data/usage/{owner}.json and rolls over at UTC midnight. STUDIO_DAILY_TURNS (500), STUDIO_DAILY_PREVIEWS (30), STUDIO_DAILY_INDEXES (50), STUDIO_DAILY_ENROLLMENTS (5) and STUDIO_DAILY_CREATES (25) are nonnegative integer server limits. Attempts count even on failure. Index operations include Builder creation and uploads. STT, translation, Prism, LLM, available token totals and TTS metrics are operational estimates, not invoices. Provider retries may increase calls. Daily limits are shared across assistants. Move locking, counters and jobs to shared infrastructure before running multiple workers or replicas.

Run python -m unittest discover -s tests from backend. From frontend run node node_modules/typescript/bin/tsc --noEmit and node --check public/widget.js. For the Chromium smoke test use an isolated offline API, an authenticated disposable test account and a local frontend on port 3000. Install playwright-core and Chromium in your test environment, set TEST_API to that API origin and TEST_TOKEN to the disposable session, then run node tests/studio.cjs. The test creates an assistant in that workspace. Use only an isolated test environment.
