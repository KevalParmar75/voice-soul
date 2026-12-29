"""Bounded local extraction and materialization into the existing BM25 schema."""

import re
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser
from xml.etree import ElementTree
from zipfile import ZipFile

from bs4 import BeautifulSoup
from fastapi import HTTPException
from pypdf import PdfReader

import extractor
import security


def document(name, data):
    ext = Path(name).suffix.lower()
    if not data or len(data) > 5_000_000:
        raise HTTPException(400, "Choose a nonempty file under 5 MB.")
    try:
        if ext == ".pdf" and data.startswith(b"%PDF-"):
            reader = PdfReader(BytesIO(data), strict=True)
            if reader.is_encrypted or len(reader.pages) > 100:
                raise ValueError()
            text = "\n".join(p.extract_text() for p in reader.pages)
        elif ext == ".docx":
            with ZipFile(BytesIO(data)) as archive:
                if archive.getinfo("word/document.xml").file_size > 5_000_000:
                    raise ValueError()
                xml = archive.read("word/document.xml")
                if b"<!DOCTYPE" in xml:
                    raise ValueError()
                root = ElementTree.fromstring(xml)
                text = "\n".join("".join(p.itertext()) for p in root.findall(".//{*}p"))
        elif ext in {".txt", ".csv", ".md", ".markdown"}:
            text = data.decode("utf-8-sig")
            if "\x00" in text or data.startswith((b"%PDF", b"PK\x03\x04")):
                raise ValueError()
        else:
            raise ValueError()
    except Exception:
        raise HTTPException(
            400, "Invalid document. Use a text PDF, DOCX or UTF-8 TXT, Markdown or CSV."
        )
    if not text.strip() or len(text) > 120000:
        raise HTTPException(400, "Expected 1 to 120,000 readable characters.")
    return text.strip()


def crawl(src, progress):
    start = security.validate_public_url(src["url"])
    origin = urlsplit(start)
    bot = "VoiceSoul"
    rules = RobotFileParser()
    queue = [(start, 0)]
    seen, hashes = set(), set()
    src.update(report=[], pages=[])

    def get(url):
        return security.safe_httpx_get(
            url, headers={"User-Agent": bot}, timeout=8, max_redirects=0
        )

    robots = get(urljoin(start, "/robots.txt"))
    if robots.status_code not in (404, 410):
        robots.raise_for_status()
        rules.parse(robots.text.splitlines())
    else:
        rules.parse([])
    if rules.crawl_delay(bot) or rules.request_rate(bot):
        raise ValueError("Timed crawling unavailable")
    maps = rules.site_maps() or [urljoin(start, "/sitemap.xml")]
    for _ in range(3 if src["depth"] else 0):
        if not maps:
            break
        url = maps.pop(0)
        if urlsplit(url)[:2] != origin[:2] or not rules.can_fetch(bot, url):
            continue
        try:
            response = get(url)
            response.raise_for_status()
            children, entries = extractor._parse_sitemap_xml(response.text)
            maps.extend(children[:3])
            queue.extend((u, 1) for u, _ in entries[:100])
        except Exception:
            continue
    for url, depth in queue:
        if len(seen) >= src["limit"]:
            break
        if urlsplit(url)[:2] != origin[:2] or not extractor._is_crawlable_internal(
            origin.netloc, url
        ):
            continue
        key = extractor._normalize_url(url)
        if key in seen:
            continue
        seen.add(key)
        row = {"url": key, "status": "skipped"}
        src["report"].append(row)
        progress(len(seen))
        if not rules.can_fetch(bot, url):
            continue
        try:
            res = get(url)
            res.raise_for_status()
            tags = BeautifulSoup(res.text, "html.parser").find_all(
                "meta", attrs={"name": ["robots", "VoiceSoul"]}
            )
            flags = (
                res.headers.get("x-robots-tag", "")
                + " "
                + " ".join(t.get("content", "") for t in tags)
            ).lower()
            if "html" not in res.headers.get("content-type", "") or "none" in flags:
                continue
            page = extractor._parse_page(res.text, url)
            if depth < src["depth"] and "nofollow" not in flags:
                queue.extend((link, depth + 1) for link in page["internal_links"][:100])
            text = page["page_text"][:16000]
            if "noindex" in flags or not text or text in hashes:
                continue
            hashes.add(text)
            src["pages"].append(
                dict(
                    title=page["title"],
                    url=key,
                    text=text,
                    emails=page["emails"],
                    socials=page["socials"],
                )
            )
            row["status"] = "excluded" if key in src["excluded"] else "indexed"
        except Exception:
            row["status"] = "failed"


def _stored_sources(site):
    if "sources" in site:
        return site["sources"]
    return [
        dict(
            id="original",
            name="Original index",
            kind="import",
            enabled=True,
            pages=site.get("pages") or site.get("sections") or site.get("chunks") or [],
            faqs=site.get("faqs", []),
            excluded=[],
            indexed=site.get("created_at"),
            contact=site.get("contact"),
            meta=site.get("meta"),
        )
    ]


def sources(site):
    """Expose legacy Builder attachments separately without writing on read."""
    rows = []
    for src in _stored_sources(site):
        if src["kind"] != "import":
            rows.append(src)
            continue
        docs = [p for p in src["pages"] if p.get("url", "").startswith("doc://")]
        if not docs:
            rows.append(src)
            continue
        urls = {p["url"] for p in docs}
        rows.append(dict(src, pages=[p for p in src["pages"] if p.get("url") not in urls],
                         faqs=[f for f in src.get("faqs", []) if f.get("url") not in urls]))
        seen = set()
        for page in docs:
            url = page["url"]
            text = page.get("text") or page.get("summary") or ""
            uid = "legacy-" + sha256((url + "\0" + text).encode()).hexdigest()[:24]
            while uid in seen:
                uid += "-2"
            seen.add(uid)
            rows.append(dict(id=uid, kind="document", name=url[6:] or page["title"],
                             pages=[dict(page, text=text)], enabled=src["enabled"], excluded=[],
                             indexed=src.get("indexed"), legacy=True, faqs=page.get("faqs", [])))
    return rows


def rebuild(site):
    site["page_index_version"] = 2
    site.update(pages=[], faqs=[], keyterms=[], contact={}, meta={}, description="")
    for field in ("sections", "chunks"):
        site.pop(field, None)
    urls = set()
    for src in site["sources"]:
        src["count"] = 0
        for row in src.get("report", []):
            if row["status"] in ("indexed", "excluded"):
                row["status"] = (
                    "excluded" if row["url"] in src["excluded"] else "indexed"
                )
        if not src["enabled"]:
            continue
        if src.get("contact"):
            site["contact"] = dict(
                src["contact"], socials=dict(src["contact"].get("socials") or {})
            )
        if src.get("meta"):
            site["meta"] = src["meta"]
        site["faqs"].extend(src.get("faqs", []))
        for page in src["pages"]:
            url = page.get("url", "")
            if url in src["excluded"] or (
                url.startswith("http") and url in urls and src["kind"] == "website"
            ):
                continue
            urls.add(url)
            if page.get("emails") and not site["contact"].get("email"):
                site["contact"]["email"] = page["emails"][0]
            if page.get("socials"):
                site["contact"].setdefault("socials", {}).update(page["socials"])
            text = page.get("text") or page.get("summary") or ""
            if src["kind"] in ("website", "import") and url.startswith(("http://", "https://")):
                item = dict(page, id=f"p{len(site['pages']) + 1}", text=text, page_wise=True)
                item["summary"] = page.get("summary") or text[:360]
                site["pages"].append(item)
                src["count"] += 1
                continue
            for i in range(0, max(1, len(text)), 1000):
                # Keep contact details intact across document chunk boundaries.
                start = max(0, i - 160) if src["kind"] == "document" else i
                part = text[start : i + 1000]
                item = dict(page, id=f"p{len(site['pages']) + 1}", text=part)
                if src["kind"] == "document":
                    # Search labels only. Keep the original text as evidence and
                    # never promote a person's details to site-wide contact info.
                    item["keywords"] = []
                    if re.search(r"[\w.+-]+@[\w.-]+\.\w{2,}", part):
                        item["keywords"].extend(["email", "contact"])
                    if re.search(r"(?<!\d)\+?\d(?:[ ().-]*\d){9,14}(?!\d)", part):
                        item["keywords"].extend(["phone", "mobile", "telephone", "contact"])
                if src["kind"] != "import":
                    item["summary"] = part
                site["pages"].append(item)
                src["count"] += 1
    site["keyterms"] = list(dict.fromkeys(p.get("title", "") for p in site["pages"]))[
        :40
    ]
