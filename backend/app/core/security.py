from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from .config import settings


# bcrypt solo usa los primeros 72 bytes; desde bcrypt 5 hashpw/checkpw lanzan ValueError
# si se pasan más (antes truncaban en silencio). Los schemas rechazan contraseñas más largas.
BCRYPT_MAX_BYTES = 72


def get_password_hash(p: str) -> str:
    raw = p.encode()
    if len(raw) > BCRYPT_MAX_BYTES:
        raise ValueError(f"La contraseña no puede superar {BCRYPT_MAX_BYTES} bytes")
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode()


def verify_password(p: str, hashed: str) -> bool:
    try:
        # Truncar reproduce lo que hacía bcrypt < 5 al crear hashes viejos.
        return bcrypt.checkpw(p.encode()[:BCRYPT_MAX_BYTES], hashed.encode())
    except ValueError:
        return False


def _token(data: dict, delta: timedelta, token_type: str) -> str:
    payload = {**data, "type": token_type,
               "exp": datetime.now(timezone.utc) + delta}
    return jwt.encode(payload, settings.security.jwt.secret_key,
                      algorithm=settings.security.jwt.algorithm)


def create_access_token(data: dict) -> str:
    return _token(data, timedelta(
        minutes=settings.security.jwt.access_token_expire_minutes), "access")


def create_refresh_token(data: dict) -> str:
    return _token(data, timedelta(
        days=settings.security.jwt.refresh_token_expire_days), "refresh")


def decode_token(token: str, expected_type: str = "access") -> dict | None:
    try:
        payload = jwt.decode(token, settings.security.jwt.secret_key,
                             algorithms=[settings.security.jwt.algorithm])
    except jwt.InvalidTokenError:
        return None
    if payload.get("type") != expected_type:
        return None
    return payload