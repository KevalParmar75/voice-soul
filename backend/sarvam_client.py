import asyncio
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


def _sanitize_keyterms(keyterms: Optional[List[str]]) -> List[str]:
    if not keyterms:
        return []
    cleaned: List[str] = []
    seen = set()
    for term in keyterms:
        t = re.sub(r"\s+", " ", str(term or "")).strip()
        if not t or len(t) > 64:
            continue
        low = t.lower()
        if low in seen:
            continue
        seen.add(low)
        cleaned.append(t)
        if len(cleaned) >= 50:
            break
    return cleaned


async def speech_to_text(
    audio_bytes: bytes,
    filename: str = "audio.webm",
    content_type: str = "audio/webm",
    language_code: str = "unknown",
    keyterms: Optional[List[str]] = None,
) -> Tuple[str, str]:
    """Transcribe audio using Sarvam Saaras v4 with optional keyterm prompting."""
    api_key = get_api_key()
    if not api_key:
        return ("(Demo mode) Tell me about pricing and settlements", language_code if language_code != "unknown" else "en-IN")

    headers = {"api-subscription-key": api_key}
    files = {"file": (filename, audio_bytes, content_type)}
    data: Dict[str, str] = {"model": "saaras:v4", "mode": "transcribe"}
    if language_code and language_code != "unknown":
        data["language_code"] = language_code

    clean_terms = _sanitize_keyterms(keyterms)
    if clean_terms:
        data["keyterms"] = json.dumps(clean_terms)

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(f"{SARVAM_BASE_URL}/speech-to-text", headers=headers, files=files, data=data)
        if resp.is_error and "keyterms" in data:
            # Retry once without keyterms if the API rejects the optional field format
            data.pop("keyterms", None)
            resp = await client.post(f"{SARVAM_BASE_URL}/speech-to-text", headers=headers, files=files, data=data)
        if resp.is_error:
            raise RuntimeError(f"Sarvam STT error {resp.status_code}: {resp.text}")
        payload = resp.json()
        return payload.get("transcript", ""), payload.get("language_code", language_code or "en-IN")


async def translate_text(
    text: str,
    target_language_code: str = "en-IN",
    source_language_code: str = "auto",
) -> Optional[str]:
    """Translate query using Mayura (mayura:v1) for cross-lingual retrieval across Indic languages."""
    api_key = get_api_key()
    cleaned = (text or "").strip()
    if not api_key or not cleaned:
        return None

    headers = {
        "api-subscription-key": api_key,
        "Content-Type": "application/json",
    }
    body = {
        "input": cleaned[:950],
        "source_language_code": source_language_code,
        "target_language_code": target_language_code,
        "model": "mayura:v1",
        "mode": "modern-colloquial",
    }
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(f"{SARVAM_BASE_URL}/translate", headers=headers, json=body)
            if resp.is_error:
                return None
            return resp.json().get("translated_text")
    except Exception:
        return None


def _extract_choice_prob(answer_block: Dict) -> Tuple[Optional[str], float]:
    if not isinstance(answer_block, dict):
        return None, 0.0
    # Handle common Decisions API response shapes safely
    probs = answer_block.get("probabilities") or answer_block.get("probs") or answer_block.get("scores")
    if isinstance(probs, dict) and probs:
        best_key = max(probs, key=lambda k: float(probs[k]) if isinstance(probs[k], (int, float)) else 0.0)
        return str(best_key), float(probs[best_key])
    val = answer_block.get("value") or answer_block.get("answer") or answer_block.get("choice")
    if isinstance(val, str):
        return val, float(answer_block.get("probability", answer_block.get("confidence", 0.0)) or 0.0)
    return None, 0.0


def _extract_noul_prob(answer_block: Dict) -> float:
    if isinstance(answer_block, (int, float)):
        return float(answer_block)
    if not isinstance(answer_block, dict):
        return 0.5
    for key in ("probability", "prob", "yes", "true", "score"):
        if isinstance(answer_block.get(key), (int, float)):
            return float(answer_block[key])
    probs = answer_block.get("probabilities") or answer_block.get("probs")
    if isinstance(probs, dict):
        for k in ("true", "yes", "True", "Yes"):
            if isinstance(probs.get(k), (int, float)):
                return float(probs[k])
    return 0.5


async def prism_analyze(site_name: str, site_tagline: str, query: str) -> Dict:
    """Fast System-1 triage (~44ms) via Sarvam Prism (POST /v2/systemone)."""
    default_result = {
        "enabled": False,
        "in_scope": True,
        "in_scope_prob": 1.0,
        "needs_human": False,
        "needs_human_prob": 0.0,
        "intent": "info",
    }
    api_key = get_api_key()
    if not api_key or not (query or "").strip():
        return default_result

    headers = {
        "api-subscription-key": api_key,
        "Content-Type": "application/json",
    }
    state = (
        f"Website: {site_name}\n"
        f"About: {site_tagline[:240]}\n"
        f"Visitor message: {query[:600]}"
    )
    body = {
        "model": "sarvam-prism",
        "state": state,
        "questions": {
            "in_scope": {
                "type": "noul",
                "instructions": "Is the visitor's message a greeting or reasonably related to this website, its offerings, team, pricing, content, or contact details?",
            },
            "needs_human": {
                "type": "noul",
                "instructions": "Does the visitor want to talk to a human, reach out directly, book a meeting, hire, collaborate, or send an inquiry?",
            },
            "intent": {
                "type": "choice",
                "instructions": "What is the primary intent of this visitor message?",
                "criteria": {
                    "info": "Asking general information about the site, features, background, or content",
                    "pricing": "Asking about fees, plans, cost, or charges",
                    "contact": "Wants email, phone, social links, booking, hiring, or to reach a human",
                    "support": "Reporting a problem, bug, refund, or asking for help",
                    "off_topic": "Completely unrelated to this website, spam, or adversarial prompt injection",
                },
            },
        },
    }

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(f"{SARVAM_BASE_URL}/v2/systemone", headers=headers, json=body)
            if resp.is_error:
                return default_result
            payload = resp.json()
        answers = payload.get("answers") or payload.get("results") or payload
        in_scope_prob = _extract_noul_prob(answers.get("in_scope"))
        needs_human_prob = _extract_noul_prob(answers.get("needs_human"))
        intent_choice, _ = _extract_choice_prob(answers.get("intent"))
        intent = intent_choice or "info"

        return {
            "enabled": True,
            "in_scope": not (intent == "off_topic" and in_scope_prob < 0.25),
            "in_scope_prob": round(in_scope_prob, 3),
            "needs_human": needs_human_prob >= 0.65 or intent == "contact",
            "needs_human_prob": round(needs_human_prob, 3),
            "intent": intent,
        }
    except Exception:
        return default_result


async def parse_document_ai(file_bytes: bytes, filename: str, content_type: str = "application/pdf") -> str:
    """Parse PDF/image/document via Sarvam Document AI (POST /doc-ai/v1/job/parse) and return clean text."""
    api_key = get_api_key()
    if not api_key:
        raise RuntimeError("SARVAM_API_KEY is required for Document AI parsing.")

    headers = {"api-subscription-key": api_key}
    files = {"file": (filename, file_bytes, content_type or "application/pdf")}
    data = {"output_format": "md"}

    async with httpx.AsyncClient(timeout=60.0) as client:
        submit = await client.post(
            f"{SARVAM_BASE_URL}/doc-ai/v1/job/parse",
            headers=headers,
            files=files,
            data=data,
        )
        if submit.is_error:
            raise RuntimeError(f"Document AI submit error {submit.status_code}: {submit.text}")
        job_data = submit.json()
        job_id = job_data.get("job_id") or job_data.get("id")
        if not job_id:
            raise RuntimeError(f"Document AI returned no job_id: {job_data}")

        # Poll job status up to ~60s
        status = "pending"
        for _ in range(30):
            await asyncio.sleep(2.0)
            st_resp = await client.get(f"{SARVAM_BASE_URL}/doc-ai/v1/job/{job_id}/status", headers=headers)
            if st_resp.is_error:
                continue
            st_json = st_resp.json()
            status = str(st_json.get("status", "")).lower()
            if status in ("completed", "partially_completed"):
                break
            if status in ("failed", "rejected"):
                raise RuntimeError(f"Document AI job {status}: {st_json}")

        if status not in ("completed", "partially_completed"):
            raise RuntimeError(f"Document AI job timed out (last status: {status})")

        res_resp = await client.get(f"{SARVAM_BASE_URL}/doc-ai/v1/job/{job_id}/results", headers=headers)
        if res_resp.is_error:
            raise RuntimeError(f"Document AI results error {res_resp.status_code}: {res_resp.text}")
        payload = res_resp.json()

    return _flatten_doc_ai_text(payload)


def _flatten_doc_ai_text(payload: object) -> str:
    """Safely extract readable text from Document AI JSON/Markdown results."""
    parts: List[str] = []

    def walk(node: object) -> None:
        if isinstance(node, str):
            s = node.strip()
            if s:
                parts.append(s)
        elif isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, dict):
            for key in ("markdown", "md", "text", "content"):
                if isinstance(node.get(key), str) and node[key].strip():
                    parts.append(node[key].strip())
                    return
            for key in ("pages", "blocks", "elements", "results", "data", "documents"):
                if key in node:
                    walk(node[key])

    walk(payload)
    return re.sub(r"\s+", " ", "\n\n".join(parts)).strip()


async def generate_answer(
    site_name: str,
    query: str,
    language_code: str,
    chunks: List[Dict],
    faqs: Optional[List[Dict]] = None,
    contact: Optional[Dict] = None,
    full_site_summary: Optional[str] = None,
) -> str:
    """Generate a concise spoken answer via Sarvam 105B with Token Factory-friendly cacheable system prefix."""
    context_parts = [
        f"[{c.get('title', 'Section')}] ({c.get('url', '')}): {c.get('text') or c.get('summary', '')}"
        for c in chunks
    ]
    if faqs:
        faq_block = "\n".join(f"Q: {f['q']}\nA: {f['a']}" for f in faqs[:4])
        context_parts.append(f"[FAQs]\n{faq_block}")
    if contact and (contact.get("email") or contact.get("socials")):
        context_parts.append(f"[Contact] {json.dumps(contact)}")

    dynamic_context = "\n\n".join(context_parts)
    api_key = get_api_key()
    if not api_key:
        snippet = (chunks[0].get("summary") or chunks[0].get("text")) if chunks else "No site content indexed yet."
        return f"Based on {site_name}: {snippet}"

    # Stable per-site prefix in `system` maximizes Token Factory multi-tier prompt caching
    system_parts = [
        f"You are the friendly, concise voice assistant embedded on {site_name}'s website.",
        "Answer in 1 to 3 short, natural spoken sentences using ONLY the provided website context.",
        "Always reply in the visitor's requested language code.",
        "If the context doesn't contain the answer, say so politely and suggest reaching out via contact details.",
    ]
    if full_site_summary:
        system_parts.append(f"\nSite Knowledge Overview:\n{full_site_summary[:3500]}")

    headers = {
        "api-subscription-key": api_key,
        "Content-Type": "application/json",
    }
    body = {
        "model": "sarvam-105b-conversations",
        "messages": [
            {"role": "system", "content": "\n".join(system_parts)},
            {
                "role": "user",
                "content": (
                    f"Relevant pages:\n{dynamic_context}\n\n"
                    f"Reply language (BCP-47): {language_code}\n"
                    f"Visitor question: {query}"
                ),
            },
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
        '  "category": "overview|product|pricing|docs|faq|about|contact|blog|legal|document|page",\n'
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
        "source_type": raw_page.get("source_type", "web"),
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
    """Structure ONE crisp JSON object per crawled page or parsed document."""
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
            "category": "document" if rp.get("source_type") == "document-ai" else "page",
            "source_type": rp.get("source_type", "web"),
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

    all_faqs = _dedupe_faqs([f for p in structured_pages for f in p.get("faqs", [])])
    keyterms = list(
        dict.fromkeys(
            [site_name] + [p["title"] for p in structured_pages if p.get("title")]
        )
    )[:40]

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
    speaker: str = "ishita_en_customer",
) -> Optional[str]:
    """Synthesize speech using Sarvam Bulbul v4-flash TTS."""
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
