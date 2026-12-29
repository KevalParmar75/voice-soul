<h1 align="center">
  <img src="docs/header/voice-soul.svg" width="340" alt="Voice Soul">
</h1>

<p align="center">
  <a href="https://voicesoul.runs-on.dev/"><img src="docs/header/open.svg" alt="Open Voice Soul"></a>
  <a href="https://voicesoul.runs-on.dev/demo"><img src="docs/header/live.svg" alt="Try live demo"></a>
  <a href="https://x.com/keval277/status/2137540749642371269?Ow=F0yrBGqiagx4kZ36L3E&amp;s=20"><img src="docs/header/video.svg" alt="Watch on X"></a>
  <a href="#local-setup"><img src="docs/header/setup.svg" alt="Local setup"></a>
</p>

Voice Soul turns your website, documents and FAQs into a voice assistant you can embed with one script tag. Visitors can speak or type in **11 languages**. The assistant searches your content, answers in the visitor’s language and links to supporting sources when available.

Built by **Keval Parmar** for the **Sarvam AI Year-End Hackathon (Open Initiative Track)**.

## Try it in a minute

**Get a walkthrough.** Tap the mic on the [Voice Soul homepage](https://voicesoul.runs-on.dev/) and ask "How do I clone my voice?" Follow up with "What do I do next?" The guide covers all eight [application routes](#application-routes). It explains the steps while you make the changes in Studio.

**Try a customer question.** Open the [PayFlow India demo](https://voicesoul.runs-on.dev/demo), launch the widget and ask **“How long do settlements take?”** Try the same question in Hindi, **“पैसे मेरे खाते में कब आएँगे?”** You can type without granting microphone access.

## Architecture

Site owners use Studio or Quick Builder to prepare an assistant. When a visitor asks a question, the API searches that assistant’s enabled sources and returns a written answer with optional audio.

```mermaid
flowchart TD
    owner["Site owner"] --> builder["Studio and Quick Builder<br/>Next.js on Vercel"]
    visitor["Visitor"] --> client["Homepage mic or embedded widget<br/>Served by Vercel"]

    builder -->|URLs, files, FAQs and settings| index
    client -->|Audio or text| ask

    subgraph render["Render · FastAPI"]
        index["Authenticate owner<br/>Process and index content"]
        ask["Resolve assistant<br/>Handle question"]
        search["Search enabled sources<br/>BM25 and optional vector search"]
        reply["Assemble reply<br/>Text, citations and optional audio"]
        ask --> search
        search -->|Retrieved evidence| reply
    end

    index -->|Save sources and settings| db[("Supabase · PostgreSQL<br/>Assistant data and pgvector")]
    db -->|Assistant content| search
    search -.->|Optional| embed["Multilingual embedding service"]
    ask <-->|Transcription, translation and scope checks| speech["Sarvam AI<br/>Saaras, Mayura and Prism"]
    reply <-->|Grounded answer and speech| models["Sarvam AI<br/>Conversation model and voice synthesis"]
    reply -->|Response| client

    classDef app fill:#eeedff,stroke:#6258cf,color:#241e62
    classDef service fill:#fff1e5,stroke:#da7532,color:#70320a
    classDef storage fill:#e2f7ef,stroke:#258468,color:#104c3d
    class builder,client,index,ask,search,reply app
    class speech,models,embed service
    class db storage
```

Only the backend connects to Supabase and calls the AI providers. [Semantic search](#optional-semantic-search) is optional. Keyword search works without an embedding service.

## Local setup

Install Git, Python 3.11 or later, Node.js 20 or later and npm. Start with the built-in demo using local JSON storage. You can test typed questions and retrieval without API keys. Live speech, translation, generated answers, voice cloning and Document AI require a Sarvam API key and access to the corresponding services.

```sh
git clone https://github.com/KevalParmar75/voice-soul.git
cd voice-soul
```

### 1. Start the FastAPI backend

Run the commands for your operating system from the repository root. The copy commands preserve any existing environment file.

**Windows PowerShell**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
```

**macOS or Linux**

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp -n .env.example .env
.venv/bin/python -m uvicorn main:app --reload --port 8000
```

Open [API health](http://localhost:8000/api/health). For a fresh local setup, expect `storage` to be `files`. To enable live voice features, set `SARVAM_API_KEY` in `backend/.env`, restart the backend and check that `sarvam_configured` is `true`. This flag indicates that a key is configured. It does not verify account access.

### 2. Start the Next.js frontend

In a second terminal, run these commands from the repository root.

```sh
cd frontend
npm ci
npm run dev
```

Open [Voice Soul](http://localhost:3000) or [the sample widget](http://localhost:3000/demo). The frontend defaults to `http://localhost:8000`. For a different API origin, copy `frontend/.env.example` to `frontend/.env.local`, set `NEXT_PUBLIC_API_URL` and restart Next.js.

## Create and embed an assistant

Use [Quick Builder](https://voicesoul.runs-on.dev/builder) for a first widget. Choose **Continue in Studio** to edit the same assistant, or start in [Studio](https://voicesoul.runs-on.dev/studio). Sign in, then create an assistant or choose one from Overview. For local development use the same routes on `http://localhost:3000`.

In Quick Builder, select a saved widget to restore its content and settings. **Save changes** keeps its existing ID. **New widget** starts a blank form. Older widgets may show a recovered summary if the original pasted text was never stored. If you change languages, color, position or greeting in a static embed, replace the snippet on your site with the updated one.

| Studio | What to do |
| --- | --- |
| Content | Add a public URL, enter FAQs or upload a PDF, DOCX, TXT, Markdown or CSV file. Select a saved website or text source to restore its fields. **Save changes** updates it in place. Choose **Add another source** for a blank form. Quick Builder imports are read-only snapshots. |
| Voice Identity | Choose a preset, adjust speed and preview the voice. You can also [enroll your own voice](docs/STUDIO.md#custom-voices) with a spoken consent phrase and a 10–15 second recording. |
| Agent | Set the greeting, languages, personality and fallback behavior. Save, then ask a question whose answer is in your sources. |
| Widget | Customize the launcher, theme, position and microphone settings. Check the live preview, save and copy the embed. |

Paste the generated tag before `</body>` on your site. The `data-studio` attribute loads the saved public widget settings. Use HTTPS and add the host website’s origin to the backend’s `CORS_ORIGINS`.

```html
<script
  async
  src="https://your-frontend.example/widget.js"
  data-studio
  data-site-id="YOUR_ASSISTANT_ID"
  data-api-url="https://your-backend.example"
></script>
```

The embed contains a public assistant ID. Keep database credentials and API keys on the server. Only index information you want visitors to receive. Existing Builder embeds still support [inline settings](docs/USER_GUIDE.md).

## Production deployment

The [live site](https://voicesoul.runs-on.dev/) uses three services.

| Service | Responsibility | Configuration |
| --- | --- | --- |
| Vercel | Next.js frontend and [widget.js](https://voicesoul.runs-on.dev/widget.js) | Root `frontend`, public `NEXT_PUBLIC_API_URL` |
| Render | FastAPI, authentication, indexing and Sarvam requests | Root `backend`, server environment below |
| Supabase | Persistent PostgreSQL data and pgvector | Session pooler connection used only by FastAPI and the migration tool |

For routine releases, keep the existing Supabase connection. Deploying frontend or API changes does not require importing data again.

**Moving an existing installation?** [Back up and migrate the data](docs/POSTGRES.md) before restarting or redeploying the old service. Files on Render’s ephemeral disk can disappear during a deploy.

1. In Supabase, open **Connect**, select **Session pooler** on port `5432` and copy the URI. Replace the password placeholder with the URL-encoded database password. Use `sslmode=require`.
2. In Render, create a web service with **Root Directory** set to `backend`. Use `pip install -r requirements.txt` to build and `uvicorn main:app --host 0.0.0.0 --port $PORT --workers 1` to start. Keep one instance because quota and configuration locks are process-local.
3. Set the following backend environment variables in Render. Replace every placeholder with your own value.

```dotenv
DATABASE_URL=postgresql://postgres.PROJECT_REF:PASSWORD@POOLER_HOST:5432/postgres?sslmode=require
REQUIRE_POSTGRES=1
SARVAM_API_KEY=YOUR_SARVAM_KEY
CORS_ORIGINS=https://your-frontend.example,https://your-website.example
```

4. In Vercel, import the repository, choose **Next.js**, and set **Root Directory** to `frontend`. Set `NEXT_PUBLIC_API_URL` in Production to the Render HTTPS origin, for example `https://your-api.onrender.com` without `/api`. Redeploy after changing this build-time value. Keep database and provider credentials on Render.
5. In Render, set `CORS_ORIGINS` to the exact Vercel site origin and approved embedding origins, separated by commas. The live site uses `https://voicesoul.runs-on.dev`. Include any preview origin you intend to test. Omit paths and trailing slashes.
6. Check the Render `/api/health` response for `"storage": "postgres"`. Verify the Vercel `/widget.js` URL, sign in, and test an assistant from an approved host. Confirm the same assistant and sources are available after a backend restart.

Startup creates the tables, enables pgvector and applies row-level security. The backend needs a database role with permission to initialize and access these tables. On Render, a missing `DATABASE_URL` stops startup to protect against accidental use of temporary storage.

### Optional semantic search

Voice Soul uses BM25 keyword search by default. For hybrid retrieval, configure a multilingual embedding service in the backend alongside PostgreSQL.

| Variable | Value |
| --- | --- |
| `EMBEDDING_URL` | Full HTTPS URL of an OpenAI-compatible embeddings endpoint |
| `EMBEDDING_MODEL` | Model identifier accepted by that endpoint |
| `EMBEDDING_API_KEY` | Provider bearer key if required |
| `VECTOR_MIN_SIMILARITY` | Minimum cosine similarity, initially `0.55` |

Enabling this sends indexed text and visitor questions to the embedding provider and may incur charges. A background worker backfills existing content. Check `embeddings_configured` in `/api/health`, then [verify vector coverage in PostgreSQL](docs/POSTGRES.md#semantic-search). Keyword retrieval remains available while indexing or if the provider fails.

## How answers are generated

1. FastAPI resolves the assistant and validates the visitor’s audio or text. Saaras transcribes speech.
2. The backend detects the language, checks for prompt injection and runs Mayura translation alongside Prism intent and scope checks.
3. BM25 searches the assistant’s enabled content. When configured, pgvector adds semantically similar passages. On a multilingual miss, Sarvam can select relevant records from the same assistant.
4. The conversation model receives the retrieved evidence, recent conversation and agent preferences. If evidence is insufficient, the assistant can abstain and offer contact details.
5. The widget displays the answer and available citations. Bulbul or a saved custom voice reads it aloud. For longer replies, the backend splits the text at sentence or word boundaries where possible and joins the audio into one WAV file for playback. Text remains available if synthesis fails.

### Conversation privacy

The homepage mic and embedded widget keep up to six recent messages in page memory and send them with follow-up questions. Voice Soul clears the conversation when you sign out, switch accounts or leave the page. Closing the widget also clears its messages and stops playback.

If your own website switches users without reloading the page, connect the [widget reset event](docs/STUDIO.md#conversation-privacy) to your account changes so the next visitor starts a fresh conversation.

## Sarvam AI Stack

| Capability | Model / Endpoint | Where it's used |
| --- | --- | --- |
| Speech-to-Text (STT) | `saaras:v4` (`POST /speech-to-text`, `mode="transcribe"`) | Transcribes visitor audio with optional site-specific `keyterms` prompting (up to 50 terms, <= 64 chars each; auto-retries without keyterms on error). |
| Cross-lingual Translation | `mayura:v1` (`POST /translate`, `mode="modern-colloquial"`) | Translates non-English queries to `en-IN` in parallel with Prism triage to boost retrieval against English websites. |
| System-1 Triage & Guardrail | `sarvam-prism` (`POST /v2/systemone`) | Fast scope check, intent classification (`info`, `pricing`, `contact`, `support`, `off_topic`), and human-escalation detection (`needs_human`). |
| Page Structuring | `sarvam-105b` (`POST /v2/chat/completions`) | Structures crawled pages into summaries, key points, keywords and FAQs. Uploaded documents keep their extracted text in searchable passages. |
| Voice Q&A Generation | `sarvam-105b-conversations` (`POST /v2/chat/completions`) | Uses retrieved evidence and recent messages. Regular answers target 1 to 3 sentences. Homepage walkthroughs can use up to six short steps. The model is instructed to return `[ABSTAIN]` when evidence is insufficient. |
| Text-to-Speech (TTS) | `bulbul:v4-flash` (`POST /text-to-speech`) | Synthesizes base64 WAV audio using language-matched speakers (`multilingual.resolve_speaker`). |
| Document Parsing | Document AI (`POST /doc-ai/v1/job/parse`) | Asynchronous PDF/image parsing polled via `/status` and `/results` for Builder uploads. |
| Custom voices | Instant Voice Cloning (`/voices/create`, `/voices/clone`, `/voices/delete/{id}`) | Creates a workspace voice, synthesizes speech and deletes the provider reference. |

## Supported languages and preset voices

| Language | Code | Default speaker |
| --- | --- | --- |
| English | `en-IN` | `ishita_en_customer` |
| हिन्दी | `hi-IN` | `roopa_hi_conversational` |
| ગુજરાતી | `gu-IN` | `pooja_gu_customer` |
| தமிழ் | `ta-IN` | `nila_ta_customer` |
| తెలుగు | `te-IN` | `sravani_te_companion` |
| ಕನ್ನಡ | `kn-IN` | `sahana_kn_customer` |
| বাংলা | `bn-IN` | `arnab_bn_conversation` |
| मराठी | `mr-IN` | `ishita_mr_conversational` |
| മലയാളം | `ml-IN` | `anagha_ml_companion` |
| ਪੰਜਾਬੀ | `pa-IN` | `anand_pa_conversation` |
| Odia / ଓଡ଼ିଆ | `od-IN` | `ipsita_or_customer` |

Voice Soul supports all 11 languages above. Each assistant can offer a subset. The [PayFlow demo](https://voicesoul.runs-on.dev/demo) offers English, Hindi, Tamil, Telugu, Kannada, Bangla and Odia.

Preset voices switch to a compatible speaker when the visitor changes languages. A saved custom voice can speak across enabled languages. For Latin-script Hinglish or Gujlish, selecting the intended language can improve detection.

## Application Routes

| Route | Access | Purpose |
| --- | --- | --- |
| `/` | Public | Interactive voice guide to all eight pages, 11-language greeting preview, Gujarati conversation, use cases and installation preview. |
| `/studio` | Public introduction, signed-in workspace | Overview, assistant selection, Content, Voice identity, Agent, Widget and Usage. |
| `/builder` | Sign in to manage widgets | Quick Builder for URL or text setup, Document AI uploads, previews, embed code and handoff to Studio. |
| `/docs` | Public | Copy-ready install guide (HTML, Next.js, React / Vite) and script tag attribute reference. |
| `/lab` | Public (demo) / Signed-in (own widgets) | Voice Soul Intelligence Lab: single query or 7-case batch probe with scores, citations, flags, stage latency bars, and raw JSON. |
| `/demo` | Public | PayFlow India sandbox embedding `/widget.js` live. |
| `/login` | Public | Dedicated Sign In / Create Account page. |
| `/preview/[siteId]` | Signed-in owner or signed-in demo viewer | Inspect indexed pages, summaries, FAQs and raw JSON. |

## Tests and benchmarks

From `backend`, activate the virtual environment created during setup and run the backend tests.

```sh
python -m unittest discover -s tests -v
python eval/run_eval.py --out-json eval/results.json --out-md eval/results.md
```

The offline suite checks homepage guide retrieval and follow-ups, saved source edits, and long replies for preset and custom voices. It uses simulated speech responses to verify that the final words reach synthesis and the audio frames play in order.

The database integration test requires a **disposable empty** `TEST_POSTGRES_URL` separate from `DATABASE_URL`. It skips when unset. The [offline benchmark](backend/eval/results.md) measures keyword retrieval, language detection and guardrails on 25 cases. Live model quality, voice latency and vector relevance need separate evaluation.

From `frontend`, run the frontend checks.

```sh
npx tsc --noEmit
node --check public/widget.js
npm run build
```

### Browser check for conversation isolation

With the frontend running at `http://localhost:3000`, run `node tests/conversation.cjs` from `frontend` with `playwright-core` and its Chromium browser installed. The test uses a simulated microphone and mocked API responses. It checks that follow-ups include history and that the first request after sign-out, page reload or widget closure contains no previous messages.

## Documentation

| Guide | What it covers |
| --- | --- |
| [Studio](docs/STUDIO.md) | Source limits, voice consent, assistant configuration, daily quotas and browser testing |
| [PostgreSQL and pgvector](docs/POSTGRES.md) | Supabase setup, JSON import, deployment checks and vector coverage |
| [User guide](docs/USER_GUIDE.md) | Builder, Document AI and embed examples for HTML, React and Next.js |
| [Use cases](docs/USE_CASES.md) | Examples for shops, clinics, education and software support |
| [API reference](docs/API_REFERENCE.md) | Authentication, requests, responses and rate limits |
| [Architecture and security](docs/ARCHITECTURE_AND_SECURITY.md) | Retrieval pipeline, safeguards and operational limits |
| [Backend environment template](backend/.env.example) | Storage, API keys, crawl settings and usage limits |

© 2026 Keval Parmar. All rights reserved. Built with Sarvam AI and Astryx.
