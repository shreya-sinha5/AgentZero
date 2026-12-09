"""Authentication, password hashing, JWT sessions, and RBAC dependencies."""
import base64
import hashlib
import hmac
import os
import secrets
import time
import uuid
from typing import Any, Dict, Optional

import jwt
from cryptography.fernet import Fernet
from fastapi import Depends, HTTPException, Header, status

from .database import db

JWT_SECRET = os.environ.get("AGENTZERO_JWT_SECRET", "agentzero-dev-secret-change-in-prod")
ENCRYPTION_SECRET = os.environ.get("AGENTZERO_ENCRYPTION_KEY", "agentzero-dev-enc-key-change-in-prod")
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_SECONDS = 60 * 60 * 24 * 7  # 7 days

_FERNET_KEY = base64.urlsafe_b64encode(hashlib.sha256(ENCRYPTION_SECRET.encode("utf-8")).digest())
_fernet = Fernet(_FERNET_KEY)


def create_stream_token(user_id: str, org_id: str) -> str:
    now = time.time()
    payload = {"sub": user_id, "org_id": org_id, "scope": "sse", "iat": now, "exp": now + 60}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def encrypt_secret(plaintext: str) -> str:
    return _fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    return _fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, expected_hex = stored_hash.split("$", 1)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def create_access_token(user_id: str, email: str, org_id: str, role: str) -> str:
    now = time.time()
    payload = {
        "sub": user_id,
        "email": email,
        "org_id": org_id,
        "role": role,
        "iat": now,
        "exp": now + JWT_EXPIRY_SECONDS,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> Dict[str, Any]:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token")


def get_current_user(authorization: Optional[str] = Header(None)) -> Dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    with db.connection() as conn:
        user = conn.execute("SELECT id, email, name, is_verified, created_at FROM users WHERE id = ?", (payload["sub"],)).fetchone()
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
        membership = conn.execute(
            """
            SELECT m.org_id, m.role, o.name as org_name, o.slug as org_slug
            FROM organization_memberships m
            JOIN organizations o ON m.org_id = o.id
            WHERE m.user_id = ? AND m.org_id = ?
            """,
            (payload["sub"], payload["org_id"]),
        ).fetchone()
        if not membership:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Organization access revoked")
        return {
            "id": user["id"],
            "email": user["email"],
            "name": user["name"],
            "is_verified": bool(user["is_verified"]),
            "org_id": membership["org_id"],
            "org_name": membership["org_name"],
            "org_slug": membership["org_slug"],
            "role": membership["role"],
        }


def require_role(*allowed_roles: str):
    def _checker(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        if user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user['role']}' lacks permission. Required: {list(allowed_roles)}",
            )
        return user
    return _checker
