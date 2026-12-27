import hashlib
import secrets
import json
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from .database import get_connection

security = HTTPBearer()

VALID_DIETS = {"veg", "jain", "eggetarian", "nonveg"}


def hash_password(password):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        b"twiggy_genie_salt",
        100000
    ).hex()


def create_token(user_id):
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)

    conn = get_connection()
    conn.execute(
        "INSERT INTO tokens (token, user_id, expires_at) VALUES (?, ?, ?)",
        (token, user_id, expires_at.isoformat())
    )
    conn.commit()
    conn.close()

    return token


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    token = credentials.credentials

    conn = get_connection()

    row = conn.execute("""
        SELECT users.id, users.name, users.email,
               profiles.diet, profiles.allergens,
               profiles.city, profiles.budget,
               profiles.address, tokens.expires_at
        FROM tokens
        JOIN users ON users.id = tokens.user_id
        JOIN profiles ON profiles.user_id = users.id
        WHERE tokens.token = ?
    """, (token,)).fetchone()

    conn.close()

    if not row:
        raise HTTPException(status_code=401, detail="Invalid token")

    expiry = datetime.fromisoformat(row["expires_at"])

    if datetime.now(timezone.utc) >= expiry:
        raise HTTPException(status_code=401, detail="Token expired")

    user = dict(row)
    user["allergens"] = json.loads(user["allergens"])

    return user