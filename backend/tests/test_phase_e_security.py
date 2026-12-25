import json
import os
import socket
import sys
import tempfile
import threading
import unittest
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

import auth  # noqa: E402
import extractor  # noqa: E402
import security  # noqa: E402


def _fake_addrinfo(ip: str):
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    sockaddr = (ip, 443, 0, 0) if family == socket.AF_INET6 else (ip, 443)
    return [(family, socket.SOCK_STREAM, 6, "", sockaddr)]


class _FakeStreamResponse:
    def __init__(self, status_code: int, headers: dict, body: bytes, url: str) -> None:
        self.status_code = status_code
        self.headers = httpx.Headers(headers)
        self._body = body
        self.request = httpx.Request("GET", url)

    def iter_bytes(self):
        if self._body:
            yield self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class TestSSRFAndSafeFetch(unittest.TestCase):
    def test_blocks_disallowed_schemes_and_credentials(self) -> None:
        bad_urls = [
            "",
            "   ",
            "file:///etc/passwd",
            "ftp://example.com/file",
            "javascript:alert(1)",
            "gopher://127.0.0.1:6379/",
            "https://user:pass@example.com/",
            "http://admin@example.com/",
            "https://example.com/\r\nInjected: yes",
        ]
        for url in bad_urls:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    security.validate_public_url(url)

    def test_blocks_localhost_private_and_metadata_ips(self) -> None:
        bad_urls = [
            "http://localhost/admin",
            "http://LOCALHOST:8000/",
            "http://sub.localhost/",
            "http://127.0.0.1/",
            "http://127.0.0.1:8080/health",
            "http://[::1]/",
            "http://[::ffff:127.0.0.1]/",
            "http://0.0.0.0/",
            "http://169.254.169.254/latest/meta-data/",
            "http://metadata.google.internal/computeMetadata/v1/",
            "http://10.0.0.1/",
            "http://172.16.0.5/",
            "http://192.168.1.10/",
        ]
        for url in bad_urls:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    security.validate_public_url(url)

    def test_blocks_hostname_resolving_to_private_ip(self) -> None:
        for ip in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "::1"):
            with self.subTest(ip=ip):
                with patch("security.socket.getaddrinfo", return_value=_fake_addrinfo(ip)):
                    with self.assertRaises(ValueError):
                        security.validate_public_url("https://evil.example.com/")

    def test_allows_public_url(self) -> None:
        with patch("security.socket.getaddrinfo", return_value=_fake_addrinfo("93.184.216.34")):
            self.assertEqual(
                security.validate_public_url("https://example.com/about"),
                "https://example.com/about",
            )

    def test_safe_httpx_get_blocks_redirect_to_loopback(self) -> None:
        def fake_stream(self_client, method, url, headers=None):
            if url == "https://example.com/start":
                return _FakeStreamResponse(
                    302,
                    {"Location": "http://127.0.0.1:8000/secret"},
                    b"",
                    url,
                )
            raise AssertionError(f"Should never follow redirect to {url}")

        with patch("security.socket.getaddrinfo", return_value=_fake_addrinfo("93.184.216.34")):
            with patch.object(httpx.Client, "stream", fake_stream):
                with self.assertRaises(ValueError):
                    security.safe_httpx_get("https://example.com/start")

    def test_safe_httpx_get_follows_valid_redirect_and_caps_bytes(self) -> None:
        def fake_stream(self_client, method, url, headers=None):
            if url == "https://example.com/old":
                return _FakeStreamResponse(301, {"Location": "/new"}, b"", url)
            if url == "https://example.com/new":
                return _FakeStreamResponse(200, {"Content-Type": "text/plain"}, b"hello world", url)
            return _FakeStreamResponse(404, {}, b"", url)

        with patch("security.socket.getaddrinfo", return_value=_fake_addrinfo("93.184.216.34")):
            with patch.object(httpx.Client, "stream", fake_stream):
                resp = security.safe_httpx_get("https://example.com/old", max_bytes=100)
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.text, "hello world")

                with self.assertRaises(ValueError):
                    security.safe_httpx_get("https://example.com/old", max_bytes=5)

    def test_safe_httpx_get_strips_stale_content_encoding_header(self) -> None:
        def fake_stream(self_client, method, url, headers=None):
            return _FakeStreamResponse(
                200,
                {
                    "Content-Type": "text/html; charset=utf-8",
                    "Content-Encoding": "gzip",
                    "Content-Length": "4",
                },
                b"<html><body>decoded plaintext html</body></html>",
                url,
            )

        with patch("security.socket.getaddrinfo", return_value=_fake_addrinfo("93.184.216.34")):
            with patch.object(httpx.Client, "stream", fake_stream):
                resp = security.safe_httpx_get("https://example.com/gzip", max_bytes=1024)
                self.assertEqual(resp.status_code, 200)
                self.assertNotIn("content-encoding", resp.headers)
                self.assertIn("decoded plaintext html", resp.text)

    def test_extractor_validates_url_before_fetch(self) -> None:
        with patch("security.safe_httpx_get") as mock_get:
            with self.assertRaises(ValueError):
                extractor._fetch_html_sync("http://127.0.0.1:8000/secret", use_browser=False)
            with self.assertRaises(ValueError):
                extractor._fetch_html_sync("http://169.254.169.254/latest/meta-data/", use_browser=True)
            self.assertIsNone(extractor._fetch_text_sync("http://localhost/robots.txt"))
            mock_get.assert_not_called()

    def test_extractor_fetch_text_uses_safe_httpx_get(self) -> None:
        mock_resp = httpx.Response(200, text="User-agent: *", request=httpx.Request("GET", "https://example.com/robots.txt"))
        with patch("security.socket.getaddrinfo", return_value=_fake_addrinfo("93.184.216.34")):
            with patch("security.safe_httpx_get", return_value=mock_resp) as mock_get:
                txt = extractor._fetch_text_sync("https://example.com/robots.txt", timeout=8)
                self.assertEqual(txt, "User-agent: *")
                mock_get.assert_called_once()


class TestRateLimiter(unittest.TestCase):
    def test_allow_block_and_window_reset(self) -> None:
        limiter = security.RateLimiter()
        clock = [100.0]

        with patch("security.time.monotonic", side_effect=lambda: clock[0]):
            self.assertEqual(limiter.allow("ip:1.2.3.4", limit=2, window_seconds=10), (True, 0))
            self.assertEqual(limiter.allow("ip:1.2.3.4", limit=2, window_seconds=10), (True, 0))

            allowed, retry_after = limiter.allow("ip:1.2.3.4", limit=2, window_seconds=10)
            self.assertFalse(allowed)
            self.assertGreaterEqual(retry_after, 1)
            self.assertLessEqual(retry_after, 10)

            # Separate key is unaffected
            self.assertEqual(limiter.allow("ip:5.6.7.8", limit=2, window_seconds=10), (True, 0))

            # Advance past window
            clock[0] = 111.0
            self.assertEqual(limiter.allow("ip:1.2.3.4", limit=2, window_seconds=10), (True, 0))

    def test_thread_safety(self) -> None:
        limiter = security.RateLimiter()
        allowed_count = 0
        lock = threading.Lock()

        def worker():
            nonlocal allowed_count
            for _ in range(10):
                ok, _ = limiter.allow("shared", limit=15, window_seconds=60)
                if ok:
                    with lock:
                        allowed_count += 1

        threads = [threading.Thread(target=worker) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(allowed_count, 15)


class TestUploadValidation(unittest.TestCase):
    def test_document_upload_valid_magic_bytes(self) -> None:
        self.assertEqual(
            security.validate_document_upload("../../evil/doc.pdf", "application/pdf", b"%PDF-1.7 body"),
            ".pdf",
        )
        self.assertEqual(
            security.validate_document_upload("img.png", "image/png", b"\x89PNG\r\n\x1a\nrest"),
            ".png",
        )
        self.assertEqual(
            security.validate_document_upload("photo.jpeg", "image/jpeg", b"\xff\xd8\xff\xe0rest"),
            ".jpg",
        )
        self.assertEqual(
            security.validate_document_upload("pic.webp", "image/webp", b"RIFF1234WEBPrest"),
            ".webp",
        )

    def test_document_upload_rejects_bad_magic_ext_mime_and_size(self) -> None:
        cases = [
            ("fake.pdf", "application/pdf", b"<html>not a pdf</html>"),
            ("fake.png", "image/png", b"GIF89a"),
            ("fake.jpg", "image/jpeg", b"%PDF-1.4"),
            ("fake.webp", "image/webp", b"RIFF1234AVI "),
            ("script.svg", "image/svg+xml", b"<svg></svg>"),
            ("run.exe", "application/octet-stream", b"MZ\x90\x00"),
            ("empty.pdf", "application/pdf", b""),
            ("mismatch.pdf", "image/png", b"%PDF-1.7"),
        ]
        for fname, mime, data in cases:
            with self.subTest(filename=fname, mime=mime):
                with self.assertRaises(ValueError):
                    security.validate_document_upload(fname, mime, data)

        with self.assertRaises(ValueError):
            security.validate_document_upload("big.pdf", "application/pdf", b"%PDF-" + b"a" * 50, max_bytes=20)

    def test_audio_upload_validation(self) -> None:
        valid_audio = b"\x1a\x45\xdf\xa3" + b"\x00" * 250
        security.validate_audio_upload("clip.webm", "audio/webm", valid_audio)
        security.validate_audio_upload("clip.mp3", "audio/mpeg", valid_audio)
        security.validate_audio_upload("clip.wav", "audio/wav", valid_audio)
        security.validate_audio_upload("clip.m4a", "application/octet-stream", valid_audio)

        # Empty / too short
        with self.assertRaises(ValueError):
            security.validate_audio_upload("empty.wav", "audio/wav", b"")
        with self.assertRaises(ValueError):
            security.validate_audio_upload("tiny.wav", "audio/wav", b"x" * 199)

        # Oversized
        with self.assertRaises(ValueError):
            security.validate_audio_upload("huge.wav", "audio/wav", b"x" * 500, max_bytes=400)

        # Bad MIME / bad extension
        with self.assertRaises(ValueError):
            security.validate_audio_upload("evil.html", "text/html", valid_audio)
        with self.assertRaises(ValueError):
            security.validate_audio_upload("evil.exe", "audio/wav", valid_audio)
        with self.assertRaises(ValueError):
            security.validate_audio_upload("clip.wav", "image/png", valid_audio)


class TestCORSAndAtomicWrites(unittest.TestCase):
    def test_cors_never_allows_credentials_with_wildcard(self) -> None:
        self.assertEqual(security.parse_cors_origins("*"), (["*"], False))
        self.assertEqual(security.parse_cors_origins(""), (["*"], False))
        self.assertEqual(security.parse_cors_origins("*, https://app.example.com"), (["*"], False))
        self.assertEqual(
            security.parse_cors_origins("https://a.example.com, https://b.example.com"),
            (["https://a.example.com", "https://b.example.com"], True),
        )

    def test_atomic_write_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / "nested" / "state.json"
            security.atomic_write_json(target, {"ok": True, "count": 1})
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"ok": True, "count": 1})
            self.assertEqual(list(target.parent.glob("*.tmp")), [])

            # Non-serializable payload must fail without corrupting existing file or leaving .tmp files
            with self.assertRaises(TypeError):
                security.atomic_write_json(target, {"bad": object()})
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"ok": True, "count": 1})
            self.assertEqual(list(target.parent.glob("*.tmp")), [])


class TestAuthHardening(unittest.TestCase):
    @contextmanager
    def _isolated_auth(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            data_dir = Path(tmpdir)
            users_file = data_dir / "users.json"
            sessions_file = data_dir / "sessions.json"
            with (
                patch.object(auth, "DATA_DIR", data_dir),
                patch.object(auth, "USERS_FILE", users_file),
                patch.object(auth, "SESSIONS_FILE", sessions_file),
            ):
                with auth._cache_lock:
                    auth._json_cache.clear()
                yield users_file, sessions_file

    def test_register_validation_and_constant_time_unknown_email(self) -> None:
        with self._isolated_auth():
            with self.assertRaises(ValueError):
                auth.register_user("not-an-email", "secret123", "Bad")
            with self.assertRaises(ValueError):
                auth.register_user("user@example.com", "a" * 257, "LongPw")

            user = auth.register_user("user@example.com", "secret123", "Alice")
            self.assertEqual(user["email"], "user@example.com")

            # Unknown email triggers dummy scrypt verify
            with patch.object(auth, "verify_password", wraps=auth.verify_password) as mock_verify:
                self.assertIsNone(auth.authenticate_user("missing@example.com", "secret123"))
                mock_verify.assert_called_once()

            # Overly long password fails cleanly without authenticating
            self.assertIsNone(auth.authenticate_user("user@example.com", "a" * 300))

    def test_session_expiration_and_pruning(self) -> None:
        with self._isolated_auth() as (_, sessions_file):
            user = auth.register_user("alice@example.com", "secret123", "Alice")
            with patch.dict(os.environ, {"SESSION_TTL_HOURS": "2"}):
                active_tok = auth.create_session(user["id"])
                self.assertIsNotNone(auth.get_user_by_token(active_tok))

                # Inject an expired session and a legacy expired session (created_at only)
                sessions = json.loads(sessions_file.read_text(encoding="utf-8"))
                past = (datetime.now(timezone.utc) - timedelta(hours=5)).isoformat()
                sessions["expired_tok"] = {"user_id": user["id"], "created_at": past, "expires_at": past}
                sessions["legacy_tok"] = {"user_id": user["id"], "created_at": past}
                # Rewrite via atomic helper and force mtime bump if needed
                security.atomic_write_json(sessions_file, sessions)
                st = sessions_file.stat()
                os.utime(sessions_file, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))

                self.assertIsNone(auth.get_user_by_token("expired_tok"))
                self.assertIsNone(auth.get_user_by_token("legacy_tok"))
                self.assertEqual(auth.get_user_by_token(active_tok)["id"], user["id"])

                remaining = json.loads(sessions_file.read_text(encoding="utf-8"))
                self.assertIn(active_tok, remaining)
                self.assertNotIn("expired_tok", remaining)
                self.assertNotIn("legacy_tok", remaining)


if __name__ == "__main__":
    unittest.main()
