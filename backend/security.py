import ipaddress
import json
import math
import os
import re
import socket
import tempfile
import threading
import time
from collections import deque
from pathlib import Path
from typing import Deque, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import httpx

ALLOWED_URL_SCHEMES = {"http", "https"}
BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "ip6-localhost",
    "ip6-loopback",
    "metadata",
    "metadata.google.internal",
    "metadata.goog",
}
BLOCKED_HOSTNAME_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
)
CLOUD_METADATA_IPS = {
    ipaddress.ip_address("169.254.169.254"),
    ipaddress.ip_address("169.254.170.2"),
    ipaddress.ip_address("100.100.100.200"),
    ipaddress.ip_address("fd00:ec2::254"),
}
REDIRECT_STATUS_CODES = {301, 302, 303, 307, 308}

ALLOWED_DOCUMENT_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}
DOCUMENT_MIME_BY_EXT: Dict[str, set] = {
    ".pdf": {"application/pdf"},
    ".png": {"image/png"},
    ".jpg": {"image/jpeg", "image/jpg"},
    ".jpeg": {"image/jpeg", "image/jpg"},
    ".webp": {"image/webp"},
}

ALLOWED_AUDIO_EXTENSIONS = {
    "webm",
    "wav",
    "mp3",
    "mpeg",
    "ogg",
    "mp4",
    "m4a",
    "aac",
    "flac",
}
ALLOWED_AUDIO_MIMES = {
    "audio/webm",
    "video/webm",
    "audio/wav",
    "audio/x-wav",
    "audio/wave",
    "audio/mpeg",
    "audio/mp3",
    "audio/ogg",
    "video/ogg",
    "application/ogg",
    "audio/mp4",
    "video/mp4",
    "audio/x-m4a",
    "audio/m4a",
    "audio/aac",
    "audio/x-aac",
    "audio/flac",
    "audio/x-flac",
}


def _is_forbidden_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        ip_obj = ip_obj.ipv4_mapped
    if ip_obj in CLOUD_METADATA_IPS:
        return True
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
        or not ip_obj.is_global
    )


def _parse_ip_literal(host: str) -> Optional[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    cleaned = host.split("%", 1)[0].strip("[]")
    try:
        return ipaddress.ip_address(cleaned)
    except ValueError:
        return None


def validate_public_url(url: str) -> str:
    """Validate that a URL is a public http/https URL safe from SSRF."""
    if not isinstance(url, str):
        raise ValueError("URL must be a string.")
    cleaned = url.strip()
    if not cleaned:
        raise ValueError("URL must not be empty.")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        raise ValueError("URL contains invalid control characters.")

    parsed = urlparse(cleaned)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ALLOWED_URL_SCHEMES:
        raise ValueError(f"Unsupported URL scheme '{scheme or 'none'}'. Only http and https are allowed.")

    if parsed.username is not None or parsed.password is not None:
        raise ValueError("URLs containing embedded credentials are not allowed.")

    hostname = parsed.hostname
    if not hostname:
        raise ValueError("URL must include a valid hostname.")

    # Force port validation if present.
    port = parsed.port
    default_port = 443 if scheme == "https" else 80
    target_port = port if port is not None else default_port

    host_lower = hostname.lower().rstrip(".")
    if not host_lower:
        raise ValueError("URL must include a valid hostname.")
    if host_lower in BLOCKED_HOSTNAMES or any(host_lower.endswith(sfx) for sfx in BLOCKED_HOSTNAME_SUFFIXES):
        raise ValueError(f"Access to internal or local host '{hostname}' is blocked.")

    literal_ip = _parse_ip_literal(host_lower)
    if literal_ip is not None:
        if _is_forbidden_ip(literal_ip):
            raise ValueError(f"Access to non-public IP address '{literal_ip}' is blocked.")
        return cleaned

    try:
        addr_infos = socket.getaddrinfo(host_lower, target_port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve hostname '{hostname}'.") from exc

    if not addr_infos:
        raise ValueError(f"Hostname '{hostname}' did not resolve to any IP address.")

    for info in addr_infos:
        sockaddr = info[4]
        raw_ip = sockaddr[0] if sockaddr else ""
        ip_obj = _parse_ip_literal(str(raw_ip))
        if ip_obj is None:
            raise ValueError(f"Hostname '{hostname}' resolved to an invalid IP address '{raw_ip}'.")
        if _is_forbidden_ip(ip_obj):
            raise ValueError(
                f"Hostname '{hostname}' resolved to non-public IP address '{ip_obj}' and is blocked."
            )

    return cleaned


def safe_httpx_get(
    url: str,
    timeout: float = 15.0,
    max_redirects: int = 5,
    max_bytes: int = 2_000_000,
    headers: Optional[dict] = None,
) -> httpx.Response:
    """Perform an HTTP GET with per-hop SSRF validation and strict body size cap."""
    current_url = validate_public_url(url)
    req_headers = dict(headers) if headers else None

    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        for hop in range(max_redirects + 1):
            with client.stream("GET", current_url, headers=req_headers) as resp:
                if resp.status_code in REDIRECT_STATUS_CODES:
                    location = resp.headers.get("location")
                    if location:
                        if hop >= max_redirects:
                            raise ValueError(f"Too many redirects (maximum {max_redirects}).")
                        next_url = urljoin(current_url, location.strip())
                        current_url = validate_public_url(next_url)
                        continue

                content_length = resp.headers.get("content-length")
                if content_length:
                    try:
                        declared_len = int(content_length.strip())
                    except ValueError:
                        declared_len = -1
                    if declared_len > max_bytes:
                        raise ValueError(
                            f"Response Content-Length ({declared_len} bytes) exceeds limit of {max_bytes} bytes."
                        )

                chunks: List[bytes] = []
                total = 0
                for chunk in resp.iter_bytes():
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > max_bytes:
                        raise ValueError(f"Response body exceeded maximum allowed size of {max_bytes} bytes.")
                    chunks.append(chunk)

                # iter_bytes() already decodes content-encoding (gzip/br/deflate);
                # strip stale encoding/length headers so httpx.Response won't double-decode.
                cleaned_headers = httpx.Headers(
                    [
                        (k, v)
                        for k, v in resp.headers.multi_items()
                        if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")
                    ]
                )
                return httpx.Response(
                    status_code=resp.status_code,
                    headers=cleaned_headers,
                    content=b"".join(chunks),
                    request=resp.request,
                )

    raise ValueError(f"Too many redirects (maximum {max_redirects}).")


class RateLimiter:
    """Thread-safe in-memory sliding-window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: Dict[str, Deque[float]] = {}
        self._last_prune: float = 0.0

    def _prune_stale(self, now: float, max_age: float = 3600.0) -> None:
        stale_keys = [
            key
            for key, bucket in self._events.items()
            if not bucket or (now - bucket[-1]) > max_age
        ]
        for key in stale_keys:
            self._events.pop(key, None)
        self._last_prune = now

    def allow(self, key: str, limit: int, window_seconds: int) -> Tuple[bool, int]:
        """Check whether an event for `key` is allowed. Returns (allowed, retry_after_seconds)."""
        if limit <= 0 or window_seconds <= 0:
            return False, max(1, int(window_seconds))

        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            if len(self._events) > 5000 and (now - self._last_prune) > 60.0:
                self._prune_stale(now)

            bucket = self._events.get(key)
            if bucket is None:
                bucket = deque()
                self._events[key] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                retry_after = max(1, math.ceil((bucket[0] + window_seconds) - now))
                return False, retry_after

            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


voice_ask_ip_limiter = RateLimiter()
voice_ask_site_limiter = RateLimiter()
auth_ip_limiter = RateLimiter()


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if not raw:
        return default
    try:
        val = int(raw.strip())
        return val if val > 0 else default
    except ValueError:
        return default


def check_voice_ask_ip(
    client_ip: str,
    limit: Optional[int] = None,
    window_seconds: Optional[int] = None,
) -> Tuple[bool, int]:
    eff_limit = limit if limit is not None else _env_int("VOICE_ASK_IP_LIMIT", 30)
    eff_window = window_seconds if window_seconds is not None else _env_int("VOICE_ASK_IP_WINDOW_SECONDS", 60)
    return voice_ask_ip_limiter.allow(f"voice_ip:{client_ip or 'unknown'}", eff_limit, eff_window)


def check_voice_ask_site(
    site_id: str,
    limit: Optional[int] = None,
    window_seconds: Optional[int] = None,
) -> Tuple[bool, int]:
    eff_limit = limit if limit is not None else _env_int("VOICE_ASK_SITE_LIMIT", 120)
    eff_window = window_seconds if window_seconds is not None else _env_int("VOICE_ASK_SITE_WINDOW_SECONDS", 60)
    return voice_ask_site_limiter.allow(f"voice_site:{site_id or 'unknown'}", eff_limit, eff_window)


def check_auth_ip(
    client_ip: str,
    limit: Optional[int] = None,
    window_seconds: Optional[int] = None,
) -> Tuple[bool, int]:
    eff_limit = limit if limit is not None else _env_int("AUTH_IP_LIMIT", 20)
    eff_window = window_seconds if window_seconds is not None else _env_int("AUTH_IP_WINDOW_SECONDS", 300)
    return auth_ip_limiter.allow(f"auth_ip:{client_ip or 'unknown'}", eff_limit, eff_window)


def sanitize_filename(filename: str) -> str:
    """Strip paths and unsafe characters from an uploaded filename."""
    raw = (filename or "").replace("\\", "/")
    base = raw.rsplit("/", 1)[-1]
    base = re.sub(r"[\x00-\x1f\x7f]+", "", base).strip()
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return base[:120] or "upload"


def _normalize_mime(content_type: str) -> str:
    return (content_type or "").split(";", 1)[0].strip().lower()


def _matches_document_magic(ext: str, data: bytes) -> bool:
    if ext == ".pdf":
        return data.startswith(b"%PDF")
    if ext == ".png":
        return data.startswith(b"\x89PNG")
    if ext in (".jpg", ".jpeg"):
        return data.startswith(b"\xff\xd8\xff")
    if ext == ".webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


def validate_document_upload(
    filename: str,
    content_type: str,
    data: bytes,
    max_bytes: int = 15 * 1024 * 1024,
) -> str:
    """Validate uploaded document/image extension, MIME type, size, and magic bytes.

    Returns the normalized extension ('.pdf', '.png', '.jpg', or '.webp').
    """
    if not data:
        raise ValueError("Uploaded document is empty.")
    if len(data) > max_bytes:
        raise ValueError(f"Uploaded document exceeds maximum allowed size of {max_bytes} bytes.")

    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_DOCUMENT_EXTENSIONS:
        raise ValueError(
            f"Unsupported document type '{ext or 'none'}'. Allowed types: .pdf, .png, .jpg, .jpeg, .webp."
        )

    mime = _normalize_mime(content_type)
    if mime and mime != "application/octet-stream":
        allowed_mimes = DOCUMENT_MIME_BY_EXT[ext]
        if mime not in allowed_mimes:
            raise ValueError(f"MIME type '{mime}' does not match file extension '{ext}'.")

    if not _matches_document_magic(ext, data):
        raise ValueError(f"File content does not match expected signature for '{ext}'.")

    return ".jpg" if ext == ".jpeg" else ext


def validate_audio_upload(
    filename: str,
    content_type: str,
    data: bytes,
    max_bytes: int = 10 * 1024 * 1024,
) -> None:
    """Validate uploaded audio clip size, extension, and MIME type."""
    if not data or len(data) < 200:
        raise ValueError("Audio upload is empty or too short (minimum 200 bytes).")
    if len(data) > max_bytes:
        raise ValueError(f"Audio upload exceeds maximum allowed size of {max_bytes} bytes.")

    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower().lstrip(".")
    mime = _normalize_mime(content_type)

    if ext and ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise ValueError(
            f"Unsupported audio file extension '.{ext}'. Allowed: {', '.join(sorted(ALLOWED_AUDIO_EXTENSIONS))}."
        )

    if mime and mime != "application/octet-stream" and mime not in ALLOWED_AUDIO_MIMES:
        raise ValueError(f"Unsupported audio MIME type '{mime}'.")

    has_valid_ext = ext in ALLOWED_AUDIO_EXTENSIONS
    has_valid_mime = mime in ALLOWED_AUDIO_MIMES
    if not (has_valid_ext or has_valid_mime):
        raise ValueError("Audio upload must have a supported audio MIME type or file extension.")


def parse_cors_origins(raw: str) -> Tuple[List[str], bool]:
    """Parse CORS_ORIGINS safely, never enabling credentials with wildcard '*'."""
    origins = [item.strip() for item in (raw or "").split(",") if item.strip()]
    if not origins or "*" in origins:
        return ["*"], False
    return origins, True


def atomic_write_json(path: Path, data: object) -> None:
    """Atomically write JSON data to `path` via sibling temp file, fsync, and os.replace."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, indent=2)

    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=str(target.parent),
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp:
            tmp_path = Path(tmp.name)
            tmp.write(payload)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise
