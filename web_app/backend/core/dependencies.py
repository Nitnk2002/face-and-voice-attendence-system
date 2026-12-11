import uuid
from typing import Callable, Optional
from urllib.parse import urlparse
from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session
from core.config import settings
from core.security import decode_access_token
from domain.models.user import User
from domain.models.auth import UserSession
from infrastructure.database import get_db


def _extract_origin_from_referer(referer: Optional[str]) -> Optional[str]:
    if not referer:
        return None
    try:
        parsed = urlparse(referer)
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
    except Exception:
        return None
    return None


def verify_csrf_protection(request: Request) -> None:
    """
    CSRF defense for endpoints relying on HttpOnly cookies (/refresh, /logout):
    1. Requires custom header `X-Requested-With: XMLHttpRequest` (cannot be sent
       cross-origin by HTML forms or simple requests without passing CORS preflight).
    2. Validates `Origin` (or fallback `Referer`) against `settings.allowed_origins_list`
       whenever present (and strictly requires a trusted Origin in production).
    """
    xrw = (request.headers.get("x-requested-with") or "").strip().lower()
    if xrw != "xmlhttprequest":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed: missing required X-Requested-With header.",
        )

    origin = (request.headers.get("origin") or "").strip().rstrip("/")
    if not origin:
        origin = _extract_origin_from_referer(request.headers.get("referer")) or ""

    if origin:
        if origin not in settings.allowed_origins_list:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF validation failed: untrusted request origin.",
            )
    elif settings.is_production:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed: Origin header required in production.",
        )


def _extract_bearer_token(authorization: Optional[str]) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        return token or None
    return None


def _parse_uuid(value: str) -> Optional[uuid.UUID]:
    try:
        return uuid.UUID(str(value))
    except Exception:
        return None


def get_current_user(
    request: Request,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
) -> User:
    """
    Strict authentication dependency:
    1. Extracts and validates signed JWT access token.
    2. Verifies server-tracked session (sid) has not been revoked if present.
    3. Loads the authoritative User record (and role) directly from the database.
    """
    token = _extract_bearer_token(authorization)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_uuid = _parse_uuid(payload["sub"])
    if not user_uuid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject.",
        )

    # Check session revocation if token is bound to a server session
    sid = payload.get("sid")
    if sid:
        sid_uuid = _parse_uuid(sid)
        if not sid_uuid:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session identifier.")
        session_row = db.query(UserSession).filter(UserSession.id == sid_uuid).first()
        if not session_row or session_row.revoked_at is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session has been revoked. Please sign in again.",
            )

    user = db.query(User).filter(User.id == user_uuid).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
        )
    if not getattr(user, "is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Please contact your administrator.",
        )

    return user


def get_optional_user(
    request: Request,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Returns authenticated User if a valid Bearer token is present, else None."""
    token = _extract_bearer_token(authorization)
    if not token:
        return None
    try:
        return get_current_user(request=request, authorization=authorization, db=db)
    except HTTPException:
        return None


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """
    Authoritative server-side RBAC dependency.
    Always validates against the database user's role, never client claims.
    """
    allowed = set(allowed_roles)

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return current_user

    return _checker
