import json
import re
from typing import Dict, List, Optional, Tuple

# Unicode script ranges for Indic language detection (used for typed text & STT sanity checks)
_SCRIPT_RANGES: Tuple[Tuple[str, re.Pattern], ...] = (
    ("od-IN", re.compile(r"[\u0B00-\u0B7F]")),  # Odia
    ("gu-IN", re.compile(r"[\u0A80-\u0AFF]")),  # Gujarati
    ("ta-IN", re.compile(r"[\u0B80-\u0BFF]")),  # Tamil
    ("te-IN", re.compile(r"[\u0C00-\u0C7F]")),  # Telugu
    ("kn-IN", re.compile(r"[\u0C80-\u0CFF]")),  # Kannada
    ("bn-IN", re.compile(r"[\u0980-\u09FF]")),  # Bengali
    ("ml-IN", re.compile(r"[\u0D00-\u0D7F]")),  # Malayalam
    ("pa-IN", re.compile(r"[\u0A00-\u0A7F]")),  # Gurmukhi / Punjabi
    ("hi-IN", re.compile(r"[\u0900-\u097F]")),  # Devanagari (Hindi / Marathi)
)

# Marathi-distinctive common words in Devanagari
_MARATHI_HINTS = ("आहे", "आहेत", "नाही", "काय", "कसे", "कसा", "मला", "तुम्ही", "बद्दल", "माहिती")

LANGUAGE_NAMES = {
    "en-IN": "English", "hi-IN": "Hindi", "mr-IN": "Marathi",
    "gu-IN": "Gujarati", "ta-IN": "Tamil", "te-IN": "Telugu",
    "kn-IN": "Kannada", "ml-IN": "Malayalam", "bn-IN": "Bengali",
    "pa-IN": "Punjabi", "od-IN": "Odia",
}


def wrong_reply_language(text: str, target: str) -> Optional[str]:
    """Flag clear mismatches, leaving ambiguous names and short facts alone."""
    prose = re.sub(r"https?://\S+|\S+@\S+", "", text)
    words = set(re.findall(r"[\u0900-\u0963]+", prose))
    if words and target in ("hi-IN", "mr-IN"):
        if target == "hi-IN" and words.intersection(_MARATHI_HINTS):
            return "mr-IN"
        if target == "mr-IN" and words.intersection({"है", "हैं", "नहीं", "आप", "करें", "सकते"}):
            return "hi-IN"
    script, source = detect_script_language(prose)
    if script == target or {script, target} == {"hi-IN", "mr-IN"}:
        return None
    if script == "en-IN" and len(re.findall(r"[A-Za-z]+", prose)) < 4:
        return None
    return script if source.startswith("script") else None

# Bulbul v4-flash default speakers per language
DEFAULT_SPEAKERS: Dict[str, str] = {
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
    "od-IN": "ipsita_or_customer",
}

# Polite localized abstention / guard messages for primary supported languages
_ABSTENTION_MESSAGES: Dict[str, Dict[str, str]] = {
    "od-IN": {
        "no_evidence": "{site}ର ୱେବସାଇଟ୍‌ରେ ଏ ବିଷୟରେ ଯଥେଷ୍ଟ ତଥ୍ୟ ମିଳିଲା ନାହିଁ।",
        "injection": "ମୁଁ କେବଳ {site}ର ପ୍ରକାଶିତ ତଥ୍ୟ ଆଧାରରେ ପ୍ରଶ୍ନର ଉତ୍ତର ଦେଇପାରିବି।",
        "empty_audio": "ଆପଣଙ୍କ କଥା ଶୁଣିପାରିଲି ନାହିଁ। ଦୟାକରି ମାଇକ୍ ପାଖରେ ପୁଣି କୁହନ୍ତୁ।",
        "contact_suffix": " ଅଧିକ ସହାୟତା ପାଇଁ {email}ରେ ଯୋଗାଯୋଗ କରନ୍ତୁ।",
        "contact_links_suffix": " ଯୋଗାଯୋଗ ପାଇଁ ତଳେ ଥିବା ଲିଙ୍କ୍ ବ୍ୟବହାର କରନ୍ତୁ।",
    },
    "en-IN": {
        "no_evidence": "I couldn't find enough information about that on {site}'s website.",
        "injection": "I can only answer questions about {site} using its published content.",
        "empty_audio": "I didn't catch any speech. Please try speaking a little closer to the mic.",
        "contact_suffix": " You can reach out at {email} for more help.",
        "contact_links_suffix": " Please use the contact links below to reach out directly.",
    },
    "hi-IN": {
        "no_evidence": "मुझे {site} की वेबसाइट पर इस बारे में पर्याप्त जानकारी नहीं मिली।",
        "injection": "मैं केवल {site} की प्रकाशित जानकारी से जुड़े सवालों के जवाब दे सकता हूँ।",
        "empty_audio": "आपकी आवाज़ सुनाई नहीं दी। कृपया थोड़ा साफ़ बोलकर फिर से कोशिश करें।",
        "contact_suffix": " अधिक जानकारी के लिए कृपया {email} पर संपर्क करें।",
        "contact_links_suffix": " कृपया सीधे संपर्क करने के लिए नीचे दिए गए लिंक देखें।",
    },
    "gu-IN": {
        "no_evidence": "મને {site} ની વેબસાઇટ પર આ વિશે પૂરતી માહિતી મળી નથી.",
        "injection": "હું માત્ર {site} ની પ્રકાશિત માહિતી આધારિત પ્રશ્નોના જ જવાબ આપી શકું છું.",
        "empty_audio": "તમારો અવાજ સંભળાયો નથી. કૃપા કરીને ફરીથી પ્રયત્ન કરો.",
        "contact_suffix": " વધુ માહિતી માટે કૃપા કરીને {email} પર સંપર્ક કરો.",
        "contact_links_suffix": " સીધા સંપર્ક માટે નીચેની લિંકનો ઉપયોગ કરો.",
    },
    "ta-IN": {
        "no_evidence": "{site} இணையதளத்தில் இதைப் பற்றிய போதுமான தகவல்கள் கிடைக்கவில்லை.",
        "injection": "{site} பற்றிய கேள்விகளுக்கு மட்டுமே என்னால் பதிலளிக்க முடியும்.",
        "empty_audio": "உங்கள் குரல் சரியாகக் கேட்கவில்லை. தயவுசெய்து மீண்டும் முயற்சிக்கவும்.",
        "contact_suffix": " மேலும் தகவலுக்கு {email} என்ற மின்னஞ்சலில் தொடர்பு கொள்ளவும்.",
        "contact_links_suffix": " நேரடியாகத் தொடர்பு கொள்ள கீழே உள்ள இணைப்புகளைப் பயன்படுத்தவும்.",
    },
}

_SPEAKER_LANG_TAGS = {
    "en": "en-IN",
    "hi": "hi-IN",
    "enhi": "hi-IN",
    "gu": "gu-IN",
    "ta": "ta-IN",
    "te": "te-IN",
    "kn": "kn-IN",
    "bn": "bn-IN",
    "mr": "mr-IN",
    "ml": "ml-IN",
    "pa": "pa-IN",
    "or": "od-IN",
}


def detect_script_language(
    text: str,
    requested_language: str = "unknown",
    previous_language: Optional[str] = None,
    supported_languages: Optional[List[str]] = None,
) -> Tuple[str, str]:
    """
    Detect language from Unicode script (with Marathi disambiguation), falling back
    cleanly to requested_language -> previous_language -> first supported -> en-IN.
    Returns (language_code, detection_source).
    """
    cleaned = (text or "").strip()
    if cleaned:
        counts: List[Tuple[int, str]] = []
        for lang, pat in _SCRIPT_RANGES:
            hits = len(pat.findall(cleaned))
            if hits > 0:
                counts.append((hits, lang))
        if counts:
            counts.sort(key=lambda pair: pair[0], reverse=True)
            best_lang = counts[0][1]
            if best_lang == "hi-IN":
                if requested_language == "mr-IN" or any(w in cleaned for w in _MARATHI_HINTS):
                    return "mr-IN", "script+hint"
            return best_lang, "script"

        # Romanised / Latin script text
        if re.search(r"[a-zA-Z]", cleaned):
            if requested_language and requested_language != "unknown":
                return requested_language, "requested"
            if previous_language and previous_language != "unknown":
                return previous_language, "continuity"
            return "en-IN", "script"

    if requested_language and requested_language != "unknown":
        return requested_language, "requested"
    if previous_language and previous_language != "unknown":
        return previous_language, "continuity"
    if supported_languages:
        return supported_languages[0], "site_default"
    return "en-IN", "default"


def _speaker_language(speaker_id: str) -> Optional[str]:
    """Extract language tag from Bulbul v4-flash speaker ID (e.g. `ishita_en_customer` -> `en-IN`)."""
    parts = (speaker_id or "").split("_")
    if len(parts) >= 2:
        return _SPEAKER_LANG_TAGS.get(parts[1].lower())
    return None


def resolve_speaker(detected_language: str, configured_speaker: Optional[str] = None) -> str:
    """
    Respect the visitor's detected language! Only reuse the site's configured speaker
    when its language tag actually matches the detected language (or is code-mix `enhi` for Hindi/English).
    """
    target_lang = detected_language if detected_language and detected_language != "unknown" else "en-IN"
    if configured_speaker and "_" in configured_speaker:
        sp_lang = _speaker_language(configured_speaker)
        if sp_lang == target_lang:
            return configured_speaker
        if "_enhi_" in configured_speaker and target_lang in ("en-IN", "hi-IN"):
            return configured_speaker
    return DEFAULT_SPEAKERS.get(target_lang, DEFAULT_SPEAKERS["en-IN"])


def sanitize_conversation_history(
    raw_history: Optional[str],
    max_turns: int = 6,
) -> List[Dict[str, str]]:
    """Parse and safely bound visitor conversation history passed as JSON string."""
    if not raw_history:
        return []
    try:
        parsed = json.loads(raw_history)
    except Exception:
        return []
    if not isinstance(parsed, list):
        return []
    cleaned: List[Dict[str, str]] = []
    for entry in parsed[-max_turns:]:
        if not isinstance(entry, dict):
            continue
        role = str(entry.get("role", "")).lower().strip()
        if role not in ("user", "assistant"):
            continue
        content = re.sub(r"\s+", " ", str(entry.get("content", "") or "")).strip()[:500]
        if not content:
            continue
        lang = str(entry.get("language_code", "") or "").strip()[:16]
        item = {"role": role, "content": content}
        if lang:
            item["language_code"] = lang
        cleaned.append(item)
    return cleaned


def last_language_from_history(history: List[Dict[str, str]]) -> Optional[str]:
    for entry in reversed(history):
        lang = entry.get("language_code")
        if lang and lang != "unknown":
            return lang
    return None


def localized_message(
    kind: str,
    language_code: str,
    site_name: str,
    contact: Optional[Dict] = None,
) -> str:
    """Return a polite localized abstention / guard / empty-audio reply."""
    pack = _ABSTENTION_MESSAGES.get(language_code) or _ABSTENTION_MESSAGES["en-IN"]
    msg = pack.get(kind, _ABSTENTION_MESSAGES["en-IN"]["no_evidence"]).format(site=site_name)
    if kind == "no_evidence" and contact:
        if contact.get("email"):
            msg += pack["contact_suffix"].format(email=contact["email"])
        elif contact.get("socials"):
            msg += pack["contact_links_suffix"]
    return msg
