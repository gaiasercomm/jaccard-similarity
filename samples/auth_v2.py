# Authentication module v2 — refactored for microservice
"""User authentication with JWT-like tokens."""

import hashlib
import hmac
import time
import logging

SECRET_KEY = "new_secret_key_v2"
logger = logging.getLogger(__name__)

def hash_password(password: str, salt: str) -> str:
    # Use SHA-256 to hash password + salt
    combined = password + salt
    return hashlib.sha256(combined.encode()).hexdigest()

def verify_password(password: str, salt: str, hashed: str) -> bool:
    # Constant-time comparison to prevent timing attacks
    candidate = hash_password(password, salt)
    return hmac.compare_digest(candidate, hashed)

def generate_token(user_id: int, expires_in: int = 7200) -> str:
    # Build payload and sign with HMAC-SHA256
    payload = f"{user_id}:{time.time() + expires_in}"
    signature = hmac.new(SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{signature}"

def validate_token(token: str) -> int | None:
    try:
        payload, signature = token.rsplit(".", 1)
        expected = hmac.new(SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            logger.warning("Token signature mismatch")
            return None
        user_id_str, expiry_str = payload.split(":")
        if float(expiry_str) < time.time():
            logger.info("Token expired for user %s", user_id_str)
            return None
        return int(user_id_str)
    except (ValueError, AttributeError) as exc:
        logger.error("Token parse error: %s", exc)
        return None

def login(username: str, password: str, db) -> str | None:
    """Attempt login; return token or None."""
    user = db.get_user(username)
    if user is None:
        logger.warning("Login attempt for unknown user: %s", username)
        return None
    if not verify_password(password, user["salt"], user["password_hash"]):
        logger.warning("Bad password for user: %s", username)
        return None
    token = generate_token(user["id"])
    logger.info("User %s logged in", username)
    return token
