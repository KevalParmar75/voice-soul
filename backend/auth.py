import hashlib
import hmac
import json
import secrets
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

DATA_DIR = Path(__file__).parent / "data"
USERS_FILE = DATA_DIR / "users.json"
SESSIONS_FILE = DATA_DIR / "sessions.json"


def _ensure_files() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not USERS_FILE.exists():
        USERS_FILE.write_text("{}", encoding="utf-8")
    if not SESSIONS_FILE.exists():
        SESSIONS_FILE.write_text("{}", encoding="utf-8")


def _load_json(path: Path) -> Dict:
    _ensure_files()
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_json(path: Path, data: Dict) -> None:
    _ensure_files()
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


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


def public_user(user: Dict) -> Dict:
    return {
        "id": user["id"],
        "email": user["email"],
        "name": user["name"],
        "created_at": user.get("created_at"),
    }


def register_user(email: str, password: str, name: str) -> Dict:
    norm_email = email.strip().lower()
    if not norm_email or "@" not in norm_email:
        raise ValueError("Please enter a valid email address.")
    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters.")
    clean_name = name.strip() or norm_email.split("@")[0]

    users = _load_json(USERS_FILE)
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
    users[user_id] = user
    _save_json(USERS_FILE, users)
    return user


def authenticate_user(email: str, password: str) -> Optional[Dict]:
    norm_email = email.strip().lower()
    users = _load_json(USERS_FILE)
    for user in users.values():
        if user.get("email") == norm_email:
            if verify_password(password, user.get("password_hash", "")):
                return user
            return None
    return None


def create_session(user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    sessions = _load_json(SESSIONS_FILE)
    sessions[token] = {
        "user_id": user_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _save_json(SESSIONS_FILE, sessions)
    return token


def revoke_session(token: str) -> None:
    sessions = _load_json(SESSIONS_FILE)
    if token in sessions:
        del sessions[token]
        _save_json(SESSIONS_FILE, sessions)


def get_user_by_token(token: Optional[str]) -> Optional[Dict]:
    if not token:
        return None
    sessions = _load_json(SESSIONS_FILE)
    sess = sessions.get(token)
    if not sess:
        return None
    users = _load_json(USERS_FILE)
    return users.get(sess["user_id"])
