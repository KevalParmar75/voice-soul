import os
import re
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
        )
    else:
        raise HTTPException(status_code=400, detail="Provide either audio file or text_query")

    sections, faqs = store.retrieve_knowledge(site, transcript, top_k=4)
    answer = await sarvam_client.generate_answer(
        site_name=site["name"],
        query=transcript,
        language_code=detected_lang,
        chunks=sections,
        faqs=faqs,
        contact=site.get("contact"),
    )
    audio_b64 = await sarvam_client.text_to_speech(
        text=answer,
        language_code=detected_lang,
        speaker=site.get("voice", "ishita_en_customer"),
    )

    return {
        "site_id": site_id,
        "transcript": transcript,
        "language_code": detected_lang,
        "answer": answer,
        "audio_base64": audio_b64,
        "citations": [{"title": c["title"], "url": c["url"]} for c in sections],
        "mode": "live" if sarvam_client.get_api_key() else "demo",
    }
