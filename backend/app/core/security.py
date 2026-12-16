"""Opaque token generation and keyed hashing. Raw tokens are never stored or logged."""

from __future__ import annotations

import hashlib
import hmac
import secrets

from app.core.config import get_settings

SESSION_COOKIE = "safesite_session"
CSRF_COOKIE = "safesite_csrf"
CSRF_HEADER = "x-csrf-token"
NEW_SESSION_HEADER = "x-requested-with"
NEW_SESSION_HEADER_VALUE = "SafeSite"


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str, purpose: str = "session") -> str:
    key = get_settings().session_secret.encode()
    return hmac.new(key, f"{purpose}:{token}".encode(), hashlib.sha256).hexdigest()


def tokens_match(raw: str, stored_hash: str, purpose: str) -> bool:
    return hmac.compare_digest(hash_token(raw, purpose), stored_hash)


def hash_client(ip: str) -> str:
    """Rate-limit key for a client address that avoids storing the raw IP."""
    return hash_token(ip, "client")[:32]
