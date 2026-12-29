"""Workspace voice registry. Never serialize provider identifiers to the browser."""

import io
import json
import re
import secrets
import time
import wave
from datetime import datetime, timezone
from threading import RLock
from uuid import uuid4

import httpx
from fastapi import Depends, Form, HTTPException, UploadFile

import meter
import database
import multilingual
import sarvam_client
import security
import store

lock = RLock()
challenges = {}
WORDS = "river paper lemon cloud ocean candle silver mountain window garden green yellow pencil apple orange blue tiger table purple summer winter sunset morning water forest flower moon happy star music coffee planet".split()
CONSENT = "I consent to clone my voice"


def path(uid):
    return store.DATA_DIR / "voices" / f"{uid}.json"


def save_registry(uid, rows):
    if database.pool:
        database.write("voices", uid, rows)
    else:
        security.atomic_write_json(path(uid), rows)


def registry(uid):
    if database.pool:
        return database.read("voices", uid) or {}
    file = path(uid)
    return json.loads(file.read_text(encoding="utf8")) if file.exists() else {}


def catalog(uid):
    return {
        key: {k: row[k] for k in ("name", "language", "revoked", "created")}
        for key, row in registry(uid).items()
    }


def resolve(uid, key):
    row = registry(uid).get(key)
    if not row or row["revoked"]:
        raise HTTPException(404, "Voice unavailable. Choose another voice.")
    return row


def validate_wav(raw):
    try:
        with wave.open(io.BytesIO(raw)) as clip:
            rate = clip.getframerate()
            n = clip.getnframes()
            if (
                clip.getnchannels() != 1
                or clip.getsampwidth() != 2
                or not 16000 <= rate <= 48000
                or not 10 * rate <= n <= 15 * rate
                or len(clip.readframes(n)) != 2 * n
            ):
                raise ValueError()
            # Strip metadata and any trailing bytes before sending.
            clip.rewind()
            out = io.BytesIO()
            with wave.open(out, "wb") as dest:
                dest.setparams(clip.getparams())
                dest.writeframes(clip.readframes(n))
            return out.getvalue()
    except (wave.Error, EOFError, ValueError, OverflowError):
        raise HTTPException(
            400, "Use a 10–15 second mono, 16-bit PCM WAV at 16–48 kHz."
        )


async def request(method, route, **kwargs):
    key = sarvam_client.get_api_key()
    if not key:
        raise HTTPException(503, "Sarvam is not configured.")
    try:
        response = await sarvam_client._get_http_client().request(
            method,
            sarvam_client.SARVAM_BASE_URL + "/voices/" + route,
            headers={"api-subscription-key": key},
            timeout=60,
            **kwargs,
        )
        if method == "DELETE" and response.status_code in (204, 404):
            return
        if response.status_code == 429:
            raise HTTPException(429, "Sarvam rate limit reached. Please retry later.")
        if response.status_code in (401, 402, 403):
            raise HTTPException(503, "Check Sarvam cloning access and account balance.")
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "Sarvam could not process this voice request.")


async def speak(uid, key, text, language, pace):
    row = resolve(uid, key)
    if language not in multilingual.DEFAULT_SPEAKERS:
        language = row["language"]
    fields = dict(
        voice_id=row["provider"],
        language_code=language,
        pace=str(pace),
        output_audio_codec="wav",
        enable_cached_responses="false",
    )
    clips = []
    for part in sarvam_client.speech_parts(text.strip(), 1000):
        meter.record(tts=1, tts_characters=len(part))
        fields["text"] = part
        result = await request(
            "POST", "clone", files={k: (None, v) for k, v in fields.items()}
        )
        resolve(uid, key)
        audio = result.get("audio_b64") or result.get("audio")
        if not audio:
            raise HTTPException(502, "No speech returned.")
        clips.append(audio)
    if not clips:
        raise HTTPException(502, "No speech returned.")
    try:
        return clips[0] if len(clips) == 1 else sarvam_client.join_speech(clips)
    except (ValueError, wave.Error, EOFError) as exc:
        raise HTTPException(502, "Invalid speech audio.") from exc


def install(router, current_user, site_lock, commit):
    @router.post("/voices/challenge")
    def challenge(user=Depends(current_user)):
        phrase = CONSENT + " " + " ".join(secrets.SystemRandom().sample(WORDS, 4))
        challenges[user["id"]] = (time.monotonic() + 600, phrase)
        return {"phrase": phrase}

    @router.post("/voices")
    async def enroll(
        file: UploadFile,
        name: str = Form(..., min_length=1, max_length=80),
        language: str = Form(...),
        consent: bool = Form(...),
        user=Depends(current_user),
    ):
        uid = user["id"]
        if (
            not consent
            or not name.strip()
            or language not in multilingual.DEFAULT_SPEAKERS
        ):
            raise HTTPException(
                400, "Confirm ownership, consent, name and recording language."
            )
        if not sarvam_client.get_api_key():
            raise HTTPException(503, "Sarvam is not configured.")
        if file.size is None or file.size > 1500000:
            raise HTTPException(400, "Recording exceeds 1.5 MB.")
        raw = validate_wav(await file.read(1500001))
        expires, phrase = challenges.pop(uid, (0, ""))
        if expires < time.monotonic():
            raise HTTPException(400, "Request a new recording phrase.")
        meter.begin(uid, "enrollments")
        try:
            transcript, _ = await sarvam_client.speech_to_text(
                raw, "consent.wav", "audio/wav", "en-IN"
            )
        except Exception:
            raise HTTPException(
                502, "Could not verify spoken consent. Request a fresh phrase."
            )
        words = " ".join(re.findall("[a-z]+", transcript.lower()))
        if not (words + " ").startswith(phrase.lower() + " "):
            raise HTTPException(
                400,
                "Consent phrase did not match. Request a new phrase and record again.",
            )
        local = "custom-" + uuid4().hex
        result = await request(
            "POST",
            "create",
            data={"name": local, "language": language},
            files={"file": ("voice.wav", raw, "audio/wav")},
        )
        provider = (result.get("data") or {}).get("voice_id", "")
        if not re.fullmatch(r"svc-[a-fA-F0-9-]{36}", provider):
            raise HTTPException(
                502, "Unexpected enrollment response. Check Sarvam before retrying."
            )
        try:
            with lock:
                rows = registry(uid)
                rows[local] = dict(
                    name=name.strip(),
                    language=language,
                    provider=provider,
                    revoked=False,
                    created=datetime.now(timezone.utc).isoformat(),
                    consent="spoken-v1",
                )
                save_registry(uid, rows)
        except Exception:
            await request("DELETE", "delete/" + provider)
            raise HTTPException(500, "Unable to save this voice.")
        return {"speaker": local}

    @router.delete("/voices/{key}")
    async def remove(key: str, user=Depends(current_user)):
        uid = user["id"]
        with site_lock, lock:
            rows = registry(uid)
            if key not in rows:
                raise HTTPException(404, "Voice not found.")
            row = rows[key]
            row["revoked"] = True
            save_registry(uid, rows)
            for site in store.list_sites_for_owner(uid):
                if site.get("voice") == key:
                    lang = (site.get("agent") or {}).get("default") or (
                        site.get("languages") or ["en-IN"]
                    )[0]
                    site["voice"] = multilingual.DEFAULT_SPEAKERS.get(
                        lang, multilingual.DEFAULT_SPEAKERS["en-IN"]
                    )
                    site.pop("profile", None)
                    commit(site, "Revoked custom voice")
        try:
            await request("DELETE", "delete/" + row["provider"])
        except HTTPException:
            raise HTTPException(
                502, "Voice disabled locally. Retry deletion to remove it from Sarvam."
            )
        with lock:
            rows = registry(uid)
            rows.pop(key, None)
            save_registry(uid, rows)
        return {"deleted": True}
