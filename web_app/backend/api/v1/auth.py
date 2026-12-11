import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional
from fastapi import APIRouter, Cookie, Depends, Form, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from core.audit import record_audit_event
from core.config import settings
from core.dependencies import get_current_user, require_roles, verify_csrf_protection
from core.rate_limit import get_client_ip, rate_limit
from core.security import (
    create_access_token,
    generate_opaque_token,
    get_password_hash,
    hash_token,
    validate_password_strength,
    verify_password,
)
from domain.models.auth import PasswordResetToken, UserSession
from domain.models.user import User
from infrastructure.database import get_db

logger = logging.getLogger("apni_kaksha.auth")
router = APIRouter()

REFRESH_COOKIE_NAME = "apni_refresh_token"
VALID_PORTALS = {"admin", "teacher", "student"}
PORTAL_DENIED_MSG = "Your account does not have permission to access this portal. Please use your assigned portal."


def _set_refresh_cookie(response: Response, raw_refresh_token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_refresh_token,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.effective_cookie_samesite,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path="/api/v1/auth",
        domain=settings.COOKIE_DOMAIN,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/api/v1/auth",
        domain=settings.COOKIE_DOMAIN,
        secure=settings.effective_cookie_secure,
        samesite=settings.effective_cookie_samesite,
    )


def _serialize_user(user: User) -> dict:
    return {
        "id": str(user.id),
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "custom_id": user.custom_id,
    }


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def _validate_email(value: str) -> str:
    clean = (value or "").strip().lower()
    if not clean or len(clean) > 254 or not _EMAIL_RE.match(clean):
        raise ValueError("Please provide a valid email address.")
    return clean


# ── Schemas ──────────────────────────────────────────────────────────────────

class StudentSignupRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., max_length=254)
    password: str = Field(..., min_length=8, max_length=72)
    role: Optional[str] = "student"
    custom_id: Optional[str] = Field(None, max_length=64)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)


class AdminCreateUserRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., max_length=254)
    password: str = Field(..., min_length=8, max_length=72)
    role: Literal["admin", "teacher", "student"]
    custom_id: Optional[str] = Field(None, max_length=64)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(..., min_length=8, max_length=72)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., max_length=254)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=16)
    new_password: str = Field(..., min_length=8, max_length=72)


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.post("/signup", status_code=status.HTTP_201_CREATED, dependencies=[Depends(rate_limit("signup", 10, 60))])
def student_signup(payload: StudentSignupRequest, db: Session = Depends(get_db)):
    """
    Public self-registration endpoint — strictly restricted to student accounts.
    Teacher and Admin accounts can only be created by an authenticated Administrator.
    """
    requested_role = (payload.role or "student").strip().lower()
    if requested_role != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Self-registration is restricted to student accounts. Faculty and Admin accounts must be created by an Administrator.",
        )

    pw_err = validate_password_strength(payload.password)
    if pw_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=pw_err)

    clean_email = payload.email.strip().lower()
    existing = db.query(User).filter(func.lower(User.email) == clean_email).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered.")

    new_user = User(
        name=payload.name.strip(),
        email=clean_email,
        hashed_password=get_password_hash(payload.password),
        role="student",  # Always authoritative, never client-controlled
        custom_id=payload.custom_id.strip() if payload.custom_id else None,
    )
    db.add(new_user)
    db.flush()
    record_audit_event(
        db,
        actor_id=new_user.id,
        actor_role="student",
        action="STUDENT_SELF_REGISTERED",
        resource_type="user",
        resource_id=new_user.id,
        outcome="SUCCESS",
        metadata={"email": new_user.email},
    )
    db.commit()
    db.refresh(new_user)

    return {"message": "Student account created successfully.", "user": _serialize_user(new_user)}


@router.post("/admin/create-user", status_code=status.HTTP_201_CREATED)
def admin_create_user(
    payload: AdminCreateUserRequest,
    current_admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """
    Admin-only endpoint to provision teacher, admin, or student accounts.
    """
    pw_err = validate_password_strength(payload.password)
    if pw_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=pw_err)

    clean_email = payload.email.strip().lower()
    existing = db.query(User).filter(func.lower(User.email) == clean_email).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered.")

    new_user = User(
        name=payload.name.strip(),
        email=clean_email,
        hashed_password=get_password_hash(payload.password),
        role=payload.role,
        custom_id=payload.custom_id.strip() if payload.custom_id else None,
    )
    db.add(new_user)
    db.flush()
    record_audit_event(
        db,
        actor_id=current_admin.id,
        actor_role="admin",
        action="USER_PROVISIONED",
        resource_type="user",
        resource_id=new_user.id,
        outcome="SUCCESS",
        metadata={"email": new_user.email, "role": new_user.role},
    )
    db.commit()
    db.refresh(new_user)

    logger.info("Admin %s provisioned user %s (role=%s)", current_admin.id, new_user.id, new_user.role)
    return {"message": "User created successfully.", "user": _serialize_user(new_user)}


@router.post("/login", dependencies=[Depends(rate_limit("login", 10, 60))])
def login_access_token(
    request: Request,
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    portal: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    """
    Centralized authentication service:
    1. Validates credentials against bcrypt hash in DB.
    2. Reads authoritative role from DB (never trusts client role).
    3. Enforces portal-role match if `portal` is specified (403 on mismatch).
    4. Creates an independent per-browser UserSession + HttpOnly refresh cookie.
    5. Issues a short-lived signed JWT access token.
    """
    clean_email = (form_data.username or "").strip().lower()
    user = db.query(User).filter(func.lower(User.email) == clean_email).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not getattr(user, "is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Please contact your administrator.",
        )

    if portal:
        clean_portal = portal.strip().lower()
        if clean_portal not in VALID_PORTALS:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid portal specified.")
        if user.role != clean_portal:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=PORTAL_DENIED_MSG)

    # Create independent server-tracked session for this browser/device
    raw_refresh = generate_opaque_token(32)
    now = datetime.now(timezone.utc)
    session_row = UserSession(
        user_id=user.id,
        refresh_token_hash=hash_token(raw_refresh),
        user_agent=(request.headers.get("user-agent") or "")[:512],
        ip_hash=hash_token(get_client_ip(request)),
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(session_row)
    db.commit()
    db.refresh(session_row)

    access_token = create_access_token(
        subject=user.id,
        role=user.role,
        session_id=session_row.id,
    )
    _set_refresh_cookie(response, raw_refresh)

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "role": user.role,
        "user": _serialize_user(user),
    }


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    """Returns the authoritative profile of the currently authenticated user."""
    return {"user": _serialize_user(current_user)}


@router.post(
    "/refresh",
    dependencies=[Depends(rate_limit("refresh", 30, 60)), Depends(verify_csrf_protection)],
)
def refresh_access_token(
    request: Request,
    response: Response,
    apni_refresh_token: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """
    Rotates the HttpOnly refresh cookie and issues a fresh short-lived access token.
    Supports independent multi-browser sessions; revoked sessions are rejected with 401.
    """
    if not apni_refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh session cookie missing. Please sign in again.",
        )

    token_hash = hash_token(apni_refresh_token)
    session_row = db.query(UserSession).filter(UserSession.refresh_token_hash == token_hash).first()
    now = datetime.now(timezone.utc)

    if not session_row or session_row.revoked_at is not None or _as_utc(session_row.expires_at) <= now:
        _clear_refresh_cookie(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or revoked. Please sign in again.",
        )

    user = db.query(User).filter(User.id == session_row.user_id).first()
    if not user or not getattr(user, "is_active", True):
        session_row.revoked_at = now
        db.commit()
        _clear_refresh_cookie(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or deactivated.",
        )

    # Rotate opaque refresh token on this session row (other browsers remain unaffected)
    new_raw_refresh = generate_opaque_token(32)
    session_row.refresh_token_hash = hash_token(new_raw_refresh)
    session_row.expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    db.commit()

    new_access_token = create_access_token(
        subject=user.id,
        role=user.role,
        session_id=session_row.id,
    )
    _set_refresh_cookie(response, new_raw_refresh)

    return {
        "access_token": new_access_token,
        "token_type": "bearer",
        "role": user.role,
        "user": _serialize_user(user),
    }


@router.post("/logout", dependencies=[Depends(verify_csrf_protection)])
def logout(
    response: Response,
    apni_refresh_token: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """
    Revokes ONLY the current browser's session and clears the HttpOnly refresh cookie.
    Other browsers signed into the same account remain active.
    """
    if apni_refresh_token:
        token_hash = hash_token(apni_refresh_token)
        session_row = db.query(UserSession).filter(UserSession.refresh_token_hash == token_hash).first()
        if session_row and session_row.revoked_at is None:
            session_row.revoked_at = datetime.now(timezone.utc)
            db.commit()

    _clear_refresh_cookie(response)
    return {"message": "Signed out successfully."}


@router.post("/logout-all")
def logout_all_devices(
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revokes all active sessions across every browser/device for the current user."""
    now = datetime.now(timezone.utc)
    db.query(UserSession).filter(
        UserSession.user_id == current_user.id,
        UserSession.revoked_at.is_(None),
    ).update({"revoked_at": now}, synchronize_session=False)
    db.commit()

    _clear_refresh_cookie(response)
    return {"message": "Signed out from all devices."}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Requires an authenticated session and verifies the current password."""
    if not verify_password(payload.old_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect.",
        )

    pw_err = validate_password_strength(payload.new_password)
    if pw_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=pw_err)

    current_user.hashed_password = get_password_hash(payload.new_password)
    db.commit()

    return {"message": "Password updated successfully."}


@router.post("/forgot-password", dependencies=[Depends(rate_limit("forgot_password", 5, 60))])
def forgot_password(
    payload: ForgotPasswordRequest,
    db: Session = Depends(get_db),
):
    """
    Generates a single-use, 15-minute hashed password reset token.
    NEVER returns the reset token in the HTTP response.
    """
    clean_email = payload.email.strip().lower()
    generic_msg = (
        "If this email is registered in our institutional directory, "
        "password recovery instructions have been initiated."
    )

    user = db.query(User).filter(func.lower(User.email) == clean_email).first()
    if not user:
        return {"message": generic_msg, "status": "processed"}

    raw_token = generate_opaque_token(32)
    now = datetime.now(timezone.utc)
    reset_row = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(minutes=15),
    )
    db.add(reset_row)
    db.commit()

    # In production, dispatch via SMTP/Resend. Never expose raw token in HTTP body.
    if not settings.is_production:
        logger.info("[DEV ONLY] Password reset initiated for %s (token hash stored).", clean_email)

    return {"message": generic_msg, "status": "processed"}


@router.post("/reset-password", dependencies=[Depends(rate_limit("reset_password", 5, 60))])
def reset_password(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    """
    Verifies a single-use, unexpired password reset token, updates the password,
    marks the token used, and revokes all active sessions for security.
    """
    pw_err = validate_password_strength(payload.new_password)
    if pw_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=pw_err)

    now = datetime.now(timezone.utc)
    token_hash = hash_token(payload.token.strip())
    reset_row = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == token_hash).first()

    if not reset_row or reset_row.used_at is not None or _as_utc(reset_row.expires_at) <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset token is invalid, expired, or has already been used.",
        )

    user = db.query(User).filter(User.id == reset_row.user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found.")

    user.hashed_password = get_password_hash(payload.new_password)
    reset_row.used_at = now

    # Revoke all existing sessions on password reset
    db.query(UserSession).filter(
        UserSession.user_id == user.id,
        UserSession.revoked_at.is_(None),
    ).update({"revoked_at": now}, synchronize_session=False)

    db.commit()

    return {
        "message": "Password successfully updated. You may now sign in with your new password.",
        "status": "success",
    }
