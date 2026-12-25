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


def _safe_summary(text: str, max_chars: int = 320) -> str:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    if len(cleaned) <= max_chars:
        return cleaned
    window = cleaned[:max_chars]
    sent_end = max(window.rfind(". "), window.rfind("! "), window.rfind("? "), window.rfind("। "))
    if sent_end >= max_chars * 0.5:
        return window[: sent_end + 1].strip()
    word_end = window.rfind(" ")
    return (window[:word_end].rstrip(" ,;:-") + "…") if word_end > 0 else window


async def _structure_single_page(
    api_key: str,
    site_name: str,
    raw_page: Dict,
) -> Optional[Dict]:
    """Use Sarvam 105B to produce ONE crisp, deduplicated JSON entry for ONE page."""
    url = raw_page.get("url", "")
    title = raw_page.get("title", "Page")
    content = raw_page.get("content", "")[:4000]
    faq_cands = raw_page.get("faq_candidates", [])

    faq_hint = ""
    if faq_cands:
        faq_hint = "\nDetected Q&A candidates (verify, clean, deduplicate):\n" + json.dumps(faq_cands[:10], ensure_ascii=False)

    prompt = (
        "Extract clean, concise structured JSON for this SINGLE webpage with this EXACT shape:\n"
        "{\n"
        '  "title": "short clear page title",\n'
        '  "category": "overview|product|pricing|docs|faq|about|contact|blog|legal|page",\n'
        '  "summary": "2-3 complete sentences summarizing this page without cutting words",\n'
        '  "key_points": ["up to 6 crisp, unique bullet facts present on this page"],\n'
        '  "keywords": ["6-10 lowercase search terms"],\n'
        '  "faqs": [{"q": "natural visitor question", "a": "short complete spoken-friendly answer"}]\n'
        "}\n"
        "IMPORTANT FAQ RULE: Sites rarely use the word 'FAQ'. Extract real Q&A pairs even if labeled "
        "'Common Questions', 'Got Questions', 'Good to Know', 'Help', 'How it works', 'Need to know', 'Before you start', "
        "or presented as unlabelled accordions/Q&A blocks. Return [] if the page genuinely has no Q&A content.\n"
        "Rules: Output ONLY valid JSON (no markdown fences). Zero hallucinations. Do NOT repeat the same fact across summary and key_points unnecessarily."
    )

    headers = {
        "api-subscription-key": api_key,
        "Content-Type": "application/json",
    }
    body = {
        "model": "sarvam-105b",
        "messages": [
            {"role": "system", "content": "You are a precise webpage extraction engine that returns strictly valid JSON."},
            {"role": "user", "content": f"Website: {site_name}\nPage URL: {url}\nPage Title: {title}\n\nContent:\n{content}{faq_hint}\n\n{prompt}"},
        ],
        "temperature": 0.1,
        "max_tokens": 1100,
    }

    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(f"{SARVAM_BASE_URL}/v2/chat/completions", headers=headers, json=body)
        if resp.is_error:
            return None
        raw = resp.json()["choices"][0]["message"]["content"].strip()
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE).strip()
        parsed = json.loads(raw)

    faqs = [
        {"q": str(f["q"]).strip(), "a": str(f["a"]).strip(), "url": url}
        for f in parsed.get("faqs", [])[:8]
        if isinstance(f, dict) and f.get("q") and f.get("a")
    ]
    key_points = [str(k).strip() for k in parsed.get("key_points", [])[:8] if k]
    summary = str(parsed.get("summary") or _safe_summary(content, 360)).strip()

    return {
        "url": url,
        "title": str(parsed.get("title") or title).strip(),
        "category": str(parsed.get("category") or "page").strip().lower(),
        "summary": summary,
        "key_points": key_points,
        "keywords": [str(k).lower().strip() for k in parsed.get("keywords", [])[:12] if k],
        "faqs": faqs,
        "text": " ".join([summary] + key_points).strip(),
    }


def _dedupe_faqs(faqs: List[Dict]) -> List[Dict]:
    seen = set()
    out: List[Dict] = []
    for f in faqs:
        q = str(f.get("q", "")).strip()
        a = str(f.get("a", "")).strip()
        if not q or not a:
            continue
        key = re.sub(r"\W+", "", q.lower())
        if key in seen:
            continue
        seen.add(key)
        out.append({"q": q, "a": a, "url": f.get("url", "")})
    return out


async def structure_pages(
    site_name: str,
    url: str,
    raw_pages: List[Dict],
    contact: Optional[Dict] = None,
    description: str = "",
) -> Dict:
    """Structure ONE crisp JSON object per crawled page — zero cross-page duplication, smart FAQ detection."""
    import asyncio

    def fallback_page(rp: Dict, idx: int) -> Dict:
        content = rp.get("content", "")
        summary = _safe_summary(content, 360)
        faqs = [
            {"q": f["q"], "a": f["a"], "url": rp.get("url", url)}
            for f in rp.get("faq_candidates", [])[:8]
            if f.get("q") and f.get("a")
        ]
        kws = list(
            dict.fromkeys(
                re.findall(r"[a-zA-Z0-9]{3,}", (rp.get("title", "") + " " + content[:600]).lower())
            )
        )[:10]
        return {
            "id": f"p{idx + 1}",
            "url": rp.get("url", url),
            "title": rp.get("title", f"Page {idx + 1}"),
            "category": "page",
            "summary": summary,
            "key_points": [],
            "keywords": kws,
            "faqs": faqs,
            "text": content,
        }

    api_key = get_api_key()
    structured_pages: List[Dict] = []

    if api_key and raw_pages:
        sem = asyncio.Semaphore(4)

        async def run_one(idx: int, rp: Dict) -> Dict:
            async with sem:
                try:
                    res = await _structure_single_page(api_key, site_name, rp)
                    if res:
                        res["id"] = f"p{idx + 1}"
                        return res
                except Exception:
                    pass
                return fallback_page(rp, idx)

        structured_pages = await asyncio.gather(*(run_one(i, rp) for i, rp in enumerate(raw_pages)))
    else:
        structured_pages = [fallback_page(rp, i) for i, rp in enumerate(raw_pages)]

    # Deduplicate FAQs globally across pages & collect keyterms from page titles/keywords
    all_faqs = _dedupe_faqs([f for p in structured_pages for f in p.get("faqs", [])])
    keyterms = list(
        dict.fromkeys(
            [site_name] + [p["title"] for p in structured_pages if p.get("title")]
        )
    )[:25]

    tagline = description.strip() or (structured_pages[0]["summary"] if structured_pages else "")

    return {
        "tagline": _safe_summary(tagline, 240),
        "keyterms": keyterms,
        "contact": contact or {"email": None, "socials": {}},
        "pages": structured_pages,
        "faqs": all_faqs,
    }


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
