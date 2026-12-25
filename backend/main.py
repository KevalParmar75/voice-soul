import asyncio
import os
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import auth
import extractor
import sarvam_client
import store

load_dotenv()

app = FastAPI(title="Sarvam Voice Widget API", version="0.2.0")

cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins if cors_origins else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class RegisterRequest(BaseModel):
    email: str
    password: str
    name: str = ""


class LoginRequest(BaseModel):
    email: str
    password: str


class CreateSiteRequest(BaseModel):
    name: str
    url: str = ""
    description: str = ""
    raw_text: str = ""
    languages: List[str] = ["en-IN", "hi-IN", "ta-IN"]
    voice: str = "ishita_en_customer"
    greeting: str = "Namaste! Ask me anything about this website."
    theme_color: str = "#ea580c"
    position: str = "bottom-right"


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


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "sarvam_configured": sarvam_client.get_api_key() is not None,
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
def register(req: RegisterRequest):
    try:
        user = auth.register_user(req.email, req.password, req.name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    token = auth.create_session(user["id"])
    return {"token": token, "user": auth.public_user(user)}


@app.post("/api/auth/login")
def login(req: LoginRequest):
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

@app.get("/api/sites")
def list_sites(user: Dict = Depends(get_current_user)):
    return {"sites": store.list_sites_for_owner(user["id"])}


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
    slug = re.sub(r"[^a-z0-9]+", "-", req.name.lower()).strip("-") or "site"
    site_id = f"{slug}-{uuid.uuid4().hex[:6]}"
    target_url = req.url.strip() or f"https://example.com/{site_id}"
    raw_text = req.raw_text.strip()
    max_pages = int(os.getenv("MAX_CRAWL_PAGES", "25"))

    if raw_text:
        extracted = extractor.extract_from_raw_text(raw_text, target_url, req.name.strip())
    elif req.url.strip():
        try:
            extracted = await extractor.crawl_website(req.url.strip(), max_pages=max_pages)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Failed to extract URL: {exc}")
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

    site = {
        "id": site_id,
        "owner_id": user["id"],
        "is_public_demo": False,
        "name": req.name.strip(),
        "url": req.url.strip(),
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
    return store.save_site(site)


@app.post("/api/sites/{site_id}/documents")
async def upload_document(
    site_id: str,
    file: UploadFile = File(...),
    user: Dict = Depends(get_current_user),
):
    """Parse a PDF/image/brochure via Sarvam Document AI and append it as a clean page in the site's JSON."""
    site = store.get_site(site_id)
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")
    if site.get("owner_id") != user["id"]:
        raise HTTPException(status_code=403, detail="You do not have access to this widget.")

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(file_bytes) > 15 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File must be under 15 MB.")

    try:
        doc_text = await sarvam_client.parse_document_ai(
            file_bytes=file_bytes,
            filename=file.filename or "document.pdf",
            content_type=file.content_type or "application/pdf",
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    if not doc_text:
        raise HTTPException(status_code=400, detail="Could not extract any readable text from the document.")

    doc_title = re.sub(r"\.[^.]+$", "", (file.filename or "Document")).replace("_", " ").replace("-", " ").strip()
    raw_doc_page = {
        "url": f"doc://{file.filename or 'document.pdf'}",
        "title": doc_title or "Uploaded Document",
        "content": doc_text[:6000],
        "source_type": "document-ai",
        "faq_candidates": [],
    }
    structured = await sarvam_client.structure_pages(
        site_name=site["name"],
        url=raw_doc_page["url"],
        raw_pages=[raw_doc_page],
        contact=site.get("contact"),
    )

    pages = list(site.get("pages") or [])
    new_page = structured["pages"][0]
    new_page["id"] = f"p{len(pages) + 1}"
    pages.append(new_page)
    site["pages"] = pages

    # Merge FAQs & keyterms cleanly
    merged_faqs = list(site.get("faqs") or []) + structured.get("faqs", [])
    site["faqs"] = sarvam_client._dedupe_faqs(merged_faqs)
    site["keyterms"] = list(dict.fromkeys(list(site.get("keyterms") or []) + [new_page["title"]]))[:40]

    # Clear cached derived arrays so store.py refreshes them
    site.pop("sections", None)
    site.pop("chunks", None)

    return store.save_site(site)


@app.delete("/api/sites/{site_id}")
def delete_site(site_id: str, user: Dict = Depends(get_current_user)):
    result = store.delete_site_for_owner(site_id, user["id"])
    if result is None:
        raise HTTPException(status_code=404, detail="Site not found")
    if result == "forbidden":
        raise HTTPException(status_code=403, detail="You do not have permission to delete this widget.")
    return {"deleted": site_id}


# ---------- Public Runtime Voice Endpoint (for embedded widget.js) ----------

@app.post("/api/voice-ask")
async def voice_ask(
    site_id: str = Form(...),
    language_code: str = Form("unknown"),
    text_query: Optional[str] = Form(None),
    audio: Optional[UploadFile] = File(None),
):
    site = store.get_site(site_id)
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")

    t_start = time.perf_counter()

    if text_query and text_query.strip():
        transcript = text_query.strip()
        detected_lang = language_code if language_code != "unknown" else (site.get("languages") or ["en-IN"])[0]
    elif audio is not None:
        audio_bytes = await audio.read()
        transcript, detected_lang = await sarvam_client.speech_to_text(
            audio_bytes=audio_bytes,
            filename=audio.filename or "audio.webm",
            content_type=audio.content_type or "audio/webm",
            language_code=language_code,
            keyterms=site.get("keyterms"),
        )
    else:
        raise HTTPException(status_code=400, detail="Provide either audio file or text_query")

    # Run Mayura cross-lingual translation + Sarvam Prism 44ms triage in parallel
    tagline = (site.get("meta") or {}).get("tagline") or site.get("description", "")
    needs_translate = bool(detected_lang and not detected_lang.startswith("en"))
    translate_task = (
        sarvam_client.translate_text(transcript, target_language_code="en-IN", source_language_code="auto")
        if needs_translate
        else asyncio.sleep(0, result=None)
    )
    prism_task = sarvam_client.prism_analyze(site["name"], tagline, transcript)
    translated_query, prism = await asyncio.gather(translate_task, prism_task)

    contact = site.get("contact") or {}
    if not prism.get("in_scope", True):
        answer = f"I can help with questions about {site['name']}. Ask me anything related to this website!"
        audio_b64 = await sarvam_client.text_to_speech(
            text=answer,
            language_code=detected_lang,
            speaker=site.get("voice", "ishita_en_customer"),
        )
        return {
            "site_id": site_id,
            "transcript": transcript,
            "translated_query": translated_query,
            "language_code": detected_lang,
            "answer": answer,
            "audio_base64": audio_b64,
            "citations": [],
            "intent": prism.get("intent", "off_topic"),
            "needs_human": False,
            "contact": None,
            "prism": prism,
            "latency_ms": int((time.perf_counter() - t_start) * 1000),
            "mode": "live" if sarvam_client.get_api_key() else "demo",
        }

    # Combine original + Mayura-translated English query for sharper retrieval against English sites
    retrieval_query = f"{transcript} {translated_query}" if translated_query else transcript
    sections, faqs = store.retrieve_knowledge(site, retrieval_query, top_k=4)

    # Compact stable overview prefix improves Token Factory prompt cache reuse
    all_pages = site.get("pages") or site.get("sections") or []
    overview_lines = [
        f"- {p.get('title', 'Page')}: {p.get('summary', '')}"
        for p in all_pages[:12]
        if p.get("summary")
    ]
    full_site_summary = "\n".join(overview_lines)

    answer = await sarvam_client.generate_answer(
        site_name=site["name"],
        query=transcript,
        language_code=detected_lang,
        chunks=sections,
        faqs=faqs,
        contact=contact,
        full_site_summary=full_site_summary,
    )
    audio_b64 = await sarvam_client.text_to_speech(
        text=answer,
        language_code=detected_lang,
        speaker=site.get("voice", "ishita_en_customer"),
    )

    show_contact = bool(prism.get("needs_human") or prism.get("intent") == "contact") and bool(
        contact.get("email") or contact.get("socials")
    )

    return {
        "site_id": site_id,
        "transcript": transcript,
        "translated_query": translated_query,
        "language_code": detected_lang,
        "answer": answer,
        "audio_base64": audio_b64,
        "citations": [{"title": c["title"], "url": c["url"]} for c in sections],
        "intent": prism.get("intent", "info"),
        "needs_human": bool(prism.get("needs_human")),
        "contact": contact if show_contact else None,
        "prism": prism,
        "latency_ms": int((time.perf_counter() - t_start) * 1000),
        "mode": "live" if sarvam_client.get_api_key() else "demo",
    }
