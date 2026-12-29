"""Owner-scoped extensions to the existing site record. One API worker."""

from copy import deepcopy
from datetime import datetime, timezone
from threading import RLock
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict, Field

import cloning
import knowledge
import meter
import multilingual
import sarvam_client
import security
import store

voices = {speaker: lang for lang, speaker in multilingual.DEFAULT_SPEAKERS.items()}
voices.update(
    simran_en_customer="en-IN", ishita_hi_devotional="hi-IN", gokul_ta_narration="ta-IN"
)

progress = {}

lock = RLock()
router = APIRouter(prefix="/api/studio")
languages = multilingual.DEFAULT_SPEAKERS


def now():
    return datetime.now(timezone.utc).isoformat()


def owned(site_id, user):
    site = store.get_site(site_id)
    if (
        not site
        or site["id"] != site_id
        or site.get("owner_id") != user["id"]
        or site.get("is_public_demo")
    ):
        raise HTTPException(404, "Assistant not found")
    return deepcopy(site)


def commit(site, event):
    site["revision"] = site.get("revision", 0) + 1
    site["audit"] = (site.get("audit", []) + [{"at": now(), "action": event}])[-50:]
    store.save_site(site)
    return view(site)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Create(Input):
    name: str = Field(min_length=1, max_length=80)


def view(site):
    items = []
    for src in knowledge.sources(site):
        item = {k: v for k, v in src.items() if k not in ("pages", "faqs", "contact", "meta")}
        item["count"] = src.get("count", len(src["pages"]))
        if src["kind"] == "import":
            item.update(name=site["name"], url=site.get("url", ""))
        elif src["kind"] != "website" and src["pages"]:
            item["text"] = src["pages"][0]["text"]
        items.append(item)
    return {"sources": items, "progress": progress.get(site["id"])} | {
        key: site.get(key)
        for key in (
            "id",
            "name",
            "revision",
            "languages",
            "voice",
            "agent",
            "widget",
            "profile",
            "audit",
            "theme_color",
            "position",
            "greeting",
        )
    }


class Agent(Create):
    description: str = Field(default="", max_length=300)
    avatar: str = Field(default="", max_length=500, pattern=r"^(https://[^\s]+)?$")
    welcome: str = Field(default="", max_length=350)
    greeting_language: str
    personality: Literal[
        "Friendly", "Professional", "Conversational", "Formal", "Concise", "Custom"
    ]
    length: Literal["Brief", "Standard", "Detailed"]
    instructions: str = Field(default="", max_length=1000)
    boundaries: str = Field(default="", max_length=500)
    fallback: str = Field(default="", max_length=350)
    unknown: Literal["Contact", "Abstain"]
    grounding: Literal["Standard", "Strict"]
    languages: list[str] = Field(min_length=1, max_length=11)
    default: str


class Widget(Input):
    primary: str = Field(pattern="^#[0-9a-fA-F]{6}$")
    accent: str = Field(pattern="^#[0-9a-fA-F]{6}$")
    theme: Literal["light", "dark", "system"]
    position: Literal["bottom-left", "bottom-right"]
    launcher: Literal["Compact", "Label"]
    width: int = Field(ge=280, le=460)
    auto_open: bool
    greeting: bool
    microphone: bool
    autoplay: bool
    permission: str = Field(max_length=140)


def public_config(site):
    agent = site.get("agent") or {}
    langs = site.get("languages") or list(languages)
    return dict(
        site.get("widget") or {},
        name=site["name"],
        languages=langs,
        default=agent.get("default") or langs[0],
        avatar=agent.get("avatar", ""),
        greeting_language=agent.get("greeting_language", langs[0]),
        welcome=agent.get("welcome", site.get("greeting", "")),
    )


class Profile(Create):
    description: str = Field(default="", max_length=300)
    speaker: str
    pace: float = Field(default=1, ge=0.8, le=1.4)


class Preview(Profile):
    sample: str = Field(min_length=1, max_length=450)


class Source(Input):
    kind: Literal["website", "faq", "manual", "business", "product", "policy"]
    name: str = Field(min_length=1, max_length=180)
    text: str = Field(default="", max_length=12000)
    url: str = Field(default="", max_length=1500)
    depth: int = Field(default=1, ge=0, le=4)
    limit: int = Field(default=8, ge=1, le=25)


class DocumentEdit(Input):
    text: str = Field(min_length=1, max_length=120000)


def document_source(site, uid):
    src = next((s for s in knowledge.sources(site) if s["id"] == uid and s["kind"] == "document"), None)
    if not src:
        raise HTTPException(404, "Unknown document")
    return src


class Change(Input):
    action: Literal["toggle", "exclude", "delete", "reindex"]
    url: str = Field(default="", max_length=3000)


def index(site, src, user, replace=False, counted=False):
    if not counted:
        meter.begin(user["id"], "indexes")
    sid = site["id"]
    if src["kind"] == "website":
        with lock:
            if sid in progress:
                raise HTTPException(409, "Already crawling")
            progress[sid] = 0
        try:
            knowledge.crawl(src, lambda n: progress.update({sid: n}))
        except Exception:
            src.update(pages=[])
        finally:
            progress.pop(sid, None)
    src["error"] = (
        ""
        if src["pages"]
        else "Crawling didn't return any readable content. Check the URL, or add your content manually using Manual, FAQ, or Document."
    )
    if src["error"] and replace:
        raise HTTPException(422, src["error"] + " Previous index preserved.")
    src["indexed"] = now() if not src["error"] else None
    with lock:
        latest = owned(sid, user)
        if latest.get("revision") != site.get("revision"):
            raise HTTPException(409, "Assistant changed. Refresh and retry.")
        rows = knowledge.sources(latest)
        if replace:
            rows = [src if r["id"] == src["id"] else r for r in rows]
        else:
            if len(rows) >= 30:
                raise HTTPException(409, "Maximum 30 sources per assistant.")
            rows.append(src)
        latest["sources"] = rows
        knowledge.rebuild(latest)
        return commit(latest, "Indexed " + src["kind"])


def entry(kind, name, text, uid=None):
    uid = uid or uuid4().hex
    url = "doc://" + uid
    return dict(
        kind=kind,
        id=uid,
        name=name,
        enabled=True,
        excluded=[],
        pages=[dict(title=name, text=text, url=url)],
        faqs=[dict(q=name, a=text, url=url)] if kind == "faq" else [],
    )


def install(app, current_user):
    cloning.install(router, current_user, lock, commit)

    @router.get("")
    def dashboard(user=Depends(current_user)):
        return {
            "usage": meter.usage(user["id"]),
            "voices": voices,
            "custom": cloning.catalog(user["id"]),
            "available": bool(sarvam_client.get_api_key()),
            "assistants": [view(s) for s in store.list_sites_for_owner(user["id"])],
        }

    @router.post("")
    def create(data: Create, user=Depends(current_user)):
        with lock:
            meter.begin(user["id"], "creates")
            return commit(
                dict(
                    id=uuid4().hex,
                    owner_id=user["id"],
                    name=data.name,
                    url="",
                    created_at=now(),
                    languages=list(languages),
                    voice=languages["en-IN"],
                    greeting="How can I help?",
                    theme_color="#3835ce",
                    position="bottom-right",
                    pages=[],
                    faqs=[],
                    sources=[],
                ),
                "Created assistant",
            )

    def source_entry(data: Source, uid=None):
        if data.kind != "website" and not data.text:
            raise HTTPException(400, "Enter the source text.")
        src = entry(data.kind, data.name, data.text, uid)
        if data.kind == "website":
            src.update(url=data.url, depth=data.depth, limit=data.limit)
        return src

    @router.post("/{sid}/sources")
    def add(sid: str, data: Source, user=Depends(current_user)):
        return index(owned(sid, user), source_entry(data), user)

    @router.put("/{sid}/sources/{uid}")
    def update_source(sid: str, uid: str, data: Source, user=Depends(current_user)):
        site = owned(sid, user)
        old = next((s for s in knowledge.sources(site) if s["id"] == uid), None)
        if not old:
            raise HTTPException(404, "Unknown source")
        if old["kind"] != data.kind:
            raise HTTPException(400, "Add a new source to change the source type.")
        src = source_entry(data, uid)
        src.update(enabled=old["enabled"], excluded=old["excluded"])
        return index(site, src, user, replace=True)

    @router.put("/{sid}/documents/{uid}")
    def edit_document(sid: str, uid: str, data: DocumentEdit, user=Depends(current_user)):
        site = owned(sid, user)
        old = document_source(site, uid)
        src = entry("document", old["name"], data.text, uid)
        src["enabled"] = old["enabled"]
        return index(site, src, user, replace=True)

    @router.post("/{sid}/documents")
    def upload(sid: str, file: UploadFile, replace_id: str = Form(""), user=Depends(current_user)):
        site = owned(sid, user)
        name = security.sanitize_filename(file.filename or "")
        meter.begin(user["id"], "indexes")
        text = knowledge.document(name, file.file.read(5000001))
        src = entry("document", name, text, replace_id or None)
        if replace_id:
            src["enabled"] = document_source(site, replace_id)["enabled"]
        return index(site, src, user, replace=bool(replace_id), counted=True)

    @router.post("/{sid}/sources/{uid}")
    def change(sid: str, uid: str, data: Change, user=Depends(current_user)):
        site = owned(sid, user)
        rows = knowledge.sources(site)
        src = next((r for r in rows if r["id"] == uid), None)
        if not src:
            raise HTTPException(404, "Unknown source")
        if data.action == "reindex":
            return index(site, src, user, True)
        with lock:
            if owned(sid, user).get("revision") != site.get("revision"):
                raise HTTPException(409, "Refresh and retry")
            if data.action == "delete":
                rows.remove(src)
                if src["kind"] == "import":
                    site.pop("raw_text", None)
                    site["url"] = ""
            elif data.action == "toggle":
                src["enabled"] = not src["enabled"]
            elif data.url and data.url in [p["url"] for p in src.get("report", [])]:
                excluded = set(src["excluded"])
                src["excluded"] = list(excluded ^ {data.url})
            else:
                raise HTTPException(400, "Unknown page")
            site["sources"] = rows
            knowledge.rebuild(site)
            return commit(site, data.action + " source")

    @router.put("/{sid}/profile")
    def profile(sid: str, data: Profile, user=Depends(current_user)):
        with lock:
            site = owned(sid, user)
            if data.speaker.startswith("custom-"):
                cloning.resolve(user["id"], data.speaker)
            elif (
                data.speaker not in voices
                or voices[data.speaker] not in site["languages"]
            ):
                raise HTTPException(
                    400, "Enable the voice language in Agent Studio first."
                )
            site.update(profile=data.model_dump(), voice=data.speaker)
            return commit(site, "Saved voice")

    @router.post("/{sid}/preview")
    async def preview(sid: str, data: Preview, user=Depends(current_user)):
        site = owned(sid, user)
        if data.speaker.startswith("custom-"):
            cloning.resolve(user["id"], data.speaker)
            meter.begin(user["id"], "previews")
            lang = (site.get("agent") or {}).get("default") or site["languages"][0]
            return {
                "audio_base64": await cloning.speak(
                    user["id"], data.speaker, data.sample, lang, data.pace
                )
            }
        if data.speaker not in voices:
            raise HTTPException(400, "Unavailable speaker")
        if not sarvam_client.get_api_key():
            raise HTTPException(503, "Sarvam is not configured.")
        meter.begin(user["id"], "previews")
        audio, _ = await sarvam_client.safe_text_to_speech(
            data.sample, voices[data.speaker], data.speaker, data.pace
        )
        if not audio:
            raise HTTPException(
                502, "Voice preview unavailable. Try another voice or retry later."
            )
        return {"audio_base64": audio}

    @router.put("/{sid}/agent")
    def agent(sid: str, data: Agent, user=Depends(current_user)):
        with lock:
            site = owned(sid, user)
            if (
                set(data.languages) - languages.keys()
                or data.default not in data.languages
                or data.greeting_language not in data.languages
            ):
                raise HTTPException(400, "Enable the default and greeting languages.")
            site.update(
                name=data.name,
                languages=data.languages,
                agent=data.model_dump(),
                greeting=data.welcome,
            )
            return commit(site, "Saved agent")

    @router.put("/{sid}/widget")
    def widget(sid: str, data: Widget, user=Depends(current_user)):
        with lock:
            site = owned(sid, user)
            site.update(
                widget=data.model_dump(),
                theme_color=data.primary,
                position=data.position,
            )
            return commit(site, "Saved widget")

    @app.get("/api/widget/{sid}")
    def public(sid: str):
        site = store.get_site(sid)
        if not site or site["id"] != sid:
            raise HTTPException(404, "Unknown assistant")
        return public_config(site)

    app.include_router(router)
