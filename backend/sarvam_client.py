import json
import os
import re
from typing import Dict, List, Optional, Tuple
import httpx

SARVAM_BASE_URL = "https://api.sarvam.ai"


def get_api_key() -> Optional[str]:
    key = os.getenv("SARVAM_API_KEY", "").strip()
    if not key or key == "your_sarvam_api_key_here":
        return None
    return key


async def speech_to_text(
    audio_bytes: bytes,
    filename: str = "audio.webm",
    content_type: str = "audio/webm",
    language_code: str = "unknown",
) -> Tuple[str, str]:
    """Transcribe audio using Sarvam Saaras STT. Returns (transcript, detected_language_code)."""
    api_key = get_api_key()
    if not api_key:
        return ("(Demo mode) Tell me about pricing and UPI settlements", language_code if language_code != "unknown" else "en-IN")

    headers = {"api-subscription-key": api_key}
    files = {"file": (filename, audio_bytes, content_type)}
    data = {"model": "saaras:v4", "mode": "transcribe"}
    if language_code and language_code != "unknown":
        data["language_code"] = language_code

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(f"{SARVAM_BASE_URL}/speech-to-text", headers=headers, files=files, data=data)
        if resp.is_error:
            raise RuntimeError(f"Sarvam STT error {resp.status_code}: {resp.text}")
        payload = resp.json()
        return payload.get("transcript", ""), payload.get("language_code", language_code or "en-IN")


async def generate_answer(
    site_name: str,
    query: str,
    language_code: str,
    chunks: List[Dict],
    faqs: Optional[List[Dict]] = None,
    contact: Optional[Dict] = None,
) -> str:
    """Generate a concise, grounded spoken-friendly answer using Sarvam 105B Conversations."""
    context_parts = [
        f"[{c.get('title', 'Section')}] ({c.get('url', '')}): {c.get('text') or c.get('summary', '')}"
        for c in chunks
    ]
    if faqs:
        faq_block = "\n".join(f"Q: {f['q']}\nA: {f['a']}" for f in faqs[:4])
        context_parts.append(f"[FAQs]\n{faq_block}")
    if contact and (contact.get("email") or contact.get("socials")):
        context_parts.append(f"[Contact] {json.dumps(contact)}")

    context = "\n\n".join(context_parts)
    api_key = get_api_key()
    if not api_key:
        snippet = (chunks[0].get("summary") or chunks[0].get("text")) if chunks else "No site content indexed yet."
        return f"Based on {site_name}: {snippet}"

    system_prompt = (
        f"You are the friendly voice assistant embedded on {site_name}'s website. "
        f"Answer in 1 to 3 short, natural spoken sentences using ONLY the provided context. "
        f"Reply in the user's language (BCP-47 code: {language_code}). "
        f"If the context doesn't contain the answer, say so politely and suggest contacting support."
    )
    headers = {
        "api-subscription-key": api_key,
        "Content-Type": "application/json",
    }
    body = {
        "model": "sarvam-105b-conversations",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Context:\n{context}\n\nUser question: {query}"},
        ],
        "temperature": 0.3,
        "max_tokens": 220,
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(f"{SARVAM_BASE_URL}/v2/chat/completions", headers=headers, json=body)
        if resp.is_error:
            raise RuntimeError(f"Sarvam Chat error {resp.status_code}: {resp.text}")
        data = resp.json()
        return data["choices"][0]["message"]["content"].strip()


async def structure_site_knowledge(
    site_name: str,
    url: str,
    raw_sections: List[Dict],
    contact: Optional[Dict] = None,
    description: str = "",
) -> Dict:
    """Use Sarvam 105B once during ingestion to turn raw scraped sections into crisp structured JSON."""
    fallback_sections = [
        {
            "id": f"s{i + 1}",
            "category": "general",
            "title": s.get("title", f"Section {i + 1}"),
            "url": s.get("url", url),
            "summary": s.get("text", "")[:260],
            "facts": [],
            "keywords": list(set(re.findall(r"[a-zA-Z0-9]{3,}", (s.get("title", "") + " " + s.get("text", "")).lower())))[:10],
            "text": s.get("text", ""),
        }
        for i, s in enumerate(raw_sections[:16])
    ]
    fallback = {
        "tagline": description,
        "keyterms": [site_name],
        "contact": contact or {"email": None, "socials": {}},
        "sections": fallback_sections,
        "faqs": [],
    }

    api_key = get_api_key()
    if not api_key or not raw_sections:
        return fallback

    raw_blob = "\n\n".join(
        f"## {s.get('title', 'Section')} ({s.get('url', url)})\n{s.get('text', '')[:900]}"
        for s in raw_sections[:14]
    )[:10000]

    prompt = (
        "Convert the following extracted website content into a clean JSON object with this EXACT shape:\n"
        "{\n"
        '  "tagline": "1 crisp sentence describing what the site/person/company is",\n'
        '  "keyterms": ["up to 15 important brand, product, project, or proper names"],\n'
        '  "sections": [\n'
        "    {\n"
        '      "id": "s1",\n'
        '      "category": "about|pricing|projects|features|docs|experience|services|contact|general",\n'
        '      "title": "short clear heading",\n'
        '      "url": "source url",\n'
        '      "summary": "1-2 clean sentences summarizing this section",\n'
        '      "facts": ["up to 4 crisp bullet facts"],\n'
        '      "keywords": ["5-8 lowercase search keywords"]\n'
        "    }\n"
        "  ],\n"
        '  "faqs": [{"q": "natural visitor question", "a": "short spoken-friendly answer"}]\n'
        "}\n"
        "Rules: Output ONLY valid JSON (no markdown fences). Keep up to 12 sections and up to 6 FAQs. Use only facts present in the text."
    )

    headers = {
        "api-subscription-key": api_key,
        "Content-Type": "application/json",
    }
    body = {
        "model": "sarvam-105b",
        "messages": [
            {"role": "system", "content": "You are a precise data extraction engine that returns strictly valid JSON."},
            {"role": "user", "content": f"Site: {site_name} ({url})\n\nContent:\n{raw_blob}\n\n{prompt}"},
        ],
        "temperature": 0.1,
        "max_tokens": 1800,
    }

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(f"{SARVAM_BASE_URL}/v2/chat/completions", headers=headers, json=body)
            if resp.is_error:
                return fallback
            content = resp.json()["choices"][0]["message"]["content"].strip()
            # Strip optional ```json fences if model adds them
            content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.IGNORECASE).strip()
            parsed = json.loads(content)

        sections = []
        for i, sec in enumerate(parsed.get("sections", [])[:16]):
            facts = [str(f) for f in sec.get("facts", []) if f]
            summary = str(sec.get("summary", "")).strip()
            combined_text = " ".join([summary] + facts).strip()
            sections.append({
                "id": sec.get("id") or f"s{i + 1}",
                "category": sec.get("category", "general"),
                "title": sec.get("title", f"Section {i + 1}"),
                "url": sec.get("url") or url,
                "summary": summary,
                "facts": facts,
                "keywords": [str(k).lower() for k in sec.get("keywords", []) if k],
                "text": combined_text,
            })

        faqs = [
            {"q": str(f["q"]).strip(), "a": str(f["a"]).strip()}
            for f in parsed.get("faqs", [])[:8]
            if isinstance(f, dict) and f.get("q") and f.get("a")
        ]

        return {
            "tagline": str(parsed.get("tagline") or description).strip(),
            "keyterms": [str(k).strip() for k in parsed.get("keyterms", [])[:20] if k],
            "contact": contact or {"email": None, "socials": {}},
            "sections": sections if sections else fallback_sections,
            "faqs": faqs,
        }
    except Exception:
        return fallback


async def text_to_speech(
    text: str,
    language_code: str = "en-IN",
    speaker: str = "anushka",
) -> Optional[str]:
    """Synthesize speech using Sarvam Bulbul TTS. Returns base64 WAV string or None in demo mode."""
    api_key = get_api_key()
    if not api_key:
        return None

    headers = {
        "api-subscription-key": api_key,
        "Content-Type": "application/json",
    }
    default_speakers = {
        "en-IN": "ishita_en_customer",
        "hi-IN": "roopa_hi_conversational",
        "ta-IN": "nila_ta_customer",
        "te-IN": "sravani_te_companion",
        "kn-IN": "sahana_kn_customer",
        "bn-IN": "arnab_bn_conversation",
        "mr-IN": "ishita_mr_conversational",
        "gu-IN": "pooja_gu_customer",
        "ml-IN": "anagha_ml_companion",
        "pa-IN": "anand_pa_conversation",
    }
    target_lang = language_code if language_code != "unknown" else "en-IN"
    resolved_speaker = speaker if speaker and "_" in speaker else default_speakers.get(target_lang, "ishita_en_customer")

    body = {
        "inputs": [text[:450]],
        "target_language_code": target_lang,
        "speaker": resolved_speaker,
        "model": "bulbul:v4-flash",
        "enable_preprocessing": True,
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(f"{SARVAM_BASE_URL}/text-to-speech", headers=headers, json=body)
        if resp.is_error:
            raise RuntimeError(f"Sarvam TTS error {resp.status_code}: {resp.text}")
        data = resp.json()
        audios = data.get("audios", [])
        return audios[0] if audios else None
