# Authentication module v1
"""Handles user login and session management."""

import hashlib
import hmac
import time

SECRET_KEY = "supersecret"

def hash_password(password: str, salt: str) -> str:
    """Hash a password with a salt using SHA-256."""
    combined = password + salt
    return hashlib.sha256(combined.encode()).hexdigest()

def verify_password(password: str, salt: str, hashed: str) -> bool:
    """Verify a password against its hash."""
    candidate = hash_password(password, salt)
    return hmac.compare_digest(candidate, hashed)

def generate_token(user_id: int, expires_in: int = 3600) -> str:
    """Generate a session token."""
    payload = f"{user_id}:{time.time() + expires_in}"
    signature = hmac.new(SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{signature}"

def validate_token(token: str) -> int | None:
    """Validate token and return user_id or None if invalid/expired."""
    try:
        payload, signature = token.rsplit(".", 1)
        expected = hmac.new(SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            return None
        user_id_str, expiry_str = payload.split(":")
        if float(expiry_str) < time.time():
            return None
        return int(user_id_str)
    except (ValueError, AttributeError):
        return None

def login(username: str, password: str, db) -> str | None:
    """Attempt login and return session token."""
    user = db.get_user(username)
    if user is None:
        return None
    if not verify_password(password, user["salt"], user["password_hash"]):
        return None
    return generate_token(user["id"])
