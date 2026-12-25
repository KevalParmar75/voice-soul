import asyncio
import os
import re
from typing import Dict, List, Set, Tuple
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

PRIORITY_HINTS = (
    "about",
    "pricing",
    "price",
    "plan",
    "project",
    "work",
    "portfolio",
    "feature",
    "service",
    "doc",
    "faq",
    "help",
    "support",
    "contact",
    "skill",
    "experience",
    "product",
)

SKIP_EXTENSIONS = (
    ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico",
    ".css", ".js", ".json", ".xml", ".zip", ".mp4", ".mp3", ".woff", ".woff2",
)

BOILERPLATE_TAGS = ["script", "style", "noscript", "svg", "iframe", "form", "nav", "footer", "aside"]

SOCIAL_DOMAINS = {
    "github": "github.com",
    "linkedin": "linkedin.com",
    "x": "x.com",
    "twitter": "twitter.com",
    "instagram": "instagram.com",
    "youtube": "youtube.com",
}


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _normalize_url(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path.rstrip("/") or "/"
    return f"{parsed.scheme}://{parsed.netloc}{path}"


def _is_crawlable_internal(base_netloc: str, candidate: str) -> bool:
    parsed = urlparse(candidate)
    if parsed.scheme not in ("http", "https"):
        return False
    if parsed.netloc.lower() != base_netloc.lower():
        return False
    lower_path = parsed.path.lower()
    if any(lower_path.endswith(ext) for ext in SKIP_EXTENSIONS):
        return False
    if any(skip in lower_path for skip in ("/login", "/signup", "/register", "/logout", "/cart", "/checkout")):
        return False
    return True


def _link_priority(url: str) -> int:
    lower = url.lower()
    for idx, hint in enumerate(PRIORITY_HINTS):
        if hint in lower:
            return idx
    return len(PRIORITY_HINTS) + len(lower.split("/"))


def _fetch_html_sync(url: str, use_browser: bool = False) -> Tuple[str, str]:
    """Fetch HTML using Scrapling Fetcher (optional DynamicFetcher fallback), with httpx fallback."""
    if use_browser:
        try:
            from scrapling.fetchers import DynamicFetcher  # type: ignore

            page = DynamicFetcher.fetch(url, headless=True, network_idle=True, timeout=25000)
            html = getattr(page, "html_content", None) or getattr(page, "body", b"").decode("utf-8", errors="ignore")
            return html, "scrapling-browser"
        except Exception:
            pass

    try:
        from scrapling.fetchers import Fetcher  # type: ignore

        page = Fetcher.get(url, timeout=15, follow_redirects=True)
        html = getattr(page, "html_content", None)
        if not html:
            body = getattr(page, "body", b"")
            html = body.decode("utf-8", errors="ignore") if isinstance(body, (bytes, bytearray)) else str(body)
        if html:
            return html, "scrapling"
    except Exception:
        pass

    with httpx.Client(timeout=15.0, follow_redirects=True) as client:
        resp = client.get(url, headers={"User-Agent": "SarvamVoiceWidgetBot/1.0"})
        resp.raise_for_status()
        return resp.text, "httpx"


def _parse_page(html: str, url: str) -> Dict:
    soup = BeautifulSoup(html, "html.parser")

    # Grab metadata and social links BEFORE stripping nav/footer
    title_tag = soup.find("title")
    og_title = soup.find("meta", attrs={"property": "og:title"})
    desc_meta = soup.find("meta", attrs={"name": "description"}) or soup.find(
        "meta", attrs={"property": "og:description"}
    )

    page_title = _clean_text(
        (og_title.get("content") if og_title else "") or (title_tag.get_text() if title_tag else "")
    )
    meta_desc = _clean_text(desc_meta.get("content") if desc_meta else "")

    socials: Dict[str, str] = {}
    emails: Set[str] = set()
    internal_links: List[str] = []
    base_netloc = urlparse(url).netloc

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith("mailto:"):
            email = href.replace("mailto:", "").split("?")[0].strip()
            if "@" in email:
                emails.add(email)
            continue
        if href.startswith(("#", "javascript:", "tel:")):
            continue
        abs_url = urljoin(url, href)
        lower_url = abs_url.lower()
        for key, domain in SOCIAL_DOMAINS.items():
            if domain in lower_url and key not in socials:
                socials[key] = abs_url
        if _is_crawlable_internal(base_netloc, abs_url):
            internal_links.append(_normalize_url(abs_url))

    # Strip boilerplate for clean section extraction
    for tag in soup(BOILERPLATE_TAGS):
        tag.decompose()
    for hidden in soup.select("[aria-hidden='true']"):
        hidden.decompose()

    # Section-aware extraction: group content under nearest h1/h2/h3
    root = soup.find("main") or soup.find("article") or soup.body or soup
    sections: List[Dict] = []
    current_heading = page_title or "Overview"
    current_lines: List[str] = []

    def flush_section() -> None:
        nonlocal current_lines
        joined = _clean_text(" ".join(current_lines))
        if len(joined) >= 25:
            sections.append({
                "title": current_heading[:120],
                "url": url,
                "text": joined[:1400],
            })
        current_lines = []

    for el in root.find_all(["h1", "h2", "h3", "p", "li", "td", "blockquote"]):
        txt = _clean_text(el.get_text(" ", strip=True))
        if not txt or len(txt) < 3:
            continue
        if el.name in ("h1", "h2", "h3"):
            flush_section()
            current_heading = txt
        else:
            if not current_lines or current_lines[-1] != txt:
                current_lines.append(txt)
    flush_section()

    # Fallback if page has no semantic heading structure
    if not sections:
        plain = _clean_text(root.get_text(" ", strip=True))
        if plain:
            sections = _split_sentence_safe(plain, url, page_title or "Page Content")

    return {
        "url": url,
        "title": page_title,
        "description": meta_desc,
        "emails": sorted(emails),
        "socials": socials,
        "internal_links": internal_links,
        "sections": sections,
    }


def _split_sentence_safe(text: str, url: str, title: str, max_chars: int = 750) -> List[Dict]:
    cleaned = _clean_text(text)
    if not cleaned:
        return []
    sentences = re.split(r"(?<=[.!?।])\s+", cleaned)
    sections: List[Dict] = []
    buf: List[str] = []
    buf_len = 0
    idx = 1

    for s in sentences:
        if not s:
            continue
        if buf and buf_len + len(s) + 1 > max_chars:
            sections.append({
                "title": f"{title} ({idx})" if idx > 1 else title,
                "url": url,
                "text": " ".join(buf),
            })
            buf = [s]
            buf_len = len(s)
            idx += 1
        else:
            buf.append(s)
            buf_len += len(s) + 1

    if buf:
        sections.append({
            "title": f"{title} ({idx})" if idx > 1 else title,
            "url": url,
            "text": " ".join(buf),
        })
    return sections


def _dedupe_sections(pages: List[Dict]) -> List[Dict]:
    seen_texts: Set[str] = set()
    cleaned: List[Dict] = []
    for p in pages:
        for sec in p.get("sections", []):
            key = re.sub(r"\W+", "", sec.get("text", "").lower())[:160]
            if not key or key in seen_texts:
                continue
            seen_texts.add(key)
            cleaned.append(sec)
    return cleaned


async def crawl_website(start_url: str, max_pages: int = 6) -> Dict:
    """Crawl up to max_pages same-domain pages using Scrapling and return clean structured raw data."""
    enable_browser = os.getenv("ENABLE_BROWSER_FALLBACK", "false").lower() == "true"
    root_norm = _normalize_url(start_url)

    html, fetcher_used = await asyncio.to_thread(_fetch_html_sync, start_url, False)
    root_page = _parse_page(html, start_url)
    root_text_len = sum(len(s.get("text", "")) for s in root_page["sections"])

    if root_text_len < 250 and enable_browser:
        b_html, b_fetcher = await asyncio.to_thread(_fetch_html_sync, start_url, True)
        b_page = _parse_page(b_html, start_url)
        b_len = sum(len(s.get("text", "")) for s in b_page["sections"])
        if b_len > root_text_len:
            root_page = b_page
            fetcher_used = b_fetcher

    pages = [root_page]
    visited: Set[str] = {root_norm}

    # Pick highest-signal internal links
    candidates = sorted(
        {u for u in root_page["internal_links"] if u not in visited},
        key=_link_priority,
    )[: max(0, max_pages - 1)]

    async def fetch_subpage(link: str) -> Dict:
        try:
            sub_html, _ = await asyncio.to_thread(_fetch_html_sync, link, False)
            return _parse_page(sub_html, link)
        except Exception:
            return {}

    if candidates:
        sub_results = await asyncio.gather(*(fetch_subpage(u) for u in candidates))
        for res in sub_results:
            if res and res.get("sections"):
                pages.append(res)

    all_emails: Set[str] = set()
    all_socials: Dict[str, str] = {}
    for p in pages:
        all_emails.update(p.get("emails", []))
        for k, v in p.get("socials", {}).items():
            all_socials.setdefault(k, v)

    sections = _dedupe_sections(pages)
    return {
        "fetcher": fetcher_used,
        "pages_crawled": len(pages),
        "title": root_page.get("title", ""),
        "description": root_page.get("description", ""),
        "contact": {
            "email": next(iter(sorted(all_emails)), None),
            "socials": all_socials,
        },
        "sections": sections[:24],
    }


def extract_from_raw_text(text: str, source_url: str, title: str) -> Dict:
    sections = _split_sentence_safe(text, source_url, title)
    return {
        "fetcher": "raw-text",
        "pages_crawled": 1,
        "title": title,
        "description": "",
        "contact": {"email": None, "socials": {}},
        "sections": sections,
    }
