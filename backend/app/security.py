import hmac
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.config import get_settings

password_hash = PasswordHash.recommended()
TOKEN_TTL = timedelta(hours=8)


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    return password_hash.verify(password, stored_hash)


def create_access_token(email: str) -> str:
    secret = get_settings().jwt_secret
    if len(secret) < 32:
        raise RuntimeError("JWT_SECRET must be configured with at least 32 characters.")
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": email, "iat": now, "exp": now + TOKEN_TTL}, secret, algorithm="HS256")


def decode_access_token(token: str) -> str | None:
    secret = get_settings().jwt_secret
    if len(secret) < 32:
        return None
    try:
        payload = jwt.decode(token, secret, algorithms=["HS256"])
        subject = payload.get("sub")
        return subject if isinstance(subject, str) else None
    except jwt.InvalidTokenError:
        return None


def csrf_matches(cookie_value: str | None, header_value: str | None) -> bool:
    if not cookie_value or not header_value:
        return False
    return hmac.compare_digest(cookie_value, header_value)

