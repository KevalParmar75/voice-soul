import asyncio
import os
import re
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Dict, List, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import auth
import database
import semantic
import extractor
import knowledge
import multilingual
import retrieval
import sarvam_client
import security
import store
import studio
import meter

load_dotenv()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    database.start()
    worker = None
    try:
        if database.pool:
            for demo in (store.DEFAULT_DEMO_SITE,store.DEFAULT_VOICE_SOUL_SITE):
                existing = database.load_site(demo["id"])
                if not existing or (
                    demo["id"] == "voice-soul" and existing.get("is_public_demo")
                    and existing.get("owner_id") == "public"
                    and (existing.get("meta") or {}).get("version", 0) < demo["meta"]["version"]
                ):
                    store.save_site(demo)
        settings = semantic.config()
        if settings:
            worker = asyncio.create_task(semantic.worker(settings))
        yield
    finally:
        if worker:
            worker.cancel()
            await asyncio.gather(worker,return_exceptions=True)
        database.stop()
        await sarvam_client.close_http_clients()


app = FastAPI(title="Voice Soul API", version="0.3.0", lifespan=lifespan)

cors_origins, cors_credentials = security.parse_cors_origins(os.getenv("CORS_ORIGINS", "*"))
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=cors_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=6, max_length=256)
    name: str = Field("", max_length=120)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=1, max_length=256)


class CreateSiteRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    url: str = Field("", max_length=1000)
    description: str = Field("", max_length=1000)
    raw_text: str = Field("", max_length=50000)
    languages: List[str] = Field(default_factory=lambda: ["en-IN", "hi-IN", "ta-IN"], min_length=1, max_length=12)
    voice: str = Field("ishita_en_customer", max_length=80)
    greeting: str = Field("Namaste! Ask me anything about this website.", max_length=350)
    theme_color: str = Field("#FF8A2A", max_length=20)
    position: str = Field("bottom-right", pattern="^(bottom-right|bottom-left)$")


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip() or "unknown"
    return request.client.host if request.client else "unknown"


def _extract_bearer(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


def get_current_user(authorization: Optional[str] = Header(None)) -> Dict:
    token = _extract_bearer(authorization)
    user = auth.get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required. Please sign in.")
    return user


def _enforce_rate_limit(allowed: bool, retry_after: int, label: str) -> None:
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Too many {label} requests. Please try again in {retry_after}s.",
            headers={"Retry-After": str(max(1, retry_after))},
        )


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "sarvam_configured": sarvam_client.get_api_key() is not None,
        "storage": "postgres" if database.pool else "files",
        "embeddings_configured":bool(database.pool and semantic.config()),
    }


@app.get("/api/demo-site")
def demo_site():
    site = store.get_public_demo_site()
    return {
        "id": site["id"],
        "name": site["name"],
        "url": site["url"],
        "description": site["description"],
        "languages": site["languages"],
        "voice": site["voice"],
        "greeting": site["greeting"],
        "theme_color": site["theme_color"],
        "position": site["position"],
        "is_public_demo": True,
        "chunk_count": len(site.get("chunks", [])),
    }


# ---------- Auth ----------

@app.post("/api/auth/register")
def register(req: RegisterRequest, request: Request):
    allowed, retry = security.check_auth_ip(_client_ip(request))
    _enforce_rate_limit(allowed, retry, "authentication")
    try:
        user = auth.register_user(req.email, req.password, req.name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    token = auth.create_session(user["id"])
    return {"token": token, "user": auth.public_user(user)}


@app.post("/api/auth/login")
def login(req: LoginRequest, request: Request):
    allowed, retry = security.check_auth_ip(_client_ip(request))
    _enforce_rate_limit(allowed, retry, "authentication")
    user = auth.authenticate_user(req.email, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = auth.create_session(user["id"])
    return {"token": token, "user": auth.public_user(user)}


@app.post("/api/auth/logout")
def logout(authorization: Optional[str] = Header(None)):
    token = _extract_bearer(authorization)
    if token:
        auth.revoke_session(token)
    return {"status": "logged_out"}


@app.get("/api/auth/me")
def me(user: Dict = Depends(get_current_user)):
    return {"user": auth.public_user(user)}


# ---------- Private Owner-Scoped Sites ----------

def builder_text(site):
    if "raw_text" in site:
        return site["raw_text"]
    original = next((src for src in knowledge.sources(site) if src["kind"] == "import"), None)
    if original and (original.get("meta") or {}).get("fetcher") == "raw-text":
        return next((p.get("text", "") for p in original["pages"]
                     if not p.get("url", "").startswith("doc://")), "")
    return ""


@app.get("/api/sites")
def list_sites(user: Dict = Depends(get_current_user)):
    return {
        "sites": [dict(site, sources=studio.view(site)["sources"], raw_text=builder_text(site), recovered_text="raw_text" not in site)
                  for site in store.list_sites_for_owner(user["id"])],
        "custom_voices": {
            key: voice["name"]
            for key, voice in studio.cloning.catalog(user["id"]).items()
            if not voice["revoked"]
        },
    }


@app.get("/api/sites/{site_id}")
def get_site(site_id: str, user: Dict = Depends(get_current_user)):
    site = store.get_site(site_id)
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")
    if site.get("owner_id") != user["id"] and not site.get("is_public_demo"):
        raise HTTPException(status_code=403, detail="You do not have access to this widget.")
    return site


@app.post("/api/sites")
async def create_site(req: CreateSiteRequest, user: Dict = Depends(get_current_user)):
    custom = req.voice.startswith("custom-")
    if custom:
        studio.cloning.resolve(user["id"], req.voice)
    meter.begin(user["id"],"creates")
    meter.begin(user["id"],"indexes")
    slug = re.sub(r"[^a-z0-9]+", "-", req.name.lower()).strip("-") or "site"
    site_id = f"{slug}-{uuid.uuid4().hex[:6]}"
    site = await build_site(req, site_id, user)
    if custom:
        # Enrollment may have been revoked while the website was being indexed.
        with studio.lock:
            voice = studio.cloning.resolve(user["id"], req.voice)
            site["profile"] = studio.Profile(name=voice["name"], speaker=req.voice).model_dump()
            return store.save_site(site)
    return store.save_site(site)


async def build_site(req, site_id, user):
    target_url = req.url.strip() or f"https://example.com/{site_id}"
    raw_text = req.raw_text.strip()
    max_pages = min(50, max(1, int(os.getenv("MAX_CRAWL_PAGES", "25"))))

    if raw_text:
        extracted = extractor.extract_from_raw_text(raw_text, target_url, req.name.strip())
    elif req.url.strip():
        try:
            safe_url = security.validate_public_url(req.url.strip())
            extracted = await extractor.crawl_website(safe_url, max_pages=max_pages)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Crawling didn't return any content from that website ({exc}). Please paste your content in the \"Or paste content\" field instead.",
            )
        if not extracted.get("pages"):
            raise HTTPException(
                status_code=422,
                detail="Crawling didn't return any readable content from that website. Please paste your content in the \"Or paste content\" field instead.",
            )
    else:
        extracted = extractor.extract_from_raw_text(
            req.description or f"{req.name} website information.",
            target_url,
            req.name.strip(),
        )

    structured = await sarvam_client.structure_pages(
        site_name=req.name.strip(),
        url=target_url,
        raw_pages=extracted.get("pages", []),
        contact=extracted.get("contact"),
        description=req.description.strip() or extracted.get("description", ""),
    )

    return {
        "id": site_id,
        "owner_id": user["id"],
        "is_public_demo": False,
        "name": req.name.strip(),
        "url": req.url.strip(),
        "raw_text": req.raw_text,
        "description": req.description.strip() or structured.get("tagline", ""),
        "languages": req.languages,
        "voice": req.voice,
        "greeting": req.greeting,
        "theme_color": req.theme_color,
        "position": req.position,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "meta": {
            "tagline": structured.get("tagline", ""),
            "sitemap_found": extracted.get("sitemap_found", False),
            "pages_discovered": extracted.get("pages_discovered", 1),
            "pages_crawled": extracted.get("pages_crawled", 1),
            "page_urls": extracted.get("page_urls", []),
            "fetcher": extracted.get("fetcher", "scrapling"),
        },
        "keyterms": structured.get("keyterms", [req.name.strip()]),
        "contact": structured.get("contact", {"email": None, "socials": {}}),
        "pages": structured.get("pages", []),
        "faqs": structured.get("faqs", []),
    }


@app.put("/api/sites/{site_id}")
async def update_site(site_id: str, req: CreateSiteRequest, user: Dict = Depends(get_current_user)):
    old = studio.owned(site_id, user)
    if not req.name.strip() or set(req.languages) - multilingual.DEFAULT_SPEAKERS.keys():
        raise HTTPException(400, "Enter a site name and supported languages.")
    if req.voice.startswith("custom-"):
        studio.cloning.resolve(user["id"], req.voice)
    if old.get("agent") and len(req.name.strip()) > 80:
        raise HTTPException(400, "Studio agent names are limited to 80 characters.")
    content_changed = req.url.strip() != old.get("url", "") or req.raw_text != builder_text(old)
    if content_changed:
        if "sources" in old and not any(src["kind"] == "import" for src in old["sources"]):
            raise HTTPException(400, "Edit this assistant's sources in Studio.")
        meter.begin(user["id"], "indexes")
        try:
            fresh = await build_site(req, site_id, user)
        except HTTPException as exc:
            if exc.status_code == 422 and "Previous index preserved." not in str(exc.detail):
                raise HTTPException(422, f"{exc.detail} Previous index preserved.")
            raise
        if not fresh["pages"]:
            raise HTTPException(
                422,
                "Crawling didn't return any readable content from that website. Please paste your content in the \"Or paste content\" field or upload a document instead. Previous index preserved.",
            )

    with studio.lock:
        site = studio.owned(site_id, user)
        if site.get("revision") != old.get("revision"):
            raise HTTPException(409, "Assistant changed. Refresh and retry.")
        if content_changed:
            rows = knowledge.sources(site)
            original = next(src for src in rows if src["kind"] == "import")
            if "sources" in site or len(rows) > 1:
                site["sources"] = rows
                original.update(pages=fresh["pages"], faqs=fresh["faqs"], meta=fresh["meta"],
                                contact=fresh["contact"], indexed=studio.now())
                knowledge.rebuild(site)
            else:
                for field in ("pages", "faqs", "meta", "keyterms", "description", "contact"):
                    site[field] = fresh[field]
                site.pop("sections", None)
                site.pop("chunks", None)
            site.update(url=fresh["url"], raw_text=req.raw_text)

        if req.voice.startswith("custom-"):
            voice = studio.cloning.resolve(user["id"], req.voice)
            if site.get("voice") != req.voice or not site.get("profile"):
                site["profile"] = studio.Profile(name=voice["name"], speaker=req.voice).model_dump()
        elif site.get("profile") and site["voice"] != req.voice:
            site["profile"].update(speaker=req.voice, name=req.voice.split("_")[0].title())
        site.update(name=req.name.strip(), languages=req.languages, voice=req.voice,
                    greeting=req.greeting, theme_color=req.theme_color, position=req.position)
        if site.get("agent"):
            agent = site["agent"]
            agent.update(name=site["name"], languages=req.languages, welcome=req.greeting)
            for key in ("default", "greeting_language"):
                if agent.get(key) not in req.languages:
                    agent[key] = req.languages[0]
        if site.get("widget"):
            site["widget"].update(primary=req.theme_color, position=req.position)
        studio.commit(site, "Updated in Quick Builder")
        return dict(site, sources=studio.view(site)["sources"])


@app.post("/api/sites/{site_id}/documents")
async def upload_document(
    site_id: str,
    file: UploadFile = File(...),
    replace_id: Optional[str] = Form(None),
    user: Dict = Depends(get_current_user),
):
    """Index a PDF or image as a separate, removable document source."""
    site = store.get_site(site_id)
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")
    if site.get("owner_id") != user["id"]:
        raise HTTPException(status_code=403, detail="You do not have access to this widget.")

    old = studio.document_source(site, replace_id) if replace_id else None
    meter.begin(user["id"],"indexes")
    file_bytes = await file.read(15 * 1024 * 1024 + 1)
    try:
        security.validate_document_upload(
            filename=file.filename or "document.pdf",
            content_type=file.content_type or "",
            data=file_bytes,
            max_bytes=15 * 1024 * 1024,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    safe_name = security.sanitize_filename(file.filename or "document.pdf")
    try:
        doc_text = await sarvam_client.parse_document_ai(
            file_bytes=file_bytes,
            filename=safe_name,
            content_type=file.content_type or "application/pdf",
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Document processing failed")

    if not doc_text.strip():
        raise HTTPException(400, "Could not extract any readable text from the document.")
    if len(doc_text) > 120000:
        raise HTTPException(400, "Document exceeds 120,000 extracted characters. Split it into smaller files.")

    # Keep exact OCR text, including numbers and addresses a summary may omit.
    src = studio.entry("document", safe_name, doc_text, replace_id or None)
    if old:
        src["enabled"] = old["enabled"]
    src["pages"][0]["source_type"] = "document-ai"
    studio.index(site, src, user, replace=bool(old), counted=True)
    return store.get_site(site_id)


@app.delete("/api/sites/{site_id}")
def delete_site(site_id: str, user: Dict = Depends(get_current_user)):
    with studio.lock:
        result = store.delete_site_for_owner(site_id, user["id"])
    if result is None:
        raise HTTPException(status_code=404, detail="Site not found")
    if result == "forbidden":
        raise HTTPException(status_code=403, detail="You do not have permission to delete this widget.")
    return {"deleted": site_id}


# ---------- Public Runtime Voice Endpoint (for embedded widget.js) ----------

@app.post("/api/voice-ask")
async def voice_ask(
    request: Request,
    site_id: str = Form(...),
    language_code: str = Form("unknown"),
    text_query: Optional[str] = Form(None),
    conversation_history: Optional[str] = Form(None),
    audio: Optional[UploadFile] = File(None),
):
    ip = _client_ip(request)
    ip_ok, ip_retry = security.check_voice_ask_ip(ip)
    _enforce_rate_limit(ip_ok, ip_retry, "voice")

    site_ok, site_retry = security.check_voice_ask_site(site_id)
    _enforce_rate_limit(site_ok, site_retry, "site voice")

    site = store.get_site(site_id)
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")

    if site.get("id",site_id) != site_id:
        raise HTTPException(404,"Unknown assistant")
    meter.begin(site.get("owner_id"),"turns")
    agent = site.get("agent") or {}
    voice_args = {"pace":site["profile"]["pace"]} if site.get("profile") else {}
    async def synthesize(text, language_code, speaker, **options):
        if speaker.startswith("custom-"):
            try:
                audio = await studio.cloning.speak(site["owner_id"], speaker, text, language_code, options.get("pace", 1))
                return audio, None
            except HTTPException:
                return None, "Voice unavailable"
        return await sarvam_client.safe_text_to_speech(text=text, language_code=language_code, speaker=speaker, **options)

    if agent and language_code not in site["languages"]:
        language_code = agent["default"]
    t_start = time.perf_counter()
    stage_ms: Dict[str, int] = {}
    requested_lang = (language_code or "unknown").strip()[:16]
    history = multilingual.sanitize_conversation_history(conversation_history, max_turns=6)
    prev_lang = multilingual.last_language_from_history(history)
    contact = site.get("contact") or {}
    has_contact = bool(contact.get("email") or contact.get("socials"))

    # 1. Input acquisition (text or validated audio -> Saaras v4 STT)
    stt_lang = "unknown"
    if text_query is not None and text_query.strip():
        transcript = text_query.strip()[:1000]
        detected_lang, lang_source = multilingual.detect_script_language(
            transcript,
            requested_language=requested_lang,
            previous_language=prev_lang,
            supported_languages=site.get("languages"),
        )
        stage_ms["stt"] = 0
    elif audio is not None:
        audio_bytes = await audio.read(10 * 1024 * 1024 + 1)
        try:
            security.validate_audio_upload(
                filename=audio.filename or "audio.webm",
                content_type=audio.content_type or "",
                data=audio_bytes,
                max_bytes=10 * 1024 * 1024,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

        t_stt = time.perf_counter()
        try:
            transcript, stt_lang = await sarvam_client.speech_to_text(
                audio_bytes=audio_bytes,
                filename=security.sanitize_filename(audio.filename or "audio.webm"),
                content_type=audio.content_type or "audio/webm",
                language_code=requested_lang,
                keyterms=site.get("keyterms"),
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail="Speech recognition unavailable")
        stage_ms["stt"] = int((time.perf_counter() - t_stt) * 1000)

        if not transcript or not transcript.strip():
            fallback_lang, lang_source = multilingual.detect_script_language(
                "",
                requested_language=requested_lang,
                previous_language=prev_lang,
                supported_languages=site.get("languages"),
            )
            empty_msg = multilingual.localized_message("empty_audio", fallback_lang, site["name"])
            audio_b64, tts_err = await synthesize(
                text=empty_msg,
                language_code=fallback_lang,
                speaker=site.get("voice", "ishita_en_customer"), **voice_args,
            )
            return {
                "site_id": site_id,
                "transcript": "",
                "original_transcript": "",
                "translated_query": None,
                "requested_language": requested_lang,
                "language_code": fallback_lang,
                "detected_language": fallback_lang,
                "language_source": lang_source,
                "answer": empty_msg,
                "audio_base64": audio_b64,
                "tts_error": "Speech generation unavailable" if tts_err else None,
                "citations": [],
                "intent": "empty_audio",
                "needs_human": False,
                "contact": None,
                "abstained": True,
                "injection_blocked": False,
                "retrieval_score": 0.0,
                "evidence_count": 0,
                "prism": {"enabled": False, "in_scope": True, "intent": "empty_audio"},
                "stage_latency_ms": stage_ms,
                "latency_ms": int((time.perf_counter() - t_start) * 1000),
                "mode": "live" if sarvam_client.get_api_key() else "demo",
            }

        # Confirm script vs STT language cleanly without blindly assuming requested == detected
        detected_lang = stt_lang if stt_lang and stt_lang != "unknown" else requested_lang
        script_lang, script_src = multilingual.detect_script_language(
            transcript,
            requested_language=detected_lang,
            previous_language=prev_lang,
            supported_languages=site.get("languages"),
        )
        if script_src in ("script", "script+hint") and script_lang != "en-IN":
            detected_lang, lang_source = script_lang, f"stt+{script_src}"
        else:
            detected_lang, lang_source = (detected_lang if detected_lang != "unknown" else script_lang), "stt"
    else:
        raise HTTPException(status_code=400, detail="Provide either audio file or text_query")

    # The question can be in a different language from the selected reply.
    enabled = site.get("languages") or list(multilingual.DEFAULT_SPEAKERS)
    reply_lang = requested_lang if requested_lang in enabled else detected_lang
    if reply_lang not in enabled:
        reply_lang = agent.get("default") or enabled[0]
    if agent.get("unknown") == "Abstain":
        contact, has_contact = {}, False

    def _base_payload(
        *,
        answer: str,
        citations: List[Dict],
        intent: str,
        needs_human: bool,
        show_contact: bool,
        abstained: bool,
        injection_blocked: bool,
        retrieval_score: float,
        evidence_count: int,
        prism: Dict,
        translated_query: Optional[str],
        audio_b64: Optional[str],
        tts_err: Optional[str],
    ) -> Dict:
        return {
            "site_id": site_id,
            "transcript": transcript,
            "original_transcript": transcript,
            "translated_query": translated_query,
            "requested_language": requested_lang,
            "language_code": reply_lang,
            "detected_language": detected_lang,
            "language_source": lang_source,
            "answer": answer,
            "audio_base64": audio_b64,
            "tts_error": "Speech generation unavailable" if tts_err else None,
            "citations": citations,
            "intent": intent,
            "needs_human": needs_human,
            "contact": contact if show_contact else None,
            "abstained": abstained,
            "injection_blocked": injection_blocked,
            "retrieval_score": retrieval_score,
            "evidence_count": evidence_count,
            "prism": prism,
            "stage_latency_ms": stage_ms,
            "latency_ms": int((time.perf_counter() - t_start) * 1000),
            "mode": "live" if sarvam_client.get_api_key() else "demo",
        }

    # 2. Deterministic prompt-injection guard before touching Prism / LLM
    is_injected, _inj_reason = retrieval.detect_prompt_injection(transcript)
    if is_injected:
        answer = multilingual.localized_message("injection", reply_lang, site["name"])
        t_tts = time.perf_counter()
        audio_b64, tts_err = await synthesize(
            text=answer,
            language_code=reply_lang,
            speaker=site.get("voice", "ishita_en_customer"), **voice_args,
        )
        stage_ms["tts"] = int((time.perf_counter() - t_tts) * 1000)
        return _base_payload(
            answer=answer,
            citations=[],
            intent="off_topic",
            needs_human=False,
            show_contact=False,
            abstained=True,
            injection_blocked=True,
            retrieval_score=0.0,
            evidence_count=0,
            prism={"enabled": False, "in_scope": False, "intent": "off_topic"},
            translated_query=None,
            audio_b64=audio_b64,
            tts_err=tts_err,
        )

    # 3. Parallel Mayura cross-lingual translation + Sarvam Prism triage
    tagline = agent.get("description") or (site.get("meta") or {}).get("tagline") or site.get("description", "")
    needs_translate = bool(detected_lang and not detected_lang.startswith("en"))

    async def timed_translate() -> Optional[str]:
        if not needs_translate:
            stage_ms["translate"] = 0
            return None
        t0 = time.perf_counter()
        res = await sarvam_client.translate_text(
            transcript, target_language_code="en-IN", source_language_code="auto"
        )
        stage_ms["translate"] = int((time.perf_counter() - t0) * 1000)
        return res

    product_help = site_id == "voice-soul"

    async def timed_prism() -> Dict:
        t0 = time.perf_counter()
        question = transcript
        if product_help and history:
            question += " (previous turn: " + history[-1]["content"][:240] + ")"
        res = await sarvam_client.prism_analyze(site["name"], tagline, question)
        stage_ms["prism"] = int((time.perf_counter() - t0) * 1000)
        return res

    translated_query, prism = await asyncio.gather(timed_translate(), timed_prism())

    if not prism.get("in_scope", True):
        answer = multilingual.localized_message("no_evidence", reply_lang, site["name"])
        t_tts = time.perf_counter()
        audio_b64, tts_err = await synthesize(
            text=answer,
            language_code=reply_lang,
            speaker=site.get("voice", "ishita_en_customer"), **voice_args,
        )
        stage_ms["tts"] = int((time.perf_counter() - t_tts) * 1000)
        return _base_payload(
            answer=answer,
            citations=[],
            intent=prism.get("intent", "off_topic"),
            needs_human=False,
            show_contact=False,
            abstained=True,
            injection_blocked=False,
            retrieval_score=0.0,
            evidence_count=0,
            prism=prism,
            translated_query=translated_query,
            audio_b64=audio_b64,
            tts_err=tts_err,
        )

    # 4. BM25 retrieval using original + Mayura-translated English query
    t_ret = time.perf_counter()
    retrieval_query = f"{transcript} {translated_query}" if translated_query else transcript
    if product_help and history and re.search(
        r"\b(next|continue|that step|those steps|walk me through|guide me|what now|then what|repeat that)\b",
        translated_query or transcript, re.I,
    ):
        retrieval_query += " " + " ".join(turn["content"] for turn in history[-2:])
    ret = store.retrieve_with_scores(site, retrieval_query, top_k=4)
    await semantic.augment(site, transcript, ret)
    stage_ms["retrieval"] = int((time.perf_counter() - t_ret) * 1000)

    sections = ret["items"]
    faqs = ret["faqs"]
    top_score = ret["top_score"]
    wants_contact = bool(prism.get("needs_human") or prism.get("intent") == "contact")

    if not ret["has_sufficient_evidence"] and needs_translate and not (wants_contact and has_contact):
        t_match = time.perf_counter()
        sections, faqs = await sarvam_client.match_site_evidence(site, transcript, translated_query)
        stage_ms["semantic_match"] = int((time.perf_counter() - t_match) * 1000)

    if not sections and not faqs and not (wants_contact and has_contact):
        answer = agent.get("fallback") or multilingual.localized_message("no_evidence", reply_lang, site["name"], contact)
        t_tts = time.perf_counter()
        audio_b64, tts_err = await synthesize(
            text=answer,
            language_code=reply_lang,
            speaker=site.get("voice", "ishita_en_customer"), **voice_args,
        )
        stage_ms["tts"] = int((time.perf_counter() - t_tts) * 1000)
        return _base_payload(
            answer=answer,
            citations=[],
            intent=prism.get("intent", "info"),
            needs_human=has_contact,
            show_contact=has_contact,
            abstained=True,
            injection_blocked=False,
            retrieval_score=top_score,
            evidence_count=0,
            prism=prism,
            translated_query=translated_query,
            audio_b64=audio_b64,
            tts_err=tts_err,
        )

    # 5. Grounded answer generation with multi-turn history
    all_pages = site.get("pages") or site.get("sections") or []
    overview_lines = [
        f"- {p.get('title', 'Page')}: {p.get('summary', '')}"
        for p in all_pages[:12]
        if p.get("summary")
    ]
    full_site_summary = "\n".join(overview_lines if agent else [tagline, *overview_lines])

    t_llm = time.perf_counter()
    raw_answer = await sarvam_client.generate_answer(
        site_name=site["name"],
        query=transcript,
        language_code=reply_lang,
        chunks=[
            dict(item, text=retrieval.page_evidence(item, retrieval_query))
            if item.get("page_wise") else item for item in sections
        ],
        **({"product_help": True} if product_help else {}),
        faqs=faqs,
        contact=contact,
        full_site_summary=None if agent.get("grounding")=="Strict" else full_site_summary,
        **({"agent":agent} if agent else {}),
        conversation_history=history,
    )
    stage_ms["llm"] = int((time.perf_counter() - t_llm) * 1000)

    abstained = raw_answer.strip() == "[ABSTAIN]" or "[ABSTAIN]" in raw_answer
    if abstained:
        answer = agent.get("fallback") or multilingual.localized_message("no_evidence", reply_lang, site["name"], contact)
        citations: List[Dict] = []
    else:
        answer = raw_answer
        citations = retrieval.filter_used_citations(sections, answer, faqs=faqs, max_citations=3)

    # 6. Graceful TTS synthesis (never drops a successful text response!)
    t_tts = time.perf_counter()
    audio_b64, tts_err = await synthesize(
        text=answer,
        language_code=reply_lang,
        speaker=site.get("voice", "ishita_en_customer"), **voice_args,
    )
    stage_ms["tts"] = int((time.perf_counter() - t_tts) * 1000)

    show_contact = (wants_contact or abstained) and has_contact
    return _base_payload(
        answer=answer,
        citations=citations,
        intent=prism.get("intent", "info"),
        needs_human=bool(prism.get("needs_human") or (abstained and has_contact)),
        show_contact=show_contact,
        abstained=abstained,
        injection_blocked=False,
        retrieval_score=top_score,
        evidence_count=len(sections) + len(faqs),
        prism=prism,
        translated_query=translated_query,
        audio_b64=audio_b64,
        tts_err=tts_err,
    )

studio.install(app, get_current_user)
