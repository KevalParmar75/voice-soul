import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import retrieval

DATA_DIR = Path(__file__).parent / "data"
SITES_DIR = DATA_DIR / "sites"
LEGACY_SITES_FILE = DATA_DIR / "sites.json"

# Mtime-aware in-memory cache to eliminate redundant disk reads on every voice request
_site_cache: Dict[str, Tuple[float, Dict]] = {}


def _atomic_write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.stem}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise

DEFAULT_DEMO_SITE = {
    "id": "demo-payflow",
    "owner_id": "public",
    "is_public_demo": True,
    "name": "PayFlow India",
    "url": "https://payflow.example.in",
    "description": "Instant UPI, payout automation, and GST-ready invoicing for Indian SMEs.",
    "languages": ["en-IN", "hi-IN", "ta-IN", "te-IN", "kn-IN", "bn-IN", "od-IN"],
    "voice": "ishita_en_customer",
    "greeting": "Namaste! Ask me anything about PayFlow pricing, UPI settlements, or API integration.",
    "theme_color": "#ea580c",
    "position": "bottom-right",
    "created_at": datetime.now(timezone.utc).isoformat(),
    "meta": {
        "tagline": "Instant UPI, payout automation, and GST-ready invoicing for Indian SMEs.",
        "pages_crawled": 5,
        "fetcher": "seeded",
    },
    "keyterms": ["PayFlow", "UPI", "GST", "Tally", "Zoho Books", "ClearTax", "T+1"],
    "contact": {"email": "support@payflow.example.in", "socials": {}},
    "sections": [
        {
            "id": "s1",
            "category": "pricing",
            "title": "Pricing & Transaction Fees",
            "url": "https://payflow.example.in/pricing",
            "summary": "0% fee on standard UPI collections up to ₹10 lakh/month, then 0.25% per transaction.",
            "facts": [
                "0% UPI fee up to ₹10 lakh/month",
                "0.25% per UPI transaction beyond ₹10 lakh/month",
                "1.8% flat on credit cards and netbanking",
                "No setup fee or annual maintenance charge",
            ],
            "keywords": ["pricing", "fee", "upi", "cost", "charges", "card", "netbanking"],
            "text": "PayFlow offers 0% fee on standard UPI collections up to ₹10 lakh/month. Beyond that, it is 0.25% per transaction. Credit card and netbanking settlements are 1.8% flat with no setup fee or annual maintenance charge.",
        },
        {
            "id": "s2",
            "category": "features",
            "title": "Settlement Speed",
            "url": "https://payflow.example.in/settlements",
            "summary": "Standard T+1 bank settlements, or instant 24x7 settlements under 15 seconds on the Growth plan.",
            "facts": ["T+1 standard settlement", "Instant 24x7 settlement under 15 seconds for ₹2 per payout"],
            "keywords": ["settlement", "speed", "instant", "payout", "bank", "t+1", "weekend"],
            "text": "Standard settlements happen T+1 directly to your linked Indian bank account. Instant settlements (under 15 seconds, 24x7 including weekends) are available on the Growth plan for ₹2 per payout.",
        },
        {
            "id": "s3",
            "category": "features",
            "title": "GST Invoicing & Compliance",
            "url": "https://payflow.example.in/gst",
            "summary": "Automatic GST-compliant invoices with HSN/SAC codes exported to Tally, Zoho Books, and ClearTax.",
            "facts": ["Auto GST invoices", "HSN/SAC code support", "Exports to Tally, Zoho Books, ClearTax"],
            "keywords": ["gst", "invoice", "tally", "zoho", "cleartax", "tax", "hsn", "sac"],
            "text": "Every payment automatically generates a GST-compliant invoice with HSN/SAC codes and exports directly to Tally, Zoho Books, and ClearTax.",
        },
        {
            "id": "s4",
            "category": "docs",
            "title": "Developer API & Webhooks",
            "url": "https://payflow.example.in/docs",
            "summary": "Integrate in under 10 minutes with Node.js, Python, or REST APIs and real-time webhooks.",
            "facts": ["Free test keys forever", "Events: payment.success, payout.failed, refund.processed"],
            "keywords": ["api", "sdk", "node", "python", "webhook", "developer", "integration"],
            "text": "Integrate in under 10 minutes using our Node.js, Python, or REST APIs. Test mode keys are free forever. Real-time webhooks notify you of payment.success, payout.failed, and refund.processed events.",
        },
        {
            "id": "s5",
            "category": "contact",
            "title": "Customer Support",
            "url": "https://payflow.example.in/support",
            "summary": "24x7 multilingual support across 6 Indian languages via phone, WhatsApp, and email.",
            "facts": ["English, Hindi, Tamil, Telugu, Kannada, Bengali", "support@payflow.example.in"],
            "keywords": ["support", "help", "contact", "email", "whatsapp", "phone", "24x7"],
            "text": "Support is available 24x7 in English, Hindi, Tamil, Telugu, Kannada, and Bengali via phone, WhatsApp, and email at support@payflow.example.in.",
        },
    ],
    "faqs": [
        {
            "q": "What are PayFlow's UPI transaction fees?",
            "a": "UPI collections are free up to ₹10 lakh per month, and 0.25% per transaction after that.",
        },
        {
            "q": "How fast are settlements?",
            "a": "Standard settlements are T+1. Instant 24x7 settlements happen in under 15 seconds for ₹2 per payout on the Growth plan.",
        },
        {
            "q": "Does PayFlow support GST export to Tally or Zoho Books?",
            "a": "Yes, every payment generates a GST invoice with HSN/SAC codes and exports directly to Tally, Zoho Books, and ClearTax.",
        },
    ],
}


def _site_path(site_id: str) -> Path:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", site_id)
    return SITES_DIR / f"{safe_id}.json"


def _ensure_store() -> None:
    SITES_DIR.mkdir(parents=True, exist_ok=True)
    demo_path = _site_path("demo-payflow")
    if not demo_path.exists():
        _atomic_write_json(demo_path, DEFAULT_DEMO_SITE)

    # One-time non-destructive migration from legacy single sites.json
    if LEGACY_SITES_FILE.exists():
        try:
            legacy = json.loads(LEGACY_SITES_FILE.read_text(encoding="utf-8"))
            if isinstance(legacy, dict):
                for sid, sdata in legacy.items():
                    if sid == "demo-payflow":
                        continue
                    target = _site_path(sid)
                    if not target.exists():
                        _atomic_write_json(target, sdata)
        except Exception:
            pass


def _load_all() -> List[Dict]:
    _ensure_store()
    sites: List[Dict] = []
    for file in sorted(SITES_DIR.glob("*.json")):
        try:
            sites.append(json.loads(file.read_text(encoding="utf-8")))
        except Exception:
            continue
    return sites


def _with_compat_chunks(site: Dict) -> Dict:
    """Keep `sections` & `chunks` populated cleanly from page-wise `pages` for UI compatibility."""
    if "pages" in site and site["pages"]:
        site = dict(site)
        if not site.get("sections"):
            site["sections"] = [
                {
                    "id": p.get("id", f"p{i + 1}"),
                    "category": p.get("category", "page"),
                    "title": p.get("title", "Page"),
                    "url": p.get("url", ""),
                    "summary": p.get("summary", ""),
                    "facts": p.get("key_points", []),
                    "keywords": p.get("keywords", []),
                    "text": p.get("text", p.get("summary", "")),
                }
                for i, p in enumerate(site["pages"])
            ]
        if not site.get("chunks"):
            site["chunks"] = [
                {
                    "id": p.get("id", f"p{i + 1}"),
                    "title": p.get("title", "Page"),
                    "url": p.get("url", ""),
                    "text": p.get("summary") or p.get("text", ""),
                }
                for i, p in enumerate(site["pages"])
            ]
    elif "chunks" not in site and "sections" in site:
        site = dict(site)
        site["chunks"] = [
            {
                "id": s.get("id", f"s{i + 1}"),
                "title": s.get("title", "Section"),
                "url": s.get("url", ""),
                "text": s.get("summary") or s.get("text", ""),
            }
            for i, s in enumerate(site.get("sections", []))
        ]
    return site


def list_sites_for_owner(owner_id: str) -> List[Dict]:
    return [
        _with_compat_chunks(s)
        for s in _load_all()
        if s.get("owner_id") == owner_id and not s.get("is_public_demo")
    ]


def get_public_demo_site() -> Dict:
    site = get_site("demo-payflow")
    return site if site else _with_compat_chunks(DEFAULT_DEMO_SITE)


def get_site(site_id: str) -> Optional[Dict]:
    _ensure_store()
    path = _site_path(site_id)
    if not path.exists():
        _site_cache.pop(site_id, None)
        return None
    try:
        mtime = path.stat().st_mtime
        cached = _site_cache.get(site_id)
        if cached and cached[0] == mtime:
            return dict(cached[1])
        loaded = _with_compat_chunks(json.loads(path.read_text(encoding="utf-8")))
        if site_id == "demo-payflow" and "od-IN" not in loaded["languages"]:
            loaded["languages"].append("od-IN")
        _site_cache[site_id] = (mtime, loaded)
        return dict(loaded)
    except Exception:
        return None


def save_site(site: Dict) -> Dict:
    _ensure_store()
    path = _site_path(site["id"])
    _atomic_write_json(path, site)
    enriched = _with_compat_chunks(site)
    try:
        _site_cache[site["id"]] = (path.stat().st_mtime, enriched)
    except OSError:
        _site_cache.pop(site["id"], None)
    return dict(enriched)


def delete_site_for_owner(site_id: str, owner_id: str) -> Optional[str]:
    _ensure_store()
    path = _site_path(site_id)
    if not path.exists():
        return None
    try:
        site = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if site.get("is_public_demo") or site.get("owner_id") != owner_id:
        return "forbidden"
    path.unlink(missing_ok=True)
    _site_cache.pop(site_id, None)
    return "deleted"


def retrieve_with_scores(
    site: Dict,
    query: str,
    top_k: int = 4,
    min_score: Optional[float] = None,
) -> Dict:
    """BM25-style scored retrieval with abstention threshold and duplicate suppression."""
    return retrieval.retrieve(site, query, top_k=top_k, min_score=min_score)


def retrieve_knowledge(site: Dict, query: str, top_k: int = 4) -> Tuple[List[Dict], List[Dict]]:
    """Backwards-compatible wrapper returning (top_items, top_faqs) above threshold."""
    result = retrieval.retrieve(site, query, top_k=top_k)
    return result["items"], result["faqs"]
