"""Authentication and Organization management API routes."""
import re
import time
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from ..auth import create_access_token, get_current_user, hash_password, verify_password
from ..database import db

router = APIRouter(prefix="/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    email: str
    name: str
    password: str = Field(min_length=6)
    organization_name: Optional[str] = None


class LoginRequest(BaseModel):
    email: str
    password: str


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return f"{slug or 'org'}-{uuid.uuid4().hex[:6]}"


@router.post("/register")
def register(body: RegisterRequest):
    email = body.email.strip().lower()
    now = time.time()
    user_id = f"usr_{uuid.uuid4().hex[:12]}"
    org_id = f"org_{uuid.uuid4().hex[:12]}"
    org_name = (body.organization_name or f"{body.name}'s Workspace").strip()
    org_slug = _slugify(org_name)
    pw_hash = hash_password(body.password)

    with db.connection() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

        conn.execute(
            "INSERT INTO users (id, email, name, password_hash, is_verified, created_at) VALUES (?, ?, ?, ?, 1, ?)",
            (user_id, email, body.name.strip(), pw_hash, now),
        )
        conn.execute(
            "INSERT INTO organizations (id, name, slug, created_at) VALUES (?, ?, ?, ?)",
            (org_id, org_name, org_slug, now),
        )
        conn.execute(
            "INSERT INTO organization_memberships (id, org_id, user_id, role, created_at) VALUES (?, ?, ?, 'Owner', ?)",
            (f"mem_{uuid.uuid4().hex[:12]}", org_id, user_id, now),
        )

    db.record_audit(actor=email, action="user.register", target=org_id, org_id=org_id)
    token = create_access_token(user_id=user_id, email=email, org_id=org_id, role="Owner")
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user_id,
            "email": email,
            "name": body.name.strip(),
            "org_id": org_id,
            "org_name": org_name,
            "org_slug": org_slug,
            "role": "Owner",
        },
    }


@router.post("/login")
def login(body: LoginRequest):
    email = body.email.strip().lower()
    with db.connection() as conn:
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user or not verify_password(body.password, user["password_hash"]):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

        membership = conn.execute(
            """
            SELECT m.org_id, m.role, o.name as org_name, o.slug as org_slug
            FROM organization_memberships m
            JOIN organizations o ON m.org_id = o.id
            WHERE m.user_id = ?
            ORDER BY m.created_at ASC LIMIT 1
            """,
            (user["id"],),
        ).fetchone()
        if not membership:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No organization membership found")

    db.record_audit(actor=email, action="user.login", target=membership["org_id"], org_id=membership["org_id"])
    token = create_access_token(
        user_id=user["id"], email=email, org_id=membership["org_id"], role=membership["role"]
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "email": email,
            "name": user["name"],
            "org_id": membership["org_id"],
            "org_name": membership["org_name"],
            "org_slug": membership["org_slug"],
            "role": membership["role"],
        },
    }


@router.post("/logout")
def logout(user: dict = Depends(get_current_user)):
    db.record_audit(actor=user["email"], action="user.logout", target=user["org_id"], org_id=user["org_id"])
    return {"status": "logged_out"}


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {"user": user}
