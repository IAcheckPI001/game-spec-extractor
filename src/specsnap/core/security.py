"""Sinh và băm API key (ADR-002): key chỉ hiển thị một lần, DB lưu HMAC + prefix."""

import hashlib
import hmac
import secrets

PREFIX_LEN = 12  # "sk-live-AbCd"
TEMPLATE_SETTINGS_SCOPE = "templates:configure"
SCOPES = frozenset(
    {"extractions:write", "extractions:read", "reviews:write", "admin", TEMPLATE_SETTINGS_SCOPE}
)


def generate_api_key(env: str) -> tuple[str, str]:
    """Trả (key đầy đủ, prefix)."""
    if env not in ("live", "test"):
        raise ValueError("env phải là 'live' hoặc 'test'")
    key = f"sk-{env}-{secrets.token_urlsafe(32)}"
    return key, key[:PREFIX_LEN]


def hash_api_key(key: str, pepper: str) -> str:
    return hmac.new(pepper.encode(), key.encode(), hashlib.sha256).hexdigest()


def verify_api_key(key: str, stored_hash: str, pepper: str) -> bool:
    return hmac.compare_digest(hash_api_key(key, pepper), stored_hash)
