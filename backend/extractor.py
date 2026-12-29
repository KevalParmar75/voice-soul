import asyncio
import hashlib
import json
import os
import re
import xml.etree.ElementTree as ET
from collections import Counter
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

import security

SKIP_EXTENSIONS = (
    ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico",
    ".css", ".js", ".json", ".xml", ".zip", ".mp4", ".mp3", ".woff", ".woff2",
    ".txt", ".csv", ".gz",
)

SKIP_PATH_FRAGMENTS = (
    "/login", "/signin", "/signup", "/register", "/logout",
    "/cart", "/checkout", "/wp-admin", "/admin", "/feed",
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

QUESTION_START_RE = re.compile(
    r"^(what|how|why|when|where|who|which|can|could|do|does|did|is|are|was|were|will|would|should|may)\b",
    re.IGNORECASE,
)


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def smart_truncate(text: str, max_chars: int) -> str:
    cleaned = _clean_text(text)
    if len(cleaned) <= max_chars:
        return cleaned
    window = cleaned[:max_chars]
    sent_end = max(window.rfind(". "), window.rfind("! "), window.rfind("? "), window.rfind("। "))
    if sent_end >= max_chars * 0.5:
        return window[: sent_end + 1].strip()
    word_end = window.rfind(" ")
    if word_end > 0:
        return window[:word_end].rstrip(" ,;:-") + "…"
    return window


def _normalize_url(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path.rstrip("/") or "/"
    return f"{parsed.scheme}://{parsed.netloc}{path}"


def _same_domain(base_netloc: str, candidate_netloc: str) -> bool:
    return base_netloc.lower().removeprefix("www.") == candidate_netloc.lower().removeprefix("www.")


def _is_crawlable_internal(base_netloc: str, candidate: str) -> bool:
    parsed = urlparse(candidate)
    if parsed.scheme not in ("http", "https"):
        return False
    if not _same_domain(base_netloc, parsed.netloc):
        return False
    lower_path = parsed.path.lower()
    if any(lower_path.endswith(ext) for ext in SKIP_EXTENSIONS):
        return False
    if any(skip in lower_path for skip in SKIP_PATH_FRAGMENTS):
        return False
    return True


def _fetch_text_sync(url: str, timeout: int = 12) -> Optional[str]:
    try:
        safe_url = security.validate_public_url(url)
        resp = security.safe_httpx_get(
            safe_url,
            timeout=float(timeout),
            max_redirects=5,
            max_bytes=2_000_000,
            headers={"User-Agent": "SarvamVoiceWidgetBot/1.0"},
        )
        if resp.status_code == 200 and resp.text:
            return resp.text
    except Exception:
        pass
    return None


def _fetch_html_sync(url: str, use_browser: bool = False) -> Tuple[str, str]:
    safe_url = security.validate_public_url(url)

    if use_browser:
        try:
            from scrapling.fetchers import DynamicFetcher  # type: ignore

            page = DynamicFetcher.fetch(safe_url, headless=True, network_idle=True, timeout=25000)
            final_url = getattr(page, "url", None)
            if isinstance(final_url, str) and final_url:
                security.validate_public_url(final_url)
            html = getattr(page, "html_content", None) or getattr(page, "body", b"").decode("utf-8", errors="ignore")
            return html, "scrapling-browser"
        except ValueError:
            raise
        except Exception:
            pass

    try:
        from scrapling.fetchers import Fetcher  # type: ignore

        page = Fetcher.get(safe_url, timeout=15, follow_redirects=False)
        status = getattr(page, "status", 200)
        final_url = getattr(page, "url", None)
        if isinstance(final_url, str) and final_url:
            security.validate_public_url(final_url)
        if status in (301, 302, 303, 307, 308):
            raise RuntimeError("Redirect encountered; falling back to validated HTTP client.")
        html = getattr(page, "html_content", None)
        if not html:
            body = getattr(page, "body", b"")
            html = body.decode("utf-8", errors="ignore") if isinstance(body, (bytes, bytearray)) else str(body)
        if html:
            return html, "scrapling"
    except ValueError:
        raise
    except Exception:
        pass

    resp = security.safe_httpx_get(
        safe_url,
        timeout=15.0,
        max_redirects=5,
        max_bytes=2_000_000,
        headers={"User-Agent": "SarvamVoiceWidgetBot/1.0"},
    )
    resp.raise_for_status()
    return resp.text, "httpx"


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _parse_sitemap_xml(xml_text: str) -> Tuple[List[str], List[Tuple[str, float]]]:
    child_sitemaps: List[str] = []
    page_entries: List[Tuple[str, float]] = []
    try:
        root = ET.fromstring(xml_text.strip())
    except ET.ParseError:
        return child_sitemaps, page_entries

    root_tag = _strip_ns(root.tag).lower()
    if root_tag == "sitemapindex":
        for elem in root:
            if _strip_ns(elem.tag).lower() == "sitemap":
                for child in elem:
                    if _strip_ns(child.tag).lower() == "loc" and child.text:
                        child_sitemaps.append(child.text.strip())
    elif root_tag == "urlset":
        for elem in root:
            if _strip_ns(elem.tag).lower() == "url":
                loc: Optional[str] = None
                priority = 0.5
                for child in elem:
                    ctag = _strip_ns(child.tag).lower()
                    if ctag == "loc" and child.text:
                        loc = child.text.strip()
                    elif ctag == "priority" and child.text:
                        try:
                            priority = float(child.text.strip())
                        except ValueError:
                            priority = 0.5
                if loc:
                    page_entries.append((loc, priority))
    return child_sitemaps, page_entries


async def discover_sitemap_urls(start_url: str, max_sitemaps: int = 10) -> Tuple[bool, List[str]]:
    parsed = urlparse(start_url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    base_netloc = parsed.netloc

    queue: List[str] = []
    seen_sitemaps: Set[str] = set()

    robots_txt = await asyncio.to_thread(_fetch_text_sync, f"{origin}/robots.txt", 10)
    if robots_txt:
        for line in robots_txt.splitlines():
            if line.lower().startswith("sitemap:"):
                sm_url = line.split(":", 1)[1].strip()
                if sm_url.startswith("http"):
                    queue.append(sm_url)

    queue.extend([f"{origin}/sitemap.xml", f"{origin}/sitemap_index.xml"])

    found_any_sitemap = False
    url_priorities: Dict[str, float] = {}

    while queue and len(seen_sitemaps) < max_sitemaps:
        sm_url = queue.pop(0)
        if sm_url in seen_sitemaps:
            continue
        seen_sitemaps.add(sm_url)

        xml_text = await asyncio.to_thread(_fetch_text_sync, sm_url, 12)
        if not xml_text or "<" not in xml_text:
            continue
        child_sitemaps, page_entries = _parse_sitemap_xml(xml_text)
        if child_sitemaps or page_entries:
            found_any_sitemap = True
        for child_sm in child_sitemaps:
            if child_sm not in seen_sitemaps:
                queue.append(child_sm)
        for loc, prio in page_entries:
            if _is_crawlable_internal(base_netloc, loc):
                norm = _normalize_url(loc)
                url_priorities[norm] = max(url_priorities.get(norm, 0.0), prio)

    ordered = sorted(
        url_priorities.keys(),
        key=lambda u: (-url_priorities[u], len(urlparse(u).path.strip("/").split("/")), u),
    )
    return found_any_sitemap, ordered


def _looks_like_question(text: str) -> bool:
    t = _clean_text(text)
    if len(t) < 8 or len(t) > 220:
        return False
    return t.endswith("?") or bool(QUESTION_START_RE.match(t))


def _extract_faq_candidates(soup: BeautifulSoup) -> List[Dict[str, str]]:
    """Detect Q&A pairs structurally regardless of what heading the site uses."""
    faqs: List[Dict[str, str]] = []
    seen_q: Set[str] = set()

    def add_pair(q: str, a: str) -> None:
        cq = _clean_text(q)
        ca = _clean_text(a)
        if len(cq) < 6 or len(ca) < 8:
            return
        key = re.sub(r"\W+", "", cq.lower())
        if not key or key in seen_q:
            return
        seen_q.add(key)
        faqs.append({"q": smart_truncate(cq, 220), "a": smart_truncate(ca, 600)})

    # 1. schema.org FAQPage JSON-LD
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text() or ""
        if "FAQPage" not in raw and "Question" not in raw:
            continue
        try:
            data = json.loads(raw)
        except Exception:
            continue
        items = data if isinstance(data, list) else [data]
        for obj in items:
            if not isinstance(obj, dict):
                continue
            graph = obj.get("@graph", [obj])
            for node in graph:
                if isinstance(node, dict) and node.get("@type") == "FAQPage":
                    for entity in node.get("mainEntity", []):
                        if isinstance(entity, dict):
                            q = entity.get("name", "")
                            acc = entity.get("acceptedAnswer") or {}
                            a = acc.get("text", "") if isinstance(acc, dict) else ""
                            add_pair(q, BeautifulSoup(a, "html.parser").get_text(" ", strip=True))

    # 2. Native <details><summary> accordions
    for details in soup.find_all("details"):
        summary = details.find("summary")
        if not summary:
            continue
        q = summary.get_text(" ", strip=True)
        summary_copy = summary.extract()
        a = details.get_text(" ", strip=True)
        details.insert(0, summary_copy)
        add_pair(q, a)

    # 3. Definition lists <dl><dt><dd>
    for dt in soup.find_all("dt"):
        dd = dt.find_next_sibling("dd")
        if dd:
            add_pair(dt.get_text(" ", strip=True), dd.get_text(" ", strip=True))

    # 4. Question-shaped headings followed by answer text
    for h in soup.find_all(["h2", "h3", "h4"]):
        htxt = _clean_text(h.get_text(" ", strip=True))
        if not _looks_like_question(htxt):
            continue
        ans_parts: List[str] = []
        for sib in h.find_next_siblings():
            if sib.name in ("h1", "h2", "h3", "h4"):
                break
            stxt = _clean_text(sib.get_text(" ", strip=True))
            if stxt:
                ans_parts.append(stxt)
            if sum(len(x) for x in ans_parts) > 500:
                break
        if ans_parts:
            add_pair(htxt, " ".join(ans_parts))

    return faqs[:15]


def _parse_page(html: str, url: str) -> Dict:
    soup = BeautifulSoup(html, "html.parser")

    # Grab FAQ candidates BEFORE stripping scripts (JSON-LD lives in <script>)
    faq_candidates = _extract_faq_candidates(soup)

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

    for tag in soup(BOILERPLATE_TAGS):
        if tag.name == "aside" and tag.find(["dl", "table", "address"]):
            continue
        tag.decompose()
    for hidden in soup.select("[aria-hidden='true']"):
        hidden.decompose()

    root = soup.find("main") or soup.find("article") or soup.body or soup

    # Collect clean, deduplicated lines for this single page
    raw_lines: List[str] = []
    seen_lines: Set[str] = set()
    for el in root.find_all(["h1", "h2", "h3", "h4", "p", "li", "td", "blockquote"]):
        txt = _clean_text(el.get_text(" ", strip=True))
        if len(txt) < 4:
            continue
        norm = re.sub(r"\W+", "", txt.lower())
        if not norm or norm in seen_lines:
            continue
        seen_lines.add(norm)
        raw_lines.append(txt)

    if not raw_lines:
        plain = _clean_text(root.get_text(" ", strip=True))
        if plain:
            raw_lines = [plain]

    h1 = root.find("h1")
    display_title = page_title or (_clean_text(h1.get_text(" ", strip=True)) if h1 else url)

    return {
        "url": _normalize_url(url),
        "title": smart_truncate(display_title, 120),
        "description": meta_desc,
        "emails": sorted(emails),
        "socials": socials,
        "internal_links": internal_links,
        "lines": raw_lines,
        "page_text": _clean_text(root.get_text(" ", strip=True)),
        "faq_candidates": faq_candidates,
    }


def _strip_cross_page_boilerplate(pages: List[Dict]) -> None:
    """Remove lines repeated across >= 60% of pages (headers, cookie banners, repeated CTAs)."""
    if len(pages) < 3:
        return
    counts: Counter = Counter()
    for p in pages:
        unique_norms = {re.sub(r"\W+", "", ln.lower())[:160] for ln in p.get("lines", []) if ln}
        for norm in unique_norms:
            counts[norm] += 1
    threshold = max(2, int(len(pages) * 0.6))
    boilerplate = {norm for norm, c in counts.items() if c >= threshold}
    for p in pages:
        p["lines"] = [
            ln for ln in p.get("lines", [])
            if re.sub(r"\W+", "", ln.lower())[:160] not in boilerplate
        ]


def _page_content_hash(text: str) -> str:
    norm = re.sub(r"\W+", "", (text or "").lower())
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()


async def crawl_website(start_url: str, max_pages: int = 25) -> Dict:
    """Generic sitemap-first, page-wise crawler using Scrapling. Zero duplication, zero site bias."""
    enable_browser = os.getenv("ENABLE_BROWSER_FALLBACK", "false").lower() == "true"
    root_norm = _normalize_url(start_url)

    sitemap_found, sitemap_urls = await discover_sitemap_urls(start_url)

    html, fetcher_used = await asyncio.to_thread(_fetch_html_sync, start_url, False)
    root_page = _parse_page(html, start_url)
    root_len = sum(len(x) for x in root_page["lines"])

    if root_len < 250 and enable_browser:
        b_html, b_fetcher = await asyncio.to_thread(_fetch_html_sync, start_url, True)
        b_page = _parse_page(b_html, start_url)
        if sum(len(x) for x in b_page["lines"]) > root_len:
            root_page = b_page
            fetcher_used = b_fetcher

    pages: List[Dict] = [root_page]
    visited: Set[str] = {root_norm}
    queued: Set[str] = {root_norm}
    queue: List[str] = []

    for u in sitemap_urls + sorted(set(root_page["internal_links"])):
        if u not in queued:
            queued.add(u)
            queue.append(u)

    sem = asyncio.Semaphore(5)

    async def fetch_one(link: str) -> Optional[Dict]:
        async with sem:
            try:
                sub_html, _ = await asyncio.to_thread(_fetch_html_sync, link, False)
                parsed_page = _parse_page(sub_html, link)
                if sum(len(x) for x in parsed_page["lines"]) < 150 and enable_browser:
                    b_html, _ = await asyncio.to_thread(_fetch_html_sync, link, True)
                    b_page = _parse_page(b_html, link)
                    if sum(len(x) for x in b_page["lines"]) > sum(len(x) for x in parsed_page["lines"]):
                        return b_page
                return parsed_page
            except Exception:
                return None

    while queue and len(visited) < max_pages:
        remaining = max_pages - len(visited)
        batch = queue[:remaining]
        queue = queue[remaining:]
        visited.update(batch)

        results = await asyncio.gather(*(fetch_one(u) for u in batch))
        for res in results:
            if not res:
                continue
            if res.get("lines"):
                pages.append(res)
            for link in res.get("internal_links", []):
                if link not in queued and len(queued) < max_pages * 3:
                    queued.add(link)
                    queue.append(link)

    # Strip repeated cross-page boilerplate & deduplicate identical pages
    _strip_cross_page_boilerplate(pages)

    clean_pages: List[Dict] = []
    seen_hashes: Set[str] = set()
    all_emails: Set[str] = set()
    all_socials: Dict[str, str] = {}

    for p in pages:
        body_text = _clean_text(" ".join(p.get("lines", [])))
        if len(body_text) < 40 and not p.get("faq_candidates"):
            continue
        chash = _page_content_hash(body_text)
        if chash in seen_hashes:
            continue
        seen_hashes.add(chash)

        all_emails.update(p.get("emails", []))
        for k, v in p.get("socials", {}).items():
            all_socials.setdefault(k, v)

        clean_pages.append({
            "url": p["url"],
            "title": p["title"],
            "description": p.get("description", ""),
            "content": smart_truncate(body_text, 4500),
            "faq_candidates": p.get("faq_candidates", []),
        })

    return {
        "fetcher": fetcher_used,
        "sitemap_found": sitemap_found,
        "pages_discovered": len(queued),
        "pages_crawled": len(clean_pages),
        "page_urls": [p["url"] for p in clean_pages],
        "title": root_page.get("title", ""),
        "description": root_page.get("description", ""),
        "contact": {
            "email": next(iter(sorted(all_emails)), None),
            "socials": all_socials,
        },
        "pages": clean_pages,
    }


def extract_from_raw_text(text: str, source_url: str, title: str) -> Dict:
    cleaned = _clean_text(text)
    return {
        "fetcher": "raw-text",
        "sitemap_found": False,
        "pages_discovered": 1,
        "pages_crawled": 1,
        "page_urls": [source_url],
        "title": title,
        "description": "",
        "contact": {"email": None, "socials": {}},
        "pages": [
            {
                "url": source_url,
                "title": title,
                "description": "",
                "content": smart_truncate(cleaned, 6000),
                "faq_candidates": [],
            }
        ],
    }
