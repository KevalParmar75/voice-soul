# Voice Soul Studio

## Architecture and checks

The existing Next.js 15 App Router and React 19 application uses Astryx, AppFrame and a bearer session in AppProvider. FastAPI uses [PostgreSQL and pgvector](POSTGRES.md) when DATABASE_URL is set. File paths below describe local JSON mode. The owner of a site already has access to multiple assistants. Team membership and distributed workers are outside this deployment. The standalone Shadow DOM script sends audio or typed queries to the public voice endpoint.

Quick Builder and Studio share assistant IDs, ownership and content. Existing embeds retain inline settings. Use `data-studio` to load saved public settings. Run one API worker on one Render instance because locks are process-local.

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

Open [Studio](https://voicesoul.runs-on.dev/studio) and sign in. Choose **Create assistant** or select an existing assistant from **Overview**. In Quick Builder, **Continue in Studio** opens the selected assistant directly. The assistant ID in the URL does not grant access.

1. In **Content**, select a saved source to review it. Save changes to update it in place, or choose **Add another source** for a blank form. **Uploaded files** lists the same documents as Quick Builder. Choose **Edit text** to correct the indexed text, **Replace** to upload a new version, **Disable** to temporarily exclude a file, or **Remove** to delete its indexed content. Older uploads may contain only a summary. Replace those files to extract the full text again.
2. In **Voice identity**, preview a preset and choose **Save profile**, or [enroll and apply your own voice](#custom-voices).
3. In **Agent**, set the greeting and languages. Choose **Save agent**, then use **Test saved assistant** to check answers and citations.
4. In **Widget**, check the preview, save and copy the script before the closing body tag. The preview opens automatically. Visitors see the saved auto-open preference. Reload an existing page to pick up display changes.
5. Open **Usage** to review workspace activity and daily limits.

### Storage and access

* One authenticated account is one workspace. The API derives owner_id from the bearer token. Studio never accepts an owner ID. Public demos cannot be edited. A public assistant ID allows visitors to ask questions and see display information. Only add knowledge suitable for public answers. Never put secrets in instructions or sources.
* Supabase stores assistant records in `vs_sites`. Local file mode uses `backend/data/sites/{id}.json`. Profiles copied between assistants are independent.
* An older site appears as a read-only Quick Builder source with its saved name and URL. Its existing records are preserved together on first source edit. Re-index rebuilds this snapshot locally. Add a website source to crawl again. Disabling or deleting removes derived pages, FAQs, keyterms, overview and contact data from subsequent retrieval. Existing conversations, in-flight requests and operator backups can still contain earlier information.
* The backend persists extracted text and metadata. It discards raw uploads and enrollment audio after processing. Protect [database backups and local JSON exports](POSTGRES.md) as private data.

### Content and retrieval

Studio accepts up to 30 sources per assistant. A crawl is a synchronous request with progress available in the dashboard. Use the final public URL. Same-origin static HTML only, depth 0–4, 1–25 attempted pages, 16,000 characters per page. Sitemap entries start at depth one. The crawler checks robots.txt, considers up to three sitemap files and honors noindex and nofollow metadata. It declines redirects and timed robots rules. Use network egress filtering to block private address ranges as a second layer behind URL validation. Scheduled jobs and browser rendering are unavailable in Studio. The older Builder retains its own ingestion flow.

Upload up to 5 MB and 120,000 extracted characters. Use text PDFs up to 100 pages, DOCX, UTF-8 TXT, Markdown or CSV. Only document text is indexed. No OCR, spreadsheet execution or remote document loading occurs in Studio. Use the legacy Document AI route for scans. Parsing is in-process. Before accepting high-volume untrusted files, isolate parsing and apply memory, request size and time limits at the service boundary.

Manual, FAQ and document re-indexing uses saved text. Website re-indexing fetches fresh pages. Entirely failed refreshes keep the prior snapshot. Partial crawls replace it with successful pages. Check the page report. Studio indexes each crawled webpage as one searchable record and selects relevant text after ranking pages. Uploaded documents still use overlapping passages. Re-index older websites to fetch previously skipped text. With a configured embedding service, pgvector adds semantic matches. Saaras transcription, Mayura translation, Prism triage, multilingual semantic fallback and Sarvam conversation generation remain in the existing runtime. Strict grounding omits the additional site overview. Customer style and topic preferences are subordinate to fixed system policy. Model instructions are probabilistic. Authorization and retrieval isolation are server-side. There are no model-controlled tools.

### Voice and provider limits

The API serves a curated subset of [Bulbul v4 Flash personas](https://docs.sarvam.ai/api/api-guides-tutorials/models/bulbul), including the 11 existing language defaults and [additional documented examples](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/how-to/change-the-speaker-voice). The catalog is static. Configured means a server key is present. Preview checks actual synthesis on demand. Each preset has a native language and pace from 0.8 to 1.4. For other languages the runtime selects the existing language-specific default. Changing a voice never resets Agent language choices. Author greetings and custom fallback text in the intended language. Blank fallback uses existing localization.

### Custom voices

Choose **Clone my voice** on Overview or in Voice identity. If you have no assistant yet, give it a name first.

1. **Name your voice.** Select the language you will speak after the English phrase, then select **Show my reading script**.
2. **Record both parts in one take.** Allow microphone access and wait for the timer. Start with the exact English phrase, including the last four words. Continue with the example greeting and talk about your website until recording stops at 14 seconds. Alternatively, upload a recording containing the current phrase (10–15 seconds, mono 16-bit PCM WAV, 16–48 kHz, up to 1.5 MB).
3. **Review and consent.** Play the clip. If the beginning is missing, choose **Record again**. Only enroll yourself. Confirm your consent and choose **Verify and create voice**. If the challenge expires or verification fails, read the new phrase in your next recording.
4. **Apply the voice.** Preview it, then choose **Use voice for** the named assistant. Wait for **Your voice is active**. Add content if needed, then test an answer. Previews use the assistant’s default language. Conversations use the resolved answer language.

The server verifies a fresh ten-minute challenge through Saaras speech recognition before [creating the reference at Sarvam](https://docs.sarvam.ai/api-reference/voice-cloning/create-voice). Each workspace has one active phrase. This check and the speaker declaration provide consent evidence but cannot establish biometric identity, detect splicing or prevent all impersonation. Use independent speaker verification before opening enrollment to untrusted users. Recording requires HTTPS or localhost. STT and [cloned speech](https://docs.sarvam.ai/api-reference/voice-cloning/clone) can incur provider charges.

Voice Soul discards the submitted clip after processing. Sarvam stores the reference. The private voice registry (`vs_records` on Supabase or `backend/data/voices/{owner}.json` locally) contains provider IDs, display metadata, consent method, timestamps and revocation status. Keep it out of public assets, logs and source control. Only workspace-local handles reach the browser. Voices persist across assistant deletion for reuse. Delete them separately from Your voices. Deletion disables synthesis, resets affected assistants to presets and [removes the provider voice](https://docs.sarvam.ai/api-reference/voice-cloning/delete-voice). Retry any pending deletion. After an ambiguous creation timeout check Sarvam for orphaned references before retrying. Existing exported audio cannot be recalled.

## Conversation privacy

The homepage and embedded widget keep up to six turns in page memory for follow-up questions. The browser sends that context with each request. Voice Soul clears it automatically on sign-out, account changes and page exit. Closing the widget also ends its conversation.

If your site switches accounts without reloading, dispatch this event on logout and account changes. The widget cannot detect your site's sign-in state on its own.

```js
document.getElementById("sarvam-voice-widget-host")
  ?.dispatchEvent(new Event("voicesoul:reset"));
```

## API

All Studio routes require Authorization Bearer. See /docs on the API host for complete Pydantic schemas. Unknown or unowned assistants return 404. Invalid inputs return 400 or 422, concurrent changes 409, quotas 429 and unavailable previews 502 or 503.

| Request | Input and result |
| --- | --- |
| GET /api/studio | Owned assistant summaries, source reports, voice map, provider configuration flag and daily usage |
| POST /api/studio | JSON name, returns new assistant |
| POST /api/studio/{id}/sources | JSON kind, name, text or url, depth, limit. Kinds include website, faq, manual, business, product and policy |
| POST /api/studio/{id}/documents | Multipart file and optional replace_id to replace a saved document |
| PUT /api/studio/{id}/documents/{uid} | JSON text to correct and reindex a saved document |
| PUT /api/studio/{id}/sources/{source} | Update a website or text source using the same kind and fields as creation. |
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

Follow the [Vercel, Render and Supabase deployment steps](../README.md#production-deployment). Use HTTPS for microphone access. Allow the Vercel script origin and Render API connection in the embedding page’s content security policy. Configure `CORS_ORIGINS` on Render for the dashboard and approved embedding origins. CORS alone does not control who can call the public API.

Usage lives in `vs_records` on Supabase or `backend/data/usage/{owner}.json` locally and rolls over at UTC midnight. STUDIO_DAILY_TURNS (500), STUDIO_DAILY_PREVIEWS (30), STUDIO_DAILY_INDEXES (50), STUDIO_DAILY_ENROLLMENTS (5) and STUDIO_DAILY_CREATES (25) are nonnegative integer server limits. Attempts count even on failure. Index operations include Builder creation and uploads. STT, translation, Prism, LLM, available token totals and TTS metrics are operational estimates, not invoices. Provider retries may increase calls. Daily limits are shared across assistants. Move locking, counters and jobs to shared infrastructure before running multiple workers or replicas.

Run python -m unittest discover -s tests from backend. From frontend run node node_modules/typescript/bin/tsc --noEmit and node --check public/widget.js. For the Chromium smoke test use an isolated offline API, an authenticated disposable test account and a local frontend on port 3000. Install playwright-core and Chromium in your test environment, set TEST_API to that API origin and TEST_TOKEN to the disposable session, then run node tests/studio.cjs. The test creates an assistant in that workspace. Use only an isolated test environment.
