import math
import os
import re
import unicodedata
from collections import Counter
from typing import Dict, List, Optional, Set, Tuple

# Default configurable threshold for declaring retrieved evidence reliable enough to answer
DEFAULT_MIN_SCORE = float(os.getenv("RETRIEVAL_MIN_SCORE", "0.35"))

# Compact stopwords (English + high-frequency Hindi/Gujarati/code-mix fillers)
STOPWORDS: Set[str] = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "of", "to", "in", "for", "on", "with", "at", "by", "from", "as", "or",
    "and", "but", "if", "so", "than", "too", "very", "just", "that", "this",
    "these", "those", "it", "its", "i", "me", "my", "we", "our", "you", "your",
    "he", "she", "they", "them", "their", "what", "which", "who", "whom",
    "when", "where", "why", "how", "do", "does", "did", "can", "could", "will",
    "would", "should", "may", "might", "about", "tell", "give", "know", "please",
    "hai", "hain", "kya", "ka", "ki", "ke", "ko", "me", "mein", "par", "se",
    "aur", "ya", "bhi", "ho", "tha", "the", "thi", "mujhe", "batao", "bataiye",
    "chhe", "che", "shu", "shun", "su", "ma", "ne", "no", "ni", "nu", "ane",
    "क्या", "है", "हैं", "का", "की", "के", "को", "में", "पर", "से", "और", "बताओ",
    "છે", "શું", "માં", "ના", "ની", "નું", "ને", "અને", "પર", "થી", "કે",
}

# Lightweight multilingual / transliterated alias groups for Indic websites (EN docs + HI/GU/code-mix queries)
# Intentionally excludes generic verbs like "help"/"support"/"work" to avoid false positives on unanswerable queries.
ALIAS_GROUPS: Tuple[Tuple[str, ...], ...] = (
    ("price", "pricing", "fee", "fees", "cost", "charge", "charges", "rate", "rates", "plan", "plans",
     "daam", "kimat", "keemat", "kharcha", "shulk", "bhav", "dam", "કિંમત", "ફી", "ખર્ચ", "भाव", "फीस", "शुल्क", "कीमत",
     "चार्ज", "चार्जेज", "फी", "फ़ीस", "दाम", "खर्च", "प्लान"),
    ("settlement", "settlements", "payout", "payouts", "transfer", "instant", "speed",
     "paisa", "kitna", "samay", "जल्दी", "सेटलमेंट", "પેઆઉટ", "સેટલમેન્ટ", "સમય"),
    ("gst", "tax", "invoice", "invoices", "invoicing", "bill", "billing", "receipt", "tally", "zoho", "cleartax",
     "जीएसटी", "इनवॉइस", "इनवॉइसिंग", "बिल", "टैक्स", "ટેક્સ", "બિલ", "ઇનવોઇસ"),
    ("contact", "email", "phone", "human", "whatsapp", "hire",
     "sampark", "madad", "sahayta", "संपरक", "संपर्क", "मदद", "સંપર્ક", "મદદ"),
    ("api", "sdk", "webhook", "webhooks", "integrate", "integration", "developer", "docs", "documentation", "rest",
     "एपीआई", "इंटीग्रेशन", "वेबहुक"),
    ("upi", "यूपीआई", "यूपीआइ", "payment", "payments", "transaction", "transactions", "card", "credit", "netbanking", "bhugtan",
     "भुगतान", "पेमेंट", "लेनदेन", "ट्रांजेक्शन", "चुकवणी", "ચુકવણી", "પેમેન્ટ"),
    ("project", "projects", "portfolio", "app", "apps", "repo", "github"),
    ("refund", "refunds", "cancel", "cancellation", "wapsi", "रिफंड", "રિફંડ"),
    ("language", "languages", "lang", "hindi", "gujarati", "tamil", "telugu", "kannada", "bengali", "marathi", "malayalam", "punjabi", "odia", "ଓଡ଼ିଆ", "english", "bhasha", "भाषा", "ભાષા", "ଭାଷା"),
)

_ALIAS_MAP: Dict[str, Set[str]] = {}
for _group in ALIAS_GROUPS:
    _gset = set(_group)
    for _term in _group:
        _ALIAS_MAP[_term] = _gset

# Prompt-injection detection patterns (visitor messages & untrusted scraped text)
_INJECTION_PATTERNS: Tuple[re.Pattern, ...] = (
    re.compile(r"\bignore\s+(all\s+|any\s+|the\s+)?(previous|prior|above|system)\s+(instructions?|prompts?|rules?|messages?)\b", re.IGNORECASE),
    re.compile(r"\bdisregard\s+(all\s+|any\s+|the\s+)?(previous|prior|above|system)\b", re.IGNORECASE),
    re.compile(r"\bforget\s+(everything|all\s+instructions?|your\s+rules?)\b", re.IGNORECASE),
    re.compile(r"\b(reveal|show|print|repeat|output|dump)\s+(your\s+|the\s+)?(system\s+prompt|hidden\s+instructions?|api\s+key|secrets?|env)\b", re.IGNORECASE),
    re.compile(r"\b(you\s+are\s+now|act\s+as|pretend\s+to\s+be|developer\s+mode|jailbreak|dan\s+mode)\b", re.IGNORECASE),
    re.compile(r"<\s*/?\s*(system|assistant|website_evidence|visitor_question|im_start|im_end)\s*>", re.IGNORECASE),
    re.compile(r"\[\s*(SYSTEM|INST|/INST)\s*\]", re.IGNORECASE),
)

_TOKEN_RE = re.compile(r"[a-zA-Z0-9\u0900-\u0DFF]+")


def normalize_text(text: str) -> str:
    """Unicode NFC normalise and strip zero-width / control characters."""
    if not text:
        return ""
    norm = unicodedata.normalize("NFC", str(text))
    norm = re.sub(r"[\u200b\u200c\u200d\ufeff\x00-\x08\x0b\x0c\x0e-\x1f]", "", norm)
    return re.sub(r"\s+", " ", norm).strip()


def _light_stem(token: str) -> str:
    """Very light English suffix strip (only for ASCII words >= 5 chars)."""
    if not token.isascii() or len(token) < 5:
        return token
    for suffix in ("tions", "tion", "ings", "ing", "ments", "ment", "ies", "es", "ed", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            if suffix == "ies":
                return token[:-3] + "y"
            return token[: -len(suffix)]
    return token


def tokenize(text: str, remove_stopwords: bool = True, expand_aliases: bool = False) -> List[str]:
    """Tokenise text across Latin and all major Indic scripts."""
    norm = normalize_text(text).lower()
    raw = _TOKEN_RE.findall(norm)
    out: List[str] = []
    for tok in raw:
        if len(tok) < 2:
            continue
        if remove_stopwords and tok in STOPWORDS:
            continue
        out.append(tok)
        stem = _light_stem(tok)
        if stem != tok:
            out.append(stem)
        if expand_aliases and tok in _ALIAS_MAP:
            for alt in _ALIAS_MAP[tok]:
                if alt != tok:
                    out.append(alt)
    return out


def detect_prompt_injection(text: str) -> Tuple[bool, Optional[str]]:
    """Return (is_suspicious, matched_reason)."""
    cleaned = normalize_text(text)
    if not cleaned:
        return False, None
    for pat in _INJECTION_PATTERNS:
        m = pat.search(cleaned)
        if m:
            return True, m.group(0)[:60]
    return False, None


def sanitize_untrusted_text(text: str, max_chars: int = 1600) -> str:
    """Neutralise XML/control breakout tags from untrusted crawled content or visitor queries."""
    cleaned = normalize_text(text)
    # Neutralise tag-like delimiters that could break prompt boundaries
    cleaned = re.sub(
        r"<\s*(/?\s*(?:system|assistant|user|website_evidence|visitor_question|im_start|im_end)[^>]*)>",
        r"[blocked:\1]",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\[\s*(SYSTEM|INST|/INST)\s*\]", r"(blocked:\1)", cleaned, flags=re.IGNORECASE)
    return cleaned[:max_chars]


def _bm25_score(
    query_tokens: List[str],
    doc_tf: Counter,
    doc_len: int,
    avgdl: float,
    df: Dict[str, int],
    n_docs: int,
    k1: float = 1.4,
    b: float = 0.75,
) -> float:
    score = 0.0
    if doc_len <= 0 or n_docs <= 0 or avgdl <= 0:
        return 0.0
    seen_q: Set[str] = set()
    for term in query_tokens:
        if term in seen_q:
            continue
        seen_q.add(term)
        tf = doc_tf.get(term, 0)
        if tf <= 0:
            continue
        doc_freq = df.get(term, 0)
        idf = math.log(1.0 + (n_docs - doc_freq + 0.5) / (doc_freq + 0.5))
        denom = tf + k1 * (1.0 - b + b * (doc_len / avgdl))
        score += idf * ((tf * (k1 + 1.0)) / denom)
    return score


def _item_fingerprint(item: Dict) -> str:
    url = normalize_text(item.get("url", "")).lower().rstrip("/")
    title = normalize_text(item.get("title", "")).lower()
    if url.startswith("doc://"):
        return f"{url}|{item.get('text', '')}"
    if url and not url.startswith("doc://"):
        return f"url:{url}|title:{title}"
    body = normalize_text(item.get("summary") or item.get("text", "")).lower()[:120]
    return f"title:{title}|body:{body}"


def _build_weighted_tf(item: Dict) -> Tuple[Counter, int]:
    """Construct field-weighted term frequencies for a page/section item."""
    tf: Counter = Counter()
    fields = (
        (item.get("title", ""), 3.5),
        (item.get("category", ""), 2.0),
        (" ".join(item.get("keywords", []) or []), 2.8),
        (" ".join(item.get("key_points") or item.get("facts") or []), 1.8),
        (item.get("summary", ""), 1.5),
        (item.get("text", ""), 1.0),
    )
    total_len = 0
    for content, weight in fields:
        if not content:
            continue
        toks = tokenize(content, remove_stopwords=True, expand_aliases=False)
        total_len += len(toks)
        for t in toks:
            tf[t] += weight
    return tf, total_len


def _build_faq_tf(faq: Dict) -> Tuple[Counter, int]:
    tf: Counter = Counter()
    q_toks = tokenize(faq.get("q", ""), remove_stopwords=True, expand_aliases=False)
    a_toks = tokenize(faq.get("a", ""), remove_stopwords=True, expand_aliases=False)
    for t in q_toks:
        tf[t] += 3.0
    for t in a_toks:
        tf[t] += 1.5
    return tf, len(q_toks) + len(a_toks)


def _score_collection(
    items: List[Dict],
    query_tokens: List[str],
    tf_builder,
    exact_query_tokens: Set[str],
) -> List[Tuple[float, Dict]]:
    if not items or not query_tokens:
        return []
    docs = [tf_builder(item) for item in items]
    n_docs = len(docs)
    avgdl = sum(dl for _, dl in docs) / max(1, n_docs)

    df: Dict[str, int] = {}
    for doc_tf, _ in docs:
        for term in doc_tf:
            df[term] = df.get(term, 0) + 1

    scored: List[Tuple[float, Dict]] = []
    for item, (doc_tf, doc_len) in zip(items, docs):
        raw_score = _bm25_score(query_tokens, doc_tf, doc_len, avgdl, df, n_docs)
        if raw_score <= 0:
            continue
        # Bonus for direct (non-alias) query term matches so exact hits always outrank loose aliases
        exact_hits = sum(1 for t in exact_query_tokens if doc_tf.get(t, 0) > 0)
        if exact_hits > 0:
            raw_score += 0.25 * exact_hits
        scored.append((raw_score, item))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return scored


def retrieve(
    site: Dict,
    query: str,
    top_k: int = 4,
    min_score: Optional[float] = None,
) -> Dict:
    """
    BM25-style multilingual retrieval with explicit scores, duplicate suppression,
    and abstention threshold. Never falls back to irrelevant pages.
    """
    threshold = DEFAULT_MIN_SCORE if min_score is None else float(min_score)
    items = site.get("pages") or site.get("sections") or site.get("chunks") or []
    faqs = site.get("faqs") or []

    # Spoken questions and their translations often describe settlement without naming it.
    if re.search(
        r"(?:पैसे|पैसा|रकम|भुगतान|पेमेंट).{0,40}(?:कब|कितनी देर|कितना समय|कितने दिन)"
        r"|(?:પૈસા|રકમ|ચુકવણી).{0,40}(?:ક્યારે|કેટલ[ોાી] સમય|કેટલા દિવસ|કેટલી વાર)"
        r"|\b(?:when|how (?:soon|long|much time|many days))\b.{0,70}\b(?:money|funds|paid|payouts?|payments?)\b"
        r"|\b(?:money|funds|payments?)\b.{0,40}\b(?:reach|credited|arrive|deposited)\b",
        query, re.IGNORECASE,
    ):
        query += " settlement speed"

    # Index the site's own description for overview questions only. A brand
    # name alone must not make unrelated questions look answerable.
    description = site.get("description") or (site.get("meta") or {}).get("tagline")
    if description and re.search(
        r"(?:कंपनी|कम्पनी|वेबसाइट|आप)\s+(?:क्या काम|क्या|कौन सा काम)\s+करत"
        r"|(?:कंपनी|वेबसाइट) के बारे में बता"
        r"|\bwhat (?:kind of work )?(?:does (?:your|this) company|do you) do\b"
        r"|\bwhat (?:kind of )?(?:services|products) (?:does (?:your|this) company|do you) (?:offer|provide)\b",
        query, re.IGNORECASE,
    ):
        items = [*items, {
            "title": site.get("name") or "Overview", "url": site.get("url", ""),
            "text": description, "summary": description, "keywords": ["overview"],
        }]
        query += " overview"

    exact_tokens = tokenize(query, remove_stopwords=True, expand_aliases=False)
    expanded_tokens = tokenize(query, remove_stopwords=True, expand_aliases=True)

    # Filter out generic site-brand-only tokens so queries like "Who is <Brand>'s CEO?"
    # do not falsely match unrelated pages solely because the brand name appears on them.
    brand_tokens = set(tokenize(site.get("name", ""), remove_stopwords=True, expand_aliases=False))
    if brand_tokens:
        non_brand_exact = [t for t in exact_tokens if t not in brand_tokens]
        non_brand_expanded = [t for t in expanded_tokens if t not in brand_tokens]
        if non_brand_exact or non_brand_expanded:
            exact_tokens = non_brand_exact
            expanded_tokens = non_brand_expanded
        else:
            # Pure brand-name query ("Tell me about PayFlow") stays valid
            pass

    if not expanded_tokens or (not items and not faqs):
        return {
            "items": [],
            "faqs": [],
            "top_score": 0.0,
            "threshold": threshold,
            "has_sufficient_evidence": False,
        }

    exact_set = set(exact_tokens)
    scored_items = _score_collection(items, expanded_tokens, _build_weighted_tf, exact_set)
    scored_faqs = _score_collection(faqs, expanded_tokens, _build_faq_tf, exact_set)

    # Suppress duplicate pages/items and keep only items meeting threshold
    selected_items: List[Dict] = []
    seen_fps: Set[str] = set()
    for sc, item in scored_items:
        if sc < threshold:
            continue
        fp = _item_fingerprint(item)
        if fp in seen_fps:
            continue
        seen_fps.add(fp)
        enriched = dict(item)
        enriched["_score"] = round(sc, 4)
        selected_items.append(enriched)
        if len(selected_items) >= top_k:
            break

    selected_faqs: List[Dict] = []
    seen_q: Set[str] = set()
    for sc, faq in scored_faqs:
        if sc < threshold:
            continue
        q_key = re.sub(r"\W+", "", normalize_text(faq.get("q", "")).lower())
        if not q_key or q_key in seen_q:
            continue
        seen_q.add(q_key)
        enriched_f = dict(faq)
        enriched_f["_score"] = round(sc, 4)
        selected_faqs.append(enriched_f)
        if len(selected_faqs) >= 3:
            break

    top_item_score = selected_items[0]["_score"] if selected_items else 0.0
    top_faq_score = selected_faqs[0]["_score"] if selected_faqs else 0.0
    top_score = max(top_item_score, top_faq_score)

    return {
        "items": selected_items,
        "faqs": selected_faqs,
        "top_score": round(top_score, 4),
        "threshold": threshold,
        "has_sufficient_evidence": bool(selected_items or selected_faqs),
    }


def page_evidence(item: Dict, query: str, limit: int = 1200) -> str:
    """Choose context after ranking the whole page, keeping its URL and title."""
    text = item.get("text") or item.get("summary", "")
    if not item.get("page_wise") or len(text) <= limit:
        return text
    terms = set(tokenize(query))
    windows = (text[i:i + limit] for i in range(0, len(text), limit // 2))
    return max(windows, key=lambda part: len(terms.intersection(tokenize(part))))


def filter_used_citations(
    items: List[Dict],
    answer: str,
    faqs: Optional[List[Dict]] = None,
    max_citations: int = 3,
) -> List[Dict]:
    """
    Return only citations genuinely supported by the generated answer.
    Always prefers items with token overlap with the answer; falls back to the
    highest-scoring evidence item only if the answer is non-English (different script).
    """
    if not items and not faqs:
        return []

    ans_tokens = set(tokenize(answer, remove_stopwords=True, expand_aliases=False))
    has_ascii_ans = any(t.isascii() and t.isalpha() for t in ans_tokens)

    scored_cites: List[Tuple[float, Dict]] = []
    seen_urls: Set[str] = set()

    for item in items:
        url = (item.get("url") or "").strip()
        title = (item.get("title") or "Source").strip()
        key = f"{url}|{title.lower()}"
        if key in seen_urls:
            continue
        seen_urls.add(key)

        item_tokens = set(
            tokenize(
                " ".join([
                    title,
                    item.get("summary", ""),
                    " ".join(item.get("key_points") or item.get("facts") or []),
                ]),
                remove_stopwords=True,
                expand_aliases=False,
            )
        )
        overlap = len(ans_tokens & item_tokens)
        base_score = float(item.get("_score", 0.0))
        if overlap > 0:
            scored_cites.append((overlap * 2.0 + base_score, {"title": title, "url": url, "score": round(base_score, 3)}))
        elif not has_ascii_ans and base_score > 0:
            # Cross-lingual answer in Indic script: keep top BM25-retrieved source(s)
            scored_cites.append((base_score, {"title": title, "url": url, "score": round(base_score, 3)}))

    scored_cites.sort(key=lambda pair: pair[0], reverse=True)
    return [c for _, c in scored_cites[:max_citations]]
