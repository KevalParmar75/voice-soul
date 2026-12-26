import copy
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Optional, Tuple

import security
import database
from psycopg.errors import UniqueViolation

DATA_DIR = Path(__file__).parent / "data"
USERS_FILE = DATA_DIR / "users.json"
SESSIONS_FILE = DATA_DIR / "sessions.json"

MAX_PASSWORD_LENGTH = 256
MIN_PASSWORD_LENGTH = 6
MAX_EMAIL_LENGTH = 254
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_cache_lock = threading.Lock()
_json_cache: Dict[Path, Tuple[int, int, Dict]] = {}


def _get_session_ttl_seconds() -> int:
    raw = os.getenv("SESSION_TTL_HOURS", "168").strip()
    try:
        hours = float(raw)
        if hours <= 0:
            raise ValueError
    except ValueError:
        hours = 168.0
    return int(hours * 3600)


def _ensure_files() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not USERS_FILE.exists():
        security.atomic_write_json(USERS_FILE, {})
    if not SESSIONS_FILE.exists():
        security.atomic_write_json(SESSIONS_FILE, {})


def _load_json(path: Path) -> Dict:
    _ensure_files()
    try:
        stat = path.stat()
    except OSError:
        return {}

    with _cache_lock:
        cached = _json_cache.get(path)
        if cached and cached[0] == stat.st_mtime_ns and cached[1] == stat.st_size:
            return copy.deepcopy(cached[2])

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except Exception:
        data = {}

    with _cache_lock:
        _json_cache[path] = (stat.st_mtime_ns, stat.st_size, copy.deepcopy(data))
    return data


def _save_json(path: Path, data: Dict) -> None:
    _ensure_files()
    security.atomic_write_json(path, data)
    try:
        stat = path.stat()
        with _cache_lock:
            _json_cache[path] = (stat.st_mtime_ns, stat.st_size, copy.deepcopy(data))
    except OSError:
        with _cache_lock:
            _json_cache.pop(path, None)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.scrypt(
        password.encode("utf-8"),
        salt=bytes.fromhex(salt),
        n=2**14,
        r=8,
        p=1,
    )
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, hash_hex = stored_hash.split("$", 1)
        dk = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt_hex),
            n=2**14,
            r=8,
            p=1,
        )
        return hmac.compare_digest(dk.hex(), hash_hex)
    except Exception:
        return False


_DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(24))


def _parse_iso_utc(raw: Optional[str]) -> Optional[datetime]:
    if not raw or not isinstance(raw, str):
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _is_session_expired(sess: Dict, now: datetime, ttl_seconds: int) -> bool:
    if not isinstance(sess, dict):
        return True
    expires_at = _parse_iso_utc(sess.get("expires_at"))
    if expires_at is not None:
        return now >= expires_at
    created_at = _parse_iso_utc(sess.get("created_at"))
    if created_at is None:
        return True
    return now >= (created_at + timedelta(seconds=ttl_seconds))


def public_user(user: Dict) -> Dict:
    return {
        "id": user["id"],
        "email": user["email"],
        "name": user["name"],
        "created_at": user.get("created_at"),
    }


def register_user(email: str, password: str, name: str) -> Dict:
    norm_email = email.strip().lower()
    if not norm_email or len(norm_email) > MAX_EMAIL_LENGTH or not EMAIL_RE.match(norm_email):
        raise ValueError("Please enter a valid email address.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at most {MAX_PASSWORD_LENGTH} characters.")
    clean_name = name.strip() or norm_email.split("@")[0]

    users = {} if database.pool else _load_json(USERS_FILE)
    for existing in users.values():
        if existing.get("email") == norm_email:
            raise ValueError("An account with this email already exists.")

    user_id = f"usr_{uuid.uuid4().hex[:12]}"
    user = {
        "id": user_id,
        "email": norm_email,
        "name": clean_name,
        "password_hash": hash_password(password),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    if database.pool:
        try:
            database.write("user",user_id,user)
        except UniqueViolation:
            raise ValueError("An account with this email already exists.")
        return user
    users[user_id] = user
    _save_json(USERS_FILE, users)
    return user


def authenticate_user(email: str, password: str) -> Optional[Dict]:
    norm_email = email.strip().lower()
    if len(password) > MAX_PASSWORD_LENGTH:
        verify_password("x", _DUMMY_PASSWORD_HASH)
        return None
    if database.pool:
        user=database.user_by_email(norm_email)
        valid=verify_password(password,user["password_hash"] if user else _DUMMY_PASSWORD_HASH)
        return user if valid else None
    users = _load_json(USERS_FILE)
    for user in users.values():
        if user.get("email") == norm_email:
            if verify_password(password, user.get("password_hash", "")):
                return user
            return None
    # Constant-time defense against email enumeration.
    verify_password(password, _DUMMY_PASSWORD_HASH)
    return None


def create_session(user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    ttl_seconds = _get_session_ttl_seconds()
    session = {
        "user_id": user_id,
        "created_at": now.isoformat(),
        "expires_at": (now + timedelta(seconds=ttl_seconds)).isoformat(),
    }
    if database.pool:
        database.write("session",database.token_key(token),session)
    else:
        sessions = _load_json(SESSIONS_FILE)
        sessions[token] = session
        _save_json(SESSIONS_FILE, sessions)
    return token


def revoke_session(token: str) -> None:
    if database.pool:
        return database.revoke(token)
    sessions = _load_json(SESSIONS_FILE)
    if token in sessions:
        del sessions[token]
        _save_json(SESSIONS_FILE, sessions)


def get_user_by_token(token: Optional[str]) -> Optional[Dict]:
    if not token:
        return None
    if database.pool:
        session=database.read("session",database.token_key(token))
        if session and _is_session_expired(session,datetime.now(timezone.utc),_get_session_ttl_seconds()):
            database.revoke(token)
            return None
        return database.read("user",session["user_id"]) if session else None
    sessions = _load_json(SESSIONS_FILE)
    now = datetime.now(timezone.utc)
    ttl_seconds = _get_session_ttl_seconds()

    expired_tokens = [
        tok for tok, s in sessions.items() if _is_session_expired(s, now, ttl_seconds)
    ]
    if expired_tokens:
        for tok in expired_tokens:
            sessions.pop(tok, None)
        _save_json(SESSIONS_FILE, sessions)

    sess = sessions.get(token)
    if not sess:
        return None
    users = _load_json(USERS_FILE)
    return users.get(sess["user_id"])
