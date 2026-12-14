import hashlib
import hmac
import secrets
import time
from collections.abc import MutableMapping
from typing import Any

from app.core.config import get_settings

TOKEN_MAX_AGE = 60 * 60
ANONYMOUS_NONCE_KEY = "_csrf_pre_auth_nonce"


def _anonymous_identity(session: MutableMapping[str, Any] | None, *, create: bool) -> str | None:
    if session is None:
        return None
    nonce = session.get(ANONYMOUS_NONCE_KEY)
    if not isinstance(nonce, str) or not nonce:
        if not create:
            return None
        nonce = secrets.token_urlsafe(32)
        session[ANONYMOUS_NONCE_KEY] = nonce
    return f"anon:{nonce}"


def make_token(action: str, user_id: int | None, session: MutableMapping[str, Any] | None = None) -> str:
    issued = str(int(time.time()))
    identity = str(user_id) if user_id is not None else _anonymous_identity(session, create=True)
    if identity is None:
        raise ValueError("An anonymous session is required to create a CSRF token")
    payload = f"{action}:{identity}:{issued}"
    signature = hmac.new(get_settings().secret_key.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{issued}.{signature}"


def verify_token(
    token: str,
    action: str,
    user_id: int | None,
    session: MutableMapping[str, Any] | None = None,
) -> bool:
    try:
        issued, signature = token.split(".", 1)
        timestamp = int(issued)
    except (ValueError, AttributeError):
        return False
    now = int(time.time())
    if timestamp > now or now - timestamp > TOKEN_MAX_AGE:
        return False
    identity = str(user_id) if user_id is not None else _anonymous_identity(session, create=False)
    if identity is None:
        return False
    payload = f"{action}:{identity}:{issued}"
    expected = hmac.new(get_settings().secret_key.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)
