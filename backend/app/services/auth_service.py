import base64
import hashlib
import hmac
import json
import os
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator

from app.config import get_settings
from app.db import get_connection, init_db


UserRole = Literal["associate", "manager", "delivery_manager", "admin"]
MANAGER_ROLES = ("manager", "delivery_manager", "admin")


class UserRecord(BaseModel):
    user_id: str
    name: str
    username: str
    email: str
    role: UserRole
    password_hash: str
    linked_associate_id: Optional[str] = None
    manager_id: Optional[str] = None
    created_at: str


class UserPublic(BaseModel):
    user_id: str
    name: str
    username: str
    email: str
    role: UserRole
    linked_associate_id: Optional[str] = None
    manager_id: Optional[str] = None


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    username: Optional[str] = Field(default=None, max_length=40)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    role: Literal["associate", "manager", "delivery_manager"] = "associate"
    manager_id: Optional[str] = None

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", cleaned):
            raise ValueError("Please enter a valid email address (e.g. name@company.com).")
        return cleaned

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        cleaned = v.strip().lower()
        if not re.match(r"^[a-z0-9_.-]{3,32}$", cleaned):
            raise ValueError("Username must be 3-32 characters (letters, numbers, _, ., -).")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must include at least one uppercase letter.")
        if not re.search(r"[a-z]", v):
            raise ValueError("Password must include at least one lowercase letter.")
        if not re.search(r"[0-9]", v):
            raise ValueError("Password must include at least one number.")
        return v


class LoginRequest(BaseModel):
    email: str
    password: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


_FAILED_ATTEMPTS: dict[str, dict] = {}
_bearer_scheme = HTTPBearer(auto_error=False)
MAX_FAILED_LOGINS = 5
LOCKOUT_SECONDS = 60


def hash_password(password: str, salt: Optional[str] = None) -> str:
    salt_hex = salt or os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 120_000)
    return f"{salt_hex}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, expected_hex = stored_hash.split("$", 1)
    except ValueError:
        return False
    candidate = hash_password(password, salt=salt_hex)
    return hmac.compare_digest(candidate, f"{salt_hex}${expected_hex}")


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(user: UserRecord) -> str:
    settings = get_settings()
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user.user_id,
        "email": user.email,
        "username": user.username,
        "name": user.name,
        "role": user.role,
        "linked_associate_id": user.linked_associate_id,
        "manager_id": user.manager_id,
        "iat": now,
        "exp": now + settings.token_expire_minutes * 60,
    }
    h_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(settings.auth_secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{h_b64}.{p_b64}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    parts = token.split(".")
    if len(parts) != 3:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token.")
    h_b64, p_b64, s_b64 = parts
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    expected_sig = hmac.new(settings.auth_secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    try:
        provided_sig = _b64url_decode(s_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            raise ValueError("Signature mismatch")
        payload = json.loads(_b64url_decode(p_b64).decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or tampered token.") from exc

    if int(payload.get("exp", 0)) <= int(time.time()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired. Please sign in again.")
    return payload


def has_registered_users() -> bool:
    init_db()
    conn = get_connection()
    try:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()
        return bool(row and row["cnt"] > 0)
    finally:
        conn.close()


def seed_demo_users() -> None:
    init_db()


def _row_to_user(row) -> UserRecord:
    return UserRecord(
        user_id=row["user_id"],
        name=row["name"],
        username=row["username"],
        email=row["email"],
        role=row["role"],
        password_hash=row["password_hash"],
        linked_associate_id=row["linked_associate_id"],
        manager_id=row["manager_id"] if "manager_id" in row.keys() else None,
        created_at=row["created_at"],
    )


def list_managers() -> list[UserPublic]:
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM users WHERE role IN ('manager', 'delivery_manager', 'admin') ORDER BY name ASC"
        ).fetchall()
        return [UserPublic(**_row_to_user(r).model_dump()) for r in rows]
    finally:
        conn.close()


def get_user_by_id(user_id: str) -> Optional[UserPublic]:
    init_db()
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        return UserPublic(**_row_to_user(row).model_dump()) if row else None
    finally:
        conn.close()


def get_user_by_associate_id(associate_id: str) -> Optional[UserPublic]:
    init_db()
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE linked_associate_id = ?", (associate_id,)).fetchone()
        return UserPublic(**_row_to_user(row).model_dump()) if row else None
    finally:
        conn.close()


def list_employees_for_manager(manager_id: str) -> list[UserPublic]:
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM users WHERE role = 'associate' AND manager_id = ? ORDER BY created_at DESC",
            (manager_id,),
        ).fetchall()
        return [UserPublic(**_row_to_user(r).model_dump()) for r in rows]
    finally:
        conn.close()


def list_associate_users() -> list[UserPublic]:
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM users WHERE role = 'associate' ORDER BY name ASC"
        ).fetchall()
        return [UserPublic(**_row_to_user(r).model_dump()) for r in rows]
    finally:
        conn.close()


def assign_employee_manager(user_id: str, manager_id: str) -> UserPublic:
    init_db()
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee user not found.")
        if row["role"] != "associate":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only Associate accounts can be assigned under a Manager.",
            )
        conn.execute("UPDATE users SET manager_id = ? WHERE user_id = ?", (manager_id, user_id))
        conn.commit()
        updated = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        return UserPublic(**_row_to_user(updated).model_dump())
    finally:
        conn.close()


def register_user(req: RegisterRequest) -> AuthResponse:
    init_db()
    email = req.email.strip().lower()
    base_username = req.username or re.sub(r"[^a-z0-9_.-]", "", email.split("@")[0])[:24] or f"user{uuid.uuid4().hex[:4]}"

    conn = get_connection()
    try:
        if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            raise HTTPException(status_code=409, detail="An account with this email already exists. Please sign in.")

        username = base_username
        if conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            if req.username:
                raise HTTPException(status_code=409, detail="That username is already taken. Please choose another.")
            username = f"{base_username}_{uuid.uuid4().hex[:4]}"

        assigned_manager_id: Optional[str] = None
        if req.role == "associate":
            if not req.manager_id or not req.manager_id.strip():
                raise HTTPException(
                    status_code=400,
                    detail="Every associate must belong to a manager. Please select a Manager (or create a Manager account first).",
                )
            mgr_row = conn.execute(
                "SELECT user_id FROM users WHERE user_id = ? AND role IN ('manager', 'delivery_manager', 'admin')",
                (req.manager_id.strip(),),
            ).fetchone()
            if not mgr_row:
                raise HTTPException(
                    status_code=400,
                    detail="Selected Manager was not found. Please pick a valid Manager.",
                )
            assigned_manager_id = mgr_row["user_id"]

        uid = f"usr-{uuid.uuid4().hex[:6]}"
        linked_profile_id = f"prof-{uid}"
        now_iso = datetime.now(timezone.utc).isoformat()
        normalized_role = "manager" if req.role == "delivery_manager" else req.role
        user = UserRecord(
            user_id=uid,
            name=req.name.strip(),
            username=username,
            email=email,
            role=normalized_role,
            password_hash=hash_password(req.password),
            linked_associate_id=linked_profile_id,
            manager_id=assigned_manager_id,
            created_at=now_iso,
        )
        conn.execute(
            """
            INSERT INTO users (user_id, name, username, email, role, password_hash, linked_associate_id, manager_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user.user_id,
                user.name,
                user.username,
                user.email,
                user.role,
                user.password_hash,
                user.linked_associate_id,
                user.manager_id,
                user.created_at,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    token = create_access_token(user)
    return AuthResponse(access_token=token, user=UserPublic(**user.model_dump()))


def authenticate_user(req: LoginRequest) -> AuthResponse:
    init_db()
    identifier = req.email.strip().lower()
    now = time.time()
    tracker = _FAILED_ATTEMPTS.get(identifier)
    if tracker and tracker.get("locked_until", 0) > now:
        remaining = int(tracker["locked_until"] - now)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed attempts. Please wait {remaining}s before trying again.",
        )

    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ? OR username = ?",
            (identifier, identifier),
        ).fetchone()
    finally:
        conn.close()

    user = _row_to_user(row) if row else None
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No account found for that email or username. Please switch to Sign Up to create your account first.",
        )

    if not verify_password(req.password, user.password_hash):
        count = (tracker["count"] if tracker else 0) + 1
        locked_until = now + LOCKOUT_SECONDS if count >= MAX_FAILED_LOGINS else 0
        _FAILED_ATTEMPTS[identifier] = {"count": 0 if locked_until else count, "locked_until": locked_until}
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect password. Please check your password and try again.")

    _FAILED_ATTEMPTS.pop(identifier, None)
    token = create_access_token(user)
    return AuthResponse(access_token=token, user=UserPublic(**user.model_dump()))


def list_all_users() -> list[UserPublic]:
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()
        return [UserPublic(**_row_to_user(r).model_dump()) for r in rows]
    finally:
        conn.close()


def update_user_profile_link(email: str, name: Optional[str] = None, linked_associate_id: Optional[str] = None) -> None:
    init_db()
    conn = get_connection()
    try:
        if name and linked_associate_id:
            conn.execute(
                "UPDATE users SET name = ?, linked_associate_id = ? WHERE email = ?",
                (name.strip(), linked_associate_id, email.lower()),
            )
        elif name:
            conn.execute("UPDATE users SET name = ? WHERE email = ?", (name.strip(), email.lower()))
        elif linked_associate_id:
            conn.execute(
                "UPDATE users SET linked_associate_id = ? WHERE email = ?",
                (linked_associate_id, email.lower()),
            )
        conn.commit()
    finally:
        conn.close()


def get_current_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> UserPublic:
    init_db()
    if not creds or not creds.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required. Please sign in.")
    payload = decode_access_token(creds.credentials)
    email = str(payload.get("email", "")).lower()

    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    finally:
        conn.close()

    if not row:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account session no longer exists. Please sign in again.")
    user = _row_to_user(row)
    return UserPublic(**user.model_dump())


def require_roles(*allowed_roles: UserRole):
    def _checker(user: UserPublic = Depends(get_current_user)) -> UserPublic:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not authorized for this action. Required: {', '.join(allowed_roles)}.",
            )
        return user

    return _checker
