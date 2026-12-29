import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import retrieval
import database
import knowledge

DATA_DIR = Path(__file__).parent / "data"
SITES_DIR = DATA_DIR / "sites"
LEGACY_SITES_FILE = DATA_DIR / "sites.json"

# Mtime-aware in-memory cache to eliminate redundant disk reads on every voice request
_site_cache: Dict[str, Tuple[float, Dict]] = {}


def _atomic_write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.stem}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise

DEFAULT_VOICE_SOUL_SITE = {
    "id": "voice-soul",
    "owner_id": "public",
    "is_public_demo": True,
    "name": "Voice Soul",
    "url": "https://voicesoul.runs-on.dev",
    "description": "One script tag that gives any website a grounded, multilingual Indic voice assistant powered end-to-end by Sarvam AI.",
    "languages": [
        "en-IN",
        "hi-IN",
        "gu-IN",
        "ta-IN",
        "te-IN",
        "kn-IN",
        "bn-IN",
        "mr-IN",
        "ml-IN",
        "pa-IN",
        "od-IN",
    ],
    "voice": "ishita_en_customer",
    "greeting": "Hi! Ask me anything about Voice Soul, its pages, languages, builder, or Sarvam AI stack.",
    "theme_color": "#3333CC",
    "position": "bottom-right",
    "created_at": datetime.now(timezone.utc).isoformat(),
    "meta": {
        "version": 2,
        "tagline": "Voice Soul product help and step-by-step walkthroughs: Studio assistant setup, clone my own voice, recording and consent, content indexing, agent settings, Quick Builder, install and test widgets, account, Docs, Demo, Lab and Preview.",
        "pages_crawled": 8,
        "fetcher": "seeded",
    },
    "keyterms": [
        "Voice Soul",
        "Studio", "Quick Builder", "Clone my voice", "Voice identity",
        "Sarvam AI",
        "Saaras v4",
        "Mayura v1",
        "Sarvam Prism",
        "Sarvam 105B",
        "Bulbul v4-flash",
        "Document AI",
        "widget.js",
        "Shadow DOM",
        "BM25",
        "Intelligence Lab",
        "Widget Builder",
        "PayFlow India",
        "Keval Parmar",
        "Astryx",
        "FastAPI",
        "Next.js",
        "Scrapling",
        "Hinglish",
        "Gujlish",
        "Odia",
    ],
    "contact": {"email": None, "socials": {}},
    "sections": [
        {
            "id": "studio-start", "category": "studio", "url": "/studio",
            "title": "Studio walkthrough: how to get started and create an assistant",
            "keywords": ["guide", "steps", "walk me through", "setup", "beginner", "start", "overview", "quick builder"],
            "summary": "Quick Builder is for a simple widget. Studio manages content, voice cloning, agent behavior, widget installation and usage.",
            "text": (
                "For a quick widget, sign in to Quick Builder, enter a site name and URL or paste text, choose languages and a voice, then copy the embed code. "
                "For guided setup, sign in to Studio and select an assistant in Workspace or choose Create assistant and name it. "
                "First add a website or FAQ in Content. Next pick a voice in Voice identity or keep the default. "
                "Test answers with a question covered by your content, then install from Widget. "
                "Overview shows enabled sources and Test assistant. Usage shows activity and quotas. On mobile open the hamburger menu to find Studio."
            ),
        },
        {
            "id": "studio-clone", "category": "studio", "url": "/studio",
            "title": "How to clone my voice step by step",
            "keywords": ["clone", "cloning", "my own voice", "custom voice", "record", "sound like me", "voice identity", "guide"],
            "summary": "Studio offers experimental cloning of your own voice with a fresh spoken consent phrase.",
            "text": (
                "Sign in to Studio, select or create an assistant, then choose Clone my voice in Overview or Voice identity. "
                "Name your voice, choose your recording language and select Show my reading script. "
                "Choose Start recording, allow the microphone and wait for the timer. Read the displayed English consent phrase exactly, then the sample in your chosen language in one take. "
                "Play it back, confirm you are the only speaker and own and authorize the recording, then choose Verify and create voice. "
                "Select Use voice for your assistant and test it. Only clone your own voice. The homepage mic explains the steps and cannot record a clone or change settings."
            ),
        },
        {
            "id": "studio-recording", "category": "studio", "url": "/studio",
            "title": "Troubleshoot voice cloning, expired phrases and WAV uploads",
            "keywords": ["failed", "verification", "recording", "microphone", "permission", "expired", "wav", "seconds"],
            "summary": "Use a fresh script and a clear recording with only your own voice.",
            "text": (
                "If the phrase expires, choose Get a new phrase and record again. Allow microphone access over HTTPS and record in a quiet room. "
                "The recorder stops after 14 seconds. Alternatively choose Upload a WAV file instead. Include the displayed English consent phrase and sample together in a single 10 to 15 second mono 16-bit PCM WAV, 16 to 48 kHz, up to 1.5 MB. "
                "If verification fails, review the error and request a fresh script before retrying. A saved custom voice can also be selected from Quick Builder's voice dropdown."
            ),
        },
        {
            "id": "studio-content", "category": "studio", "url": "/studio",
            "title": "Add, edit and index content for a saved assistant",
            "keywords": ["source", "website", "URL", "upload", "FAQ", "indexing", "missing answers", "reindex", "saved"],
            "summary": "Content controls the sources an assistant searches for answers.",
            "text": (
                "In Studio choose your assistant and open Content. Select Add another source if a source is already selected. "
                "Choose Website, enter a source name and public URL, set link depth and page limit, then choose Add source. "
                "For an FAQ enter the question and answer. Document uploads accept PDF, DOCX, TXT, Markdown or CSV up to 5 MB. "
                "Indexing makes the content searchable. If answers are missing, check that the source is enabled, inspect the page report and test a question the source answers directly. "
                "Select a saved website or text source and Save changes to edit it. Reindex after a website changes. Quick Builder imports are read-only snapshots."
            ),
        },
        {
            "id": "studio-widget", "category": "studio", "url": "/studio",
            "title": "Set languages, test answers and install the Studio widget",
            "keywords": ["agent", "language", "preset", "speed", "test", "embed", "install", "publish", "widget"],
            "summary": "Configure Voice identity and Agent, then test and copy the widget code.",
            "text": (
                "In Studio open Voice identity, choose a voice from the dropdown, adjust speed, preview and select Save profile. "
                "In Agent choose conversation languages, set instructions and grounding, then Save agent. "
                "Choose Test assistant in Overview and ask about your saved content. In Widget customize appearance and greeting, select Save widget, then Copy embed. "
                "Paste the script before the closing body tag on your site and publish it. Docs has HTML, Next.js and React examples. Test the installed widget with a real question."
            ),
        },
        {
            "id": "s1",
            "category": "overview",
            "title": "About Voice Soul",
            "url": "/",
            "summary": "Voice Soul turns any website into a grounded, multilingual Indic voice assistant with one script tag, powered end-to-end by Sarvam AI.",
            "facts": [
                "Built by Keval Parmar for the Sarvam AI Year-End Hackathon (Open Initiative Track).",
                "Supports 11 languages (10 Indian languages plus English) and code-switched Hinglish and Gujlish.",
                "Visitors tap a floating button, speak or type, and hear a concise cited answer spoken back in their own language.",
                "Built with FastAPI (Python), Next.js 15, React 19, Astryx, and a standalone Shadow DOM widget.js.",
            ],
            "keywords": [
                "about",
                "what",
                "overview",
                "creator",
                "built",
                "author",
                "keval",
                "parmar",
                "hackathon",
                "purpose",
                "summary",
                "intro",
            ],
            "text": (
                "Voice Soul is a single script tag that gives any website a grounded, multilingual Indic voice assistant, "
                "powered end-to-end by Sarvam AI. Built by Keval Parmar for the Sarvam AI Year-End Hackathon (Open Initiative Track), "
                "it lets visitors tap a floating button, ask questions by voice or text in 11 languages (10 Indian languages and English) "
                "plus code-switched Hinglish and Gujlish, and hear a concise, cited answer spoken back in their own language with zero CSS conflicts."
            ),
        },
        {
            "id": "s2",
            "category": "navigation",
            "title": "All Pages & Site Navigation",
            "url": "/",
            "summary": "Voice Soul has 8 pages: Home (/), Studio (/studio), Quick Builder (/builder), Docs (/docs), Live Demo (/demo), Intelligence Lab (/lab), Login (/login), and Preview (/preview/[siteId]).",
            "facts": [
                "Top bar links: Voice Soul logo (Home /), Builder (/builder), Docs (/docs), Live demo (/demo), Lab (/lab), Light/Dark theme toggle, and Sign in or Sign out.",
                "Public pages: Home (/), Docs (/docs), Live Demo (/demo), Login (/login), and Intelligence Lab (/lab for demo-payflow).",
                "Signed-in workspaces: Studio (/studio), Quick Builder (/builder) and Preview (/preview/[siteId]) for your own widgets.",
                "Theme defaults to light mode and saves your preference locally. Footer links to Developer docs and Live demo.",
            ],
            "keywords": [
                "page",
                "pages",
                "all pages",
                "every page",
                "route",
                "routes",
                "navigation",
                "nav",
                "menu",
                "sitemap",
                "tabs",
                "sections",
                "theme",
                "dark mode",
                "light mode",
                "footer",
                "header",
            ],
            "text": (
                "Voice Soul has 8 application pages. Public pages are Home (/), Docs (/docs), Live Demo (/demo), Login (/login), "
                "and Intelligence Lab (/lab, which tests demo-payflow publicly and private widgets when signed in). Private owner-only pages "
                "are the workspaces in Studio (/studio) and Quick Builder (/builder), plus Preview & Knowledge Inspector (/preview/[siteId]). "
                "The top navigation bar contains the Voice Soul logo, Quick Builder, Docs, Live demo, Lab, Studio, a light/dark theme toggle "
                "(defaulting to light mode and saved locally), and a Sign in / Sign out button. The footer credits Keval Parmar and Sarvam AI "
                "with links to Developer docs and Live demo."
            ),
        },
        {
            "id": "s3",
            "category": "page",
            "title": "Home Page (/)",
            "url": "/",
            "summary": "The Home page introduces Voice Soul with an interactive hero mic, 11-language greeting preview, Gujarati walkthrough, 6 use cases, and an animated install preview.",
            "facts": [
                "Hero section has the headline 'Give your website a voice.', CTAs to Create a widget (/builder) and Explore the demo (/demo), and the live voice mic button with reactive WebGL aurora and canvas waveform.",
                "Languages section previews sample greetings across all 11 languages.",
                "Story section shows a 3-step Gujarati conversation: spoken question, English transcript/meaning, and grounded Gujarati spoken reply (no autoplay audio).",
                "Use Cases section is a keyboard-accessible tab explorer covering 6 scenarios, followed by a typed-out script tag install preview and final CTA to /builder.",
            ],
            "keywords": [
                "home",
                "homepage",
                "landing",
                "hero",
                "mic",
                "microphone",
                "button",
                "waveform",
                "aurora",
                "greeting",
                "story",
                "walkthrough",
                "install preview",
            ],
            "text": (
                "The Home page (/) showcases Voice Soul through five sections. First, the hero features an interactive microphone button "
                "that answers questions about Voice Soul itself, paired with a reactive WebGL aurora background and canvas waveform "
                "(respecting reduced motion), plus links to /builder and /demo and a copyable reply card. Second, the Languages section "
                "lets visitors click any of the 11 supported languages to preview sample greetings. Third, the Story section walks through "
                "one Gujarati question end-to-end (spoken question, English meaning, grounded Gujarati spoken reply) with no autoplay audio. "
                "Fourth, the Use Cases section offers an interactive 6-industry tab explorer. Fifth, the Install Preview animates a single "
                "script tag appearing next to a mock browser widget, ending with a call to action to create a widget in /builder."
            ),
        },
        {
            "id": "s4",
            "category": "page",
            "title": "Widget Builder Page (/builder)",
            "url": "/builder",
            "summary": "A private, signed-in 3-column workspace to create widgets from a URL, pasted text, or PDF/image upload, customize style and voices, and copy the embed snippet.",
            "facts": [
                "Left column: list of your private widgets with select, refresh, link to Preview (/preview/[siteId]), and delete with a confirmation dialog.",
                "Center column: form with Site name, Website URL (sitemap-first crawl) OR pasted content (up to 50,000 chars, takes priority over URL), PDF/image upload via Document AI (<= 15 MB, attached to an existing selected widget), Greeting (<= 300 chars), 11 language chips, Voice selector for presets and saved custom voices, Position (bottom-right or bottom-left), and 7 Accent colors.",
                "Accent color presets: Saffron (#FF8A2A), Deep Saffron (#ea580c), Indigo (#3333CC), Midnight (#15132B), Teal (#0f766e), Blue (#2563eb), Violet (#7c3aed).",
                "Right column: live visual widget preview and copy-ready HTML embed snippet. Signed-out visitors see a welcome screen with Sign in / Create account and a demo link.",
            ],
            "keywords": [
                "builder",
                "create",
                "widget builder",
                "customize",
                "colors",
                "accent",
                "position",
                "greeting",
                "paste",
                "raw text",
                "upload",
                "pdf",
                "delete",
                "manage",
                "snippet",
                "workspace",
            ],
            "text": (
                "The Widget Builder (/builder) is a private 3-column workspace for signed-in users (stacking on mobile). "
                "Signed-out visitors see a welcome screen with Create account and Sign in buttons, a link to /demo, and a sample preview. "
                "When signed in, the left column lists your private widgets with refresh, select, preview link, and delete confirmation. "
                "The center column has the creation form: site name, website URL (crawled sitemap-first) or pasted text up to 50,000 characters "
                "(pasted text takes precedence over crawling), optional PDF or image upload via Sarvam Document AI (up to 15 MB, attached to "
                "an existing selected widget), greeting (max 300 characters), multi-select language chips for all 11 languages, default voice "
                "selector, corner position (bottom-right or bottom-left), and 7 accent colors (Saffron, Deep Saffron, Indigo, Midnight, Teal, "
                "Blue, and Violet). The right column displays a live bubble and button preview plus the copy-ready script embed code."
            ),
        },
        {
            "id": "s5",
            "category": "page",
            "title": "Preview & Knowledge Inspector (/preview/[siteId])",
            "url": "/preview/[siteId]",
            "summary": "An owner-only page that mounts your real widget live so you can test voice queries and inspect crawled pages, summaries, auto-extracted FAQs, keyterms, and raw JSON.",
            "facts": [
                "Mounts the real widget.js live with your widget's settings so you can test before deploying to your production site.",
                "Top metric cards show Pages crawled, Sections, FAQs, and Languages.",
                "Four tabs: Content (searchable sections with categories, summaries, and facts), FAQs (extracted Q&A pairs plus STT keyterms), Pages (recorded URLs), and Embed & JSON (copy-ready script tag and full structured JSON).",
                "Includes a Back to builder button, Live preview active badge, and Open site link.",
            ],
            "keywords": [
                "preview",
                "inspect",
                "inspector",
                "json",
                "sections",
                "faqs",
                "keyterms",
                "pages crawled",
                "siteid",
                "verify",
                "check",
                "test widget",
            ],
            "text": (
                "The Preview page (/preview/[siteId]) is a private owner-only (or public demo) workspace for verifying a widget before "
                "embedding it on a live site. It mounts widget.js live right on the page so you can test voice and text questions immediately. "
                "It shows 4 summary metric cards (Pages crawled, Sections, FAQs, and Languages) and 4 tabs: Content (searchable indexed sections "
                "with categories, summaries, and bullet facts), FAQs (auto-extracted Q&A pairs plus extracted STT keyterms), Pages (clickable list "
                "of crawled URLs), and Embed & JSON (copy-ready embed snippet and the raw structured JSON stored for the widget)."
            ),
        },
        {
            "id": "s6",
            "category": "page",
            "title": "Docs & Install Guide Page (/docs)",
            "url": "/docs",
            "summary": "Public developer documentation with copy-ready embed snippets for Plain HTML, Next.js, and React / Vite, plus the script tag attribute reference.",
            "facts": [
                "Three framework tabs: Plain HTML (index.html before </body>), Next.js App Router (next/script with strategy='afterInteractive'), and React / Vite (index.html).",
                "Script options documented: data-site-id (required), data-api-url, data-langs, data-theme-color, data-position (bottom-right or bottom-left), and data-greeting.",
                "Includes quick links to Open builder (/builder) and Try live demo (/demo).",
            ],
            "keywords": [
                "docs",
                "documentation",
                "install",
                "embed",
                "script",
                "html",
                "nextjs",
                "next.js",
                "react",
                "vite",
                "attributes",
                "options",
                "data-site-id",
                "data-api-url",
                "data-langs",
                "setup",
                "integrate",
            ],
            "text": (
                "The Docs page (/docs) is the public installation guide. It provides copy-ready embed snippets across three tabs: "
                "Plain HTML (pasted before the closing body tag), Next.js App Router (using next/script with strategy='afterInteractive'), "
                "and React / Vite (in index.html). Alongside the snippets is a script options reference explaining data-site-id (required), "
                "data-api-url, data-langs (comma-separated BCP-47 codes), data-theme-color (hex accent), data-position (bottom-right or "
                "bottom-left), and data-greeting, plus links to the Builder and Live Demo."
            ),
        },
        {
            "id": "s7",
            "category": "page",
            "title": "Live Demo Page (/demo)",
            "url": "/demo",
            "summary": "A public sandbox page embedding widget.js live against the sample PayFlow India website, complete with copyable prompts in 5 languages.",
            "facts": [
                "Embeds widget.js live in the bottom corner using the demo-payflow (PayFlow India) sample site.",
                "Provides 5 copyable sample questions in Odia, English, Hindi, Tamil, and Telugu.",
                "Shows a PayFlow India quick-reference card covering UPI fees, settlement speeds, and GST invoices, plus a link to Create a widget (/builder).",
            ],
            "keywords": [
                "demo",
                "live demo",
                "sandbox",
                "payflow",
                "sample",
                "try",
                "prompts",
                "example site",
                "ask with voice",
            ],
            "text": (
                "The Live Demo page (/demo) is a public sandbox where anyone can test the real embedded Ask with Voice widget in the bottom corner. "
                "It runs against the sample PayFlow India fintech site (UPI fees, T+1 and instant settlements, and GST invoicing to Tally, Zoho Books, "
                "and ClearTax). The page provides 5 copyable sample prompts in Odia, English, Hindi, Tamil, and Telugu, a quick-reference fact card "
                "for PayFlow India, and a link to create your own widget in /builder."
            ),
        },
        {
            "id": "s8",
            "category": "page",
            "title": "Intelligence Lab Page (/lab)",
            "url": "/lab",
            "summary": "An interactive QA and debugging console that probes /api/voice-ask with single questions or a 7-case multilingual and adversarial batch.",
            "facts": [
                "Signed-out visitors can test PayFlow India (demo-payflow); signed-in users can also select any of their private widgets.",
                "Supports Auto-detect or manually forcing any of the 11 languages.",
                "Run preset batch (7) executes: EN, HI, GU, Hinglish, Unanswerable (abstention), Escalation (needs_human), and Prompt Injection.",
                "Displays summary metrics (runs, avg latency, abstained, blocked, needs human) and per-run transcript, translated query, detected vs requested language, BM25 retrieval score, evidence count, stage latency breakdown bars, citations, TTS playback, and raw JSON.",
            ],
            "keywords": [
                "lab",
                "intelligence lab",
                "test",
                "testing",
                "debug",
                "qa",
                "batch",
                "preset",
                "latency",
                "score",
                "bm25",
                "citations",
                "eval",
                "benchmark",
                "probe",
                "inspect",
            ],
            "text": (
                "The Intelligence Lab (/lab) is Voice Soul's interactive QA and debugging console that calls POST /api/voice-ask directly. "
                "Public visitors can test the demo-payflow widget, while signed-in users can also test any of their private widgets. "
                "You can pick a requested language or leave it on Auto-detect, run a custom question, or click Run preset batch (7) to test "
                "English, Hindi, Gujarati, Hinglish, an unanswerable sports question, a human escalation request, and a prompt-injection attack. "
                "A summary bar tracks runs, average latency, abstentions, blocked injections, and escalations, and each result card shows the "
                "transcript, translated query, detected vs requested language, BM25 score, evidence count, per-stage latency bars (stt, translate, "
                "prism, retrieval, llm, tts), verified citations, Play TTS audio, and a raw JSON view."
            ),
        },
        {
            "id": "s9",
            "category": "page",
            "title": "Login & Accounts Page (/login)",
            "url": "/login",
            "summary": "Dedicated Sign In and Create Account page (plus top-nav modal) protecting private widget workspaces while keeping embedded visitor chat public.",
            "facts": [
                "Supports switching between Sign In and Create Account (name, email, password min 6 chars) and redirects to /builder on success.",
                "Passwords are hashed with salted scrypt (with dummy check against timing leaks); Bearer session tokens expire after SESSION_TTL_HOURS (default 168h / 7 days).",
                "Strict owner isolation: only the widget owner can view, upload documents to, preview, or delete their widgets.",
                "Embedded widget.js calls POST /api/voice-ask publicly, so website visitors never need an account.",
            ],
            "keywords": [
                "login",
                "sign in",
                "signin",
                "signup",
                "register",
                "account",
                "auth",
                "authentication",
                "password",
                "session",
                "token",
                "private",
                "workspace",
                "isolation",
                "visitor login",
            ],
            "text": (
                "The Login page (/login) and top-nav Sign In dialog handle Sign In and Create Account with email, password (minimum 6 characters), "
                "and optional full name, redirecting to /builder after authentication. Passwords use salted scrypt hashing, and session tokens "
                "are Bearer tokens expiring after 168 hours (7 days) by default. Workspaces are strictly isolated per owner: only you can inspect, "
                "upload documents to, preview, or delete your widgets. Embedded widget.js calls POST /api/voice-ask publicly, so visitors on your "
                "website never need to sign in."
            ),
        },
        {
            "id": "s10",
            "category": "features",
            "title": "Supported Languages & Voices (11 Languages)",
            "url": "/#languages",
            "summary": "Voice Soul supports 11 languages (10 Indian languages plus English) and Hinglish/Gujlish with automatic script detection and matched Bulbul v4-flash speakers.",
            "facts": [
                "Supported languages and default Bulbul v4-flash voices: English (en-IN, ishita_en_customer), Hindi (hi-IN, roopa_hi_conversational), Gujarati (gu-IN, pooja_gu_customer), Tamil (ta-IN, nila_ta_customer), Telugu (te-IN, sravani_te_companion), Kannada (kn-IN, sahana_kn_customer), Bengali (bn-IN, arnab_bn_conversation), Marathi (mr-IN, ishita_mr_conversational), Malayalam (ml-IN, anagha_ml_companion), Punjabi (pa-IN, anand_pa_conversation), and Odia (od-IN, ipsita_or_customer).",
                "Also offers a Hinglish voice option (ishita_enhi_customer) in the Builder.",
                "Detects language via Unicode script ranges (with Marathi disambiguation in Devanagari) plus conversation history continuity.",
                "Automatically switches speakers when a visitor speaks or types in a different language than the widget default.",
            ],
            "keywords": [
                "language",
                "languages",
                "voice",
                "voices",
                "speaker",
                "speakers",
                "english",
                "hindi",
                "gujarati",
                "tamil",
                "telugu",
                "kannada",
                "bengali",
                "marathi",
                "malayalam",
                "punjabi",
                "odia",
                "hinglish",
                "gujlish",
                "multilingual",
                "bhasha",
                "tts",
                "accent",
            ],
            "text": (
                "Voice Soul supports 11 languages plus code-switched Hinglish and Gujlish: English (en-IN, Ishita), Hindi (hi-IN, Roopa), "
                "Gujarati (gu-IN, Pooja), Tamil (ta-IN, Nila), Telugu (te-IN, Sravani), Kannada (kn-IN, Sahana), Bengali (bn-IN, Arnab), "
                "Marathi (mr-IN, Ishita), Malayalam (ml-IN, Anagha), Punjabi (pa-IN, Anand), and Odia (od-IN, Ipsita), plus a Hinglish speaker "
                "(ishita_enhi_customer). It detects language using Unicode script ranges (including Marathi disambiguation in Devanagari) and "
                "conversation-turn continuity, and automatically switches to a matching Bulbul v4-flash speaker if a visitor asks in a different language."
            ),
        },
        {
            "id": "s11",
            "category": "docs",
            "title": "Widget Runtime, Crawler & Sarvam AI Stack",
            "url": "/docs",
            "summary": "Combines a Shadow DOM widget.js, an SSRF-safe sitemap-first crawler, Document AI uploads, and 7 Sarvam AI capabilities via a FastAPI backend.",
            "facts": [
                "Sarvam AI stack: saaras:v4 (STT with up to 50 keyterms), mayura:v1 (modern-colloquial translation to English), sarvam-prism (System-1 scope, intent, and needs_human triage), sarvam-105b (page/doc JSON structuring), sarvam-105b-conversations (grounded 1-3 sentence spoken replies with [ABSTAIN]), bulbul:v4-flash (TTS WAV), and Document AI (async PDF/image parsing).",
                "widget.js mounts inside an open Shadow DOM, negotiates audio/webm or audio/mp4 (30s cap), offers a text-input fallback, remembers the last 6 conversation turns, renders contact handoff chips, and still shows text if TTS fails.",
                "Sitemap-first crawler reads robots.txt, /sitemap.xml, and nested sitemaps (default 25 pages, max 50) using Scrapling with safe_httpx_get fallback, boilerplate removal, duplicate hashing, and FAQ extraction; optional browser fallback for SPAs.",
                "Document AI accepts PDF, PNG, JPG, JPEG, and WEBP up to 15 MB (validated by extension, MIME, and magic bytes) and appends parsed pages directly to the site's JSON.",
                "REST API (v0.3.0): /api/health, /api/demo-site, /api/auth/{register,login,logout,me}, /api/sites, /api/sites/{site_id}, /api/sites/{site_id}/documents, and public /api/voice-ask.",
            ],
            "keywords": [
                "sarvam",
                "model",
                "models",
                "stack",
                "architecture",
                "pipeline",
                "saaras",
                "mayura",
                "prism",
                "105b",
                "bulbul",
                "document ai",
                "doc ai",
                "crawler",
                "sitemap",
                "scrapling",
                "shadow dom",
                "widget.js",
                "api",
                "endpoint",
                "endpoints",
                "backend",
                "fastapi",
                "nextjs",
                "pdf",
                "upload",
                "history",
                "memory",
                "turns",
            ],
            "text": (
                "Voice Soul uses 7 Sarvam AI capabilities end-to-end: saaras:v4 for speech-to-text (with up to 50 site keyterms), "
                "mayura:v1 for cross-lingual translation to English in parallel with sarvam-prism for System-1 scope, intent, and human-escalation "
                "triage, sarvam-105b to structure crawled pages and documents into JSON, sarvam-105b-conversations for grounded 1 to 3 sentence spoken "
                "answers with a strict [ABSTAIN] protocol, bulbul:v4-flash for TTS audio, and Document AI to parse PDF and image uploads (up to 15 MB). "
                "The standalone widget.js runs inside an open Shadow DOM for zero CSS conflicts, caps recordings at 30 seconds (WebM or MP4), falls back "
                "to typed input or text-only answers if mic or TTS fails, keeps the last 6 conversation turns, and shows safe contact handoff links. "
                "Ingestion uses an SSRF-safe sitemap-first crawler (Scrapling with httpx fallback, up to 25 default / 50 max pages) that strips boilerplate, "
                "skips duplicates, and extracts FAQs from JSON-LD, details, definition lists, and question headings. The FastAPI v0.3.0 backend exposes "
                "/api/health, /api/demo-site, /api/auth/*, owner-scoped /api/sites* (including /documents), and public /api/voice-ask."
            ),
        },
        {
            "id": "s12",
            "category": "security",
            "title": "Security, Use Cases, Benchmarks & Limitations",
            "url": "/#use-cases",
            "summary": "Hardened with SSRF checks, prompt-injection guards, rate limits, weighted BM25 abstention, and citation checks; includes 6 use-case blueprints and honest limitations.",
            "facts": [
                "Security: SSRF validation on every redirect hop (2 MB crawl cap), prompt-injection guard before LLM, XML-delimited <website_evidence> and <visitor_question>, XSS-safe widget.js rendering, atomic JSON writes (fsync + os.replace), and upload validation (10 MB audio, 15 MB doc).",
                "Rate limits: POST /api/voice-ask allows 30 req/60s per IP and 120 req/60s per site; auth endpoints allow 20 req/300s per IP.",
                "Retrieval: weighted BM25 with EN/HI/GU/Odia aliases, brand-token filtering, RETRIEVAL_MIN_SCORE (default 0.35), semantic record selection fallback on non-English keyword misses, and post-generation citation verification.",
                "6 use cases: Handicraft & artisan shops, Clinics & wellness, Regional D2C food & spices, Education & coaching, SaaS & developer tools, and Portfolios & consulting.",
                "Verified offline status: 32/32 backend tests passing; PayFlow offline benchmark achieved 93.8% retrieval hit rate, 92.0% abstention accuracy, and 100% prompt-injection blocking. Limitations: in-memory rate limits/cache, local JSON persistence unless backed by disk/DB, and live STT/LLM/TTS require SARVAM_API_KEY (otherwise runs in demo mode).",
            ],
            "keywords": [
                "security",
                "safe",
                "ssrf",
                "injection",
                "prompt injection",
                "hallucination",
                "abstain",
                "rate limit",
                "limit",
                "citation",
                "citations",
                "grounded",
                "use case",
                "use cases",
                "clinic",
                "shop",
                "handicraft",
                "food",
                "education",
                "saas",
                "portfolio",
                "benchmark",
                "test",
                "tests",
                "limitation",
                "limitations",
                "accuracy",
                "pricing",
                "cost",
                "free",
                "demo mode",
            ],
            "text": (
                "Voice Soul prevents hallucinations and attacks with a deterministic prompt-injection guard before calling the LLM, "
                "XML-delimited evidence, field-weighted BM25 retrieval (default threshold 0.35, with EN/HI/GU/Odia aliases, brand-token filtering, "
                "and semantic record-matching fallback on non-English misses), a strict [ABSTAIN] protocol, and post-generation citation verification. "
                "Security includes SSRF blocking on every redirect hop (2 MB crawl cap), upload validation (10 MB audio, 15 MB docs), XSS-safe Shadow DOM "
                "rendering, atomic JSON writes, and sliding-window rate limits (30/min per IP and 120/min per site on voice-ask; 20/5 min per IP on auth). "
                "The Use-Case Cookbook covers 6 blueprints: handicraft shops, clinics & wellness, D2C food & mithai, education & coaching, SaaS docs, "
                "and portfolios/consulting. Automated checks show 32/32 backend tests passing, and the PayFlow offline benchmark reports 93.8% retrieval "
                "hit rate, 92.0% abstention accuracy, and 100% injection blocking. Known limitations: rate limits and caches are in-memory per process, "
                "JSON files need persistent storage in serverless hosting, and live voice/LLM/TTS features require SARVAM_API_KEY (otherwise demo mode runs)."
            ),
        },
    ],
    "faqs": [
        {
            "q": "What is Voice Soul?",
            "a": "Voice Soul is a single script tag that gives any website a grounded, multilingual Indic voice assistant powered end-to-end by Sarvam AI. It was built by Keval Parmar for the Sarvam AI Year-End Hackathon.",
            "url": "/",
        },
        {
            "q": "What pages are in Voice Soul and what does each page do?",
            "a": "Voice Soul has 8 pages: Home (/) for product help, Studio (/studio) for assistants and voice cloning, Quick Builder (/builder) to create and customize widgets, Docs (/docs) for HTML/Next.js/React install guides, Live Demo (/demo) with the PayFlow sandbox, Lab (/lab) for QA testing, Login (/login) for accounts, and Preview (/preview/[siteId]) to inspect crawled content and JSON.",
            "url": "/",
        },
        {
            "q": "What does the Builder page do?",
            "a": "The Builder (/builder) is a private 3-column workspace where signed-in users create widgets from a website URL, pasted text, or PDF/image uploads via Document AI, customize languages, voice, greeting, corner position, and accent color, and copy the embed script tag.",
            "url": "/builder",
        },
        {
            "q": "What does the Intelligence Lab page do?",
            "a": "The Intelligence Lab (/lab) lets you test single questions or a 7-case batch (EN, HI, GU, Hinglish, unanswerable, escalation, and prompt injection) and inspect transcripts, translations, BM25 scores, stage latency bars, citations, TTS audio, and raw JSON.",
            "url": "/lab",
        },
        {
            "q": "What does the Preview page do?",
            "a": "The Preview page (/preview/[siteId]) mounts your real widget live before deployment and shows 4 tabs: searchable Content sections, auto-extracted FAQs and keyterms, crawled Page URLs, and Embed snippet plus raw JSON.",
            "url": "/preview/[siteId]",
        },
        {
            "q": "What does the Docs page do?",
            "a": "The Docs page (/docs) provides copy-ready embed snippets for Plain HTML, Next.js (next/script), and React / Vite, along with documentation for every data-* script attribute.",
            "url": "/docs",
        },
        {
            "q": "What does the Live Demo page do?",
            "a": "The Live Demo page (/demo) runs the embedded Ask with Voice widget live on the sample PayFlow India website, with copyable sample prompts in Odia, English, Hindi, Tamil, and Telugu.",
            "url": "/demo",
        },
        {
            "q": "Which languages and voices does Voice Soul support?",
            "a": "Voice Soul supports 11 languages — English, Hindi, Gujarati, Tamil, Telugu, Kannada, Bengali, Marathi, Malayalam, Punjabi, and Odia — plus Hinglish and Gujlish, and automatically switches Bulbul v4-flash speakers to match the visitor's detected language.",
            "url": "/#languages",
        },
        {
            "q": "Which Sarvam AI models power Voice Soul?",
            "a": "Voice Soul uses saaras:v4 (STT), mayura:v1 (translation), sarvam-prism (System-1 scope and intent triage), sarvam-105b (page structuring), sarvam-105b-conversations (grounded voice answers), bulbul:v4-flash (TTS), and Document AI (PDF/image parsing).",
            "url": "/docs",
        },
        {
            "q": "Do visitors on my website need to log in to use the voice widget?",
            "a": "No. Visitors can use the homepage mic and embedded widgets without signing in. Sign in to manage assistants in Studio, clone your own voice, use Quick Builder or inspect your private Preview.",
            "url": "/login",
        },
        {
            "q": "Can I upload a PDF, brochure, or image to train my widget?",
            "a": "Yes. Create your widget in /builder, select it in the left list, and upload a PDF, PNG, JPG, JPEG, or WEBP file up to 15 MB. Sarvam Document AI parses it and merges it into your widget's knowledge base.",
            "url": "/builder",
        },
        {
            "q": "How does Voice Soul prevent hallucinations and prompt injections?",
            "a": "It runs a deterministic prompt-injection guard before the LLM, checks scope via Sarvam Prism, isolates evidence inside XML delimiters, enforces a BM25 score threshold (default 0.35) with strict [ABSTAIN], and verifies citations match retrieved evidence.",
            "url": "/lab",
        },
        {
            "q": "How do I install Voice Soul on my website?",
            "a": "Paste the generated script tag from /builder or /docs before the closing body tag (or use next/script in Next.js). It runs inside an isolated Shadow DOM so it will not break your site's CSS.",
            "url": "/docs",
        },
        {
            "q": "Who built Voice Soul?",
            "a": "Voice Soul was built by Keval Parmar for the Sarvam AI Year-End Hackathon (Open Initiative Track), powered by Sarvam AI and Astryx.",
            "url": "/",
        },
    ],
}

DEFAULT_DEMO_SITE = {
    "id": "demo-payflow",
    "owner_id": "public",
    "is_public_demo": True,
    "name": "PayFlow India",
    "url": "https://payflow.example.in",
    "description": "Instant UPI, payout automation, and GST-ready invoicing for Indian SMEs.",
    "languages": ["en-IN", "hi-IN", "ta-IN", "te-IN", "kn-IN", "bn-IN", "od-IN"],
    "voice": "ishita_en_customer",
    "greeting": "Namaste! Ask me anything about PayFlow pricing, UPI settlements, or API integration.",
    "theme_color": "#ea580c",
    "position": "bottom-right",
    "created_at": datetime.now(timezone.utc).isoformat(),
    "meta": {
        "tagline": "Instant UPI, payout automation, and GST-ready invoicing for Indian SMEs.",
        "pages_crawled": 5,
        "fetcher": "seeded",
    },
    "keyterms": ["PayFlow", "UPI", "GST", "Tally", "Zoho Books", "ClearTax", "T+1"],
    "contact": {"email": "support@payflow.example.in", "socials": {}},
    "sections": [
        {
            "id": "s1",
            "category": "pricing",
            "title": "Pricing & Transaction Fees",
            "url": "https://payflow.example.in/pricing",
            "summary": "0% fee on standard UPI collections up to ₹10 lakh/month, then 0.25% per transaction.",
            "facts": [
                "0% UPI fee up to ₹10 lakh/month",
                "0.25% per UPI transaction beyond ₹10 lakh/month",
                "1.8% flat on credit cards and netbanking",
                "No setup fee or annual maintenance charge",
            ],
            "keywords": ["pricing", "fee", "upi", "cost", "charges", "card", "netbanking"],
            "text": "PayFlow offers 0% fee on standard UPI collections up to ₹10 lakh/month. Beyond that, it is 0.25% per transaction. Credit card and netbanking settlements are 1.8% flat with no setup fee or annual maintenance charge.",
        },
        {
            "id": "s2",
            "category": "features",
            "title": "Settlement Speed",
            "url": "https://payflow.example.in/settlements",
            "summary": "Standard T+1 bank settlements, or instant 24x7 settlements under 15 seconds on the Growth plan.",
            "facts": ["T+1 standard settlement", "Instant 24x7 settlement under 15 seconds for ₹2 per payout"],
            "keywords": ["settlement", "speed", "instant", "payout", "bank", "t+1", "weekend"],
            "text": "Standard settlements happen T+1 directly to your linked Indian bank account. Instant settlements (under 15 seconds, 24x7 including weekends) are available on the Growth plan for ₹2 per payout.",
        },
        {
            "id": "s3",
            "category": "features",
            "title": "GST Invoicing & Compliance",
            "url": "https://payflow.example.in/gst",
            "summary": "Automatic GST-compliant invoices with HSN/SAC codes exported to Tally, Zoho Books, and ClearTax.",
            "facts": ["Auto GST invoices", "HSN/SAC code support", "Exports to Tally, Zoho Books, ClearTax"],
            "keywords": ["gst", "invoice", "tally", "zoho", "cleartax", "tax", "hsn", "sac"],
            "text": "Every payment automatically generates a GST-compliant invoice with HSN/SAC codes and exports directly to Tally, Zoho Books, and ClearTax.",
        },
        {
            "id": "s4",
            "category": "docs",
            "title": "Developer API & Webhooks",
            "url": "https://payflow.example.in/docs",
            "summary": "Integrate in under 10 minutes with Node.js, Python, or REST APIs and real-time webhooks.",
            "facts": ["Free test keys forever", "Events: payment.success, payout.failed, refund.processed"],
            "keywords": ["api", "sdk", "node", "python", "webhook", "developer", "integration"],
            "text": "Integrate in under 10 minutes using our Node.js, Python, or REST APIs. Test mode keys are free forever. Real-time webhooks notify you of payment.success, payout.failed, and refund.processed events.",
        },
        {
            "id": "s5",
            "category": "contact",
            "title": "Customer Support",
            "url": "https://payflow.example.in/support",
            "summary": "24x7 multilingual support across 6 Indian languages via phone, WhatsApp, and email.",
            "facts": ["English, Hindi, Tamil, Telugu, Kannada, Bengali", "support@payflow.example.in"],
            "keywords": ["support", "help", "contact", "email", "whatsapp", "phone", "24x7"],
            "text": "Support is available 24x7 in English, Hindi, Tamil, Telugu, Kannada, and Bengali via phone, WhatsApp, and email at support@payflow.example.in.",
        },
    ],
    "faqs": [
        {
            "q": "What are PayFlow's UPI transaction fees?",
            "a": "UPI collections are free up to ₹10 lakh per month, and 0.25% per transaction after that.",
        },
        {
            "q": "How fast are settlements?",
            "a": "Standard settlements are T+1. Instant 24x7 settlements happen in under 15 seconds for ₹2 per payout on the Growth plan.",
        },
        {
            "q": "Does PayFlow support GST export to Tally or Zoho Books?",
            "a": "Yes, every payment generates a GST invoice with HSN/SAC codes and exports directly to Tally, Zoho Books, and ClearTax.",
        },
    ],
}


def _site_path(site_id: str) -> Path:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", site_id)
    return SITES_DIR / f"{safe_id}.json"


def _ensure_store() -> None:
    SITES_DIR.mkdir(parents=True, exist_ok=True)
    demo_path = _site_path("demo-payflow")
    if not demo_path.exists():
        _atomic_write_json(demo_path, DEFAULT_DEMO_SITE)

    voice_soul_path = _site_path("voice-soul")
    needs_vs_seed = not voice_soul_path.exists()
    if not needs_vs_seed:
        try:
            existing_vs = json.loads(voice_soul_path.read_text(encoding="utf-8"))
            target_version = (DEFAULT_VOICE_SOUL_SITE.get("meta") or {}).get("version")
            if (existing_vs.get("meta") or {}).get("version") != target_version:
                needs_vs_seed = True
        except Exception:
            needs_vs_seed = True
    if needs_vs_seed:
        _atomic_write_json(voice_soul_path, DEFAULT_VOICE_SOUL_SITE)

    # One-time non-destructive migration from legacy single sites.json
    if LEGACY_SITES_FILE.exists():
        try:
            legacy = json.loads(LEGACY_SITES_FILE.read_text(encoding="utf-8"))
            if isinstance(legacy, dict):
                for sid, sdata in legacy.items():
                    if sid in ("demo-payflow", "voice-soul"):
                        continue
                    target = _site_path(sid)
                    if not target.exists():
                        _atomic_write_json(target, sdata)
        except Exception:
            pass


def _load_all() -> List[Dict]:
    _ensure_store()
    sites: List[Dict] = []
    for file in sorted(SITES_DIR.glob("*.json")):
        try:
            sites.append(json.loads(file.read_text(encoding="utf-8")))
        except Exception:
            continue
    return sites


def _with_compat_chunks(site: Dict) -> Dict:
    """Keep `sections` & `chunks` populated cleanly from page-wise `pages` for UI compatibility."""
    if site.get("sources") and site.get("page_index_version") != 2:
        # Reuse saved crawl snapshots without fetching URLs or changing storage on read.
        from copy import deepcopy
        site = deepcopy(site)
        knowledge.rebuild(site)
    if "pages" in site and site["pages"]:
        site = dict(site)
        if not site.get("sections"):
            site["sections"] = [
                {
                    "id": p.get("id", f"p{i + 1}"),
                    "category": p.get("category", "page"),
                    "title": p.get("title", "Page"),
                    "url": p.get("url", ""),
                    "summary": p.get("summary", ""),
                    "facts": p.get("key_points", []),
                    "keywords": p.get("keywords", []),
                    "text": p.get("text", p.get("summary", "")),
                }
                for i, p in enumerate(site["pages"])
            ]
        if not site.get("chunks"):
            site["chunks"] = [
                {
                    "id": p.get("id", f"p{i + 1}"),
                    "title": p.get("title", "Page"),
                    "url": p.get("url", ""),
                    "text": p.get("summary") or p.get("text", ""),
                }
                for i, p in enumerate(site["pages"])
            ]
    elif "chunks" not in site and "sections" in site:
        site = dict(site)
        site["chunks"] = [
            {
                "id": s.get("id", f"s{i + 1}"),
                "title": s.get("title", "Section"),
                "url": s.get("url", ""),
                "text": s.get("summary") or s.get("text", ""),
            }
            for i, s in enumerate(site.get("sections", []))
        ]
    return site


def list_sites_for_owner(owner_id: str) -> List[Dict]:
    return [
        _with_compat_chunks(s)
        for s in (database.list_sites(owner_id) if database.pool else _load_all())
        if s.get("owner_id") == owner_id and not s.get("is_public_demo")
    ]


def get_public_demo_site() -> Dict:
    site = get_site("demo-payflow")
    return site if site else _with_compat_chunks(DEFAULT_DEMO_SITE)


def get_site(site_id: str) -> Optional[Dict]:
    if database.pool:
        site = database.load_site(site_id)
        return _with_compat_chunks(site) if site else None
    _ensure_store()
    path = _site_path(site_id)
    if not path.exists():
        _site_cache.pop(site_id, None)
        return None
    try:
        mtime = path.stat().st_mtime
        cached = _site_cache.get(site_id)
        if cached and cached[0] == mtime:
            return dict(cached[1])
        loaded = _with_compat_chunks(json.loads(path.read_text(encoding="utf-8")))
        if site_id == "demo-payflow" and "od-IN" not in loaded["languages"]:
            loaded["languages"].append("od-IN")
        _site_cache[site_id] = (mtime, loaded)
        return dict(loaded)
    except Exception:
        return None


def save_site(site: Dict) -> Dict:
    if database.pool:
        with database.pool.connection() as db:
            database.save_site(db,site)
        return _with_compat_chunks(site)
    _ensure_store()
    path = _site_path(site["id"])
    _atomic_write_json(path, site)
    enriched = _with_compat_chunks(site)
    try:
        _site_cache[site["id"]] = (path.stat().st_mtime, enriched)
    except OSError:
        _site_cache.pop(site["id"], None)
    return dict(enriched)


def delete_site_for_owner(site_id: str, owner_id: str) -> Optional[str]:
    if database.pool:
        return database.delete_site(site_id,owner_id)
    _ensure_store()
    path = _site_path(site_id)
    if not path.exists():
        return None
    try:
        site = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if site.get("is_public_demo") or site.get("owner_id") != owner_id:
        return "forbidden"
    path.unlink(missing_ok=True)
    _site_cache.pop(site_id, None)
    return "deleted"


def retrieve_with_scores(
    site: Dict,
    query: str,
    top_k: int = 4,
    min_score: Optional[float] = None,
) -> Dict:
    """BM25-style scored retrieval with abstention threshold and duplicate suppression."""
    return retrieval.retrieve(site, query, top_k=top_k, min_score=min_score)


def retrieve_knowledge(site: Dict, query: str, top_k: int = 4) -> Tuple[List[Dict], List[Dict]]:
    """Backwards-compatible wrapper returning (top_items, top_faqs) above threshold."""
    result = retrieval.retrieve(site, query, top_k=top_k)
    return result["items"], result["faqs"]
