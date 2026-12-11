"""
Administrator Governance & Directory Router (`api/v1/admin.py`).

All endpoints enforce `require_roles("admin")`, run on pooled SQLAlchemy sessions
with single-query SQL joins/aggregations (zero N+1), and record tamper-evident
hash-chained audit logs on every administrative state change.
"""
import re
import uuid
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from core.audit import record_audit_event, verify_audit_chain
from core.dependencies import require_roles
from domain.models.attendance import AttendanceRecord, AttendanceSession, Class, Enrollment
from domain.models.audit import AuditLog
from domain.models.user import User
from infrastructure.database import get_db

router = APIRouter()
_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def _parse_uuid_or_400(raw: str, field_name: str = "id") -> uuid.UUID:
    try:
        return uuid.UUID(str(raw).strip())
    except Exception:
        raise HTTPException(status_code=400, detail=f"Invalid {field_name} format.")


class AdminUpdateUserRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., max_length=254)
    role: Literal["admin", "teacher", "student"]
    custom_id: Optional[str] = Field(None, max_length=64)
    is_active: Optional[bool] = None

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        clean = (v or "").strip().lower()
        if not clean or not _EMAIL_RE.match(clean):
            raise ValueError("Please provide a valid email address.")
        return clean


class AdminClassPayload(BaseModel):
    class_name: str = Field(..., min_length=2, max_length=140)
    join_code: str = Field(..., min_length=2, max_length=32)
    teacher_id: Optional[str] = None


# ── 1. Executive Dashboard Overview ──────────────────────────────────────────

@router.get("/overview")
def get_admin_overview(
    current_admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    role_counts = dict(db.query(User.role, func.count(User.id)).group_by(User.role).all())
    total_classes = db.query(func.count(Class.id)).scalar() or 0
    total_records = db.query(func.count(AttendanceRecord.id)).scalar() or 0

    recent_users = db.query(User).order_by(User.created_at.desc()).limit(5).all()
    recent_sess_rows = (
        db.query(AttendanceSession, Class.class_name)
        .join(Class, Class.id == AttendanceSession.class_id)
        .order_by(AttendanceSession.created_at.desc())
        .limit(5)
        .all()
    )

    return {
        "total_students": int(role_counts.get("student", 0)),
        "total_teachers": int(role_counts.get("teacher", 0)),
        "total_admins": int(role_counts.get("admin", 0)),
        "total_classes": int(total_classes),
        "total_records": int(total_records),
        "recent_users": [
            {
                "id": str(u.id),
                "name": u.name,
                "email": u.email,
                "role": u.role,
                "custom_id": u.custom_id,
                "is_active": u.is_active,
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in recent_users
        ],
        "recent_sessions": [
            {
                "id": str(s.id),
                "class_id": str(s.class_id),
                "date": str(s.date),
                "is_active": s.is_active,
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "classes": {"class_name": class_name},
            }
            for s, class_name in recent_sess_rows
        ],
    }


# ── 2. User Directory CRUD ───────────────────────────────────────────────────

@router.get("/users")
def list_users(
    role: Optional[str] = Query(None),
    current_admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    q = db.query(User)
    if role and role != "all":
        q = q.filter(User.role == role.strip().lower())
    users = q.order_by(User.created_at.desc()).all()
    return {
        "users": [
            {
                "id": str(u.id),
                "name": u.name,
                "email": u.email,
                "role": u.role,
                "custom_id": u.custom_id,
                "is_active": u.is_active,
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in users
        ]
    }


@router.get("/users/{user_id}")
def get_user_by_id(
    user_id: str,
    current_admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    uid = _parse_uuid_or_400(user_id, "user_id")
    user = db.query(User).filter(User.id == uid).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    return {
        "user": {
            "id": str(user.id),
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "custom_id": user.custom_id,
            "is_active": user.is_active,
            "created_at": user.created_at.isoformat() if user.created_at else None,
        }
    }


@router.patch("/users/{user_id}")
def update_user_by_id(
    user_id: str,
    payload: AdminUpdateUserRequest,
    current_admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    uid = _parse_uuid_or_400(user_id, "user_id")
    user = db.query(User).filter(User.id == uid).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    dup = db.query(User).filter(func.lower(User.email) == payload.email, User.id != uid).first()
    if dup:
        raise HTTPException(status_code=400, detail="Another account already uses this email address.")

    if uid == current_admin.id and payload.role != "admin":
        raise HTTPException(status_code=400, detail="You cannot demote your own active administrator account.")
    if uid == current_admin.id and payload.is_active is False:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own active administrator account.")

    old_role = user.role
    user.name = payload.name.strip()
    user.email = payload.email
    user.role = payload.role
    user.custom_id = payload.custom_id.strip() if payload.custom_id else None
    if payload.is_active is not None:
        user.is_active = payload.is_active

    record_audit_event(
        db,
        actor_id=current_admin.id,
        actor_role="admin",
        action="USER_UPDATED",
        resource_type="user",
        resource_id=user.id,
        outcome="SUCCESS",
        metadata={"previous_role": old_role, "new_role": user.role, "is_active": user.is_active},
    )
    db.commit()
    db.refresh(user)

    return {"message": "User updated successfully.", "id": str(user.id)}


@router.delete("/users/{user_id}")
def delete_user_by_id(
    user_id: str,
    current_admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    uid = _parse_uuid_or_400(user_id, "user_id")
    if uid == current_admin.id:
        raise HTTPException(status_code=400, detail="You cannot delete your own active administrator account.")

    user = db.query(User).filter(User.id == uid).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    deleted_meta = {"email": user.email, "role": user.role, "name": user.name}
    db.delete(user)
    record_audit_event(
        db,
        actor_id=current_admin.id,
        actor_role="admin",
        action="USER_DELETED",
        resource_type="user",
        resource_id=uid,
        outcome="SUCCESS",
        metadata=deleted_meta,
    )
    db.commit()
    return {"message": "User deleted successfully."}


# ── 3. Classrooms & Faculty Lead Assignment CRUD ─────────────────────────────

@router.get("/classes")
def list_admin_classes(
    current_admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    # Single aggregated student count query + outer join to teacher (zero N+1!)
    counts = dict(
        db.query(Enrollment.class_id, func.count(Enrollment.id))
        .filter(Enrollment.status == "active")
        .group_by(Enrollment.class_id)
        .all()
    )
    rows = (
        db.query(Class, User)
        .outerjoin(User, User.id == Class.teacher_id)
        .order_by(Class.created_at.desc())
        .all()
    )
    return {
        "classes": [
            {
                "id": str(c.id),
                "class_name": c.class_name,
                "join_code": c.join_code,
                "teacher_id": str(c.teacher_id) if c.teacher_id else None,
                "created_at": c.created_at.isoformat() if c.created_at else None,
                "studentCount": int(counts.get(c.id, 0)),
                "teacher": (
                    {
                        "id": str(t.id),
                        "name": t.name,
                        "email": t.email,
                        "custom_id": t.custom_id,
                    }
                    if t
                    else None
                ),
            }
            for c, t in rows
        ]
    }


@router.post("/classes", status_code=status.HTTP_201_CREATED)
def create_admin_class(
    payload: AdminClassPayload,
    current_admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    clean_code = payload.join_code.strip().upper()
    dup = db.query(Class).filter(func.upper(Class.join_code) == clean_code).first()
    if dup:
        raise HTTPException(status_code=400, detail="Join code is already in use by another classroom.")

    teacher_uuid: Optional[uuid.UUID] = None
    if payload.teacher_id:
        teacher_uuid = _parse_uuid_or_400(payload.teacher_id, "teacher_id")
        teacher = db.query(User).filter(User.id == teacher_uuid, User.role == "teacher").first()
        if not teacher:
            raise HTTPException(status_code=400, detail="Selected teacher account is invalid.")

    cls = Class(
        class_name=payload.class_name.strip(),
        join_code=clean_code,
        teacher_id=teacher_uuid,
    )
    db.add(cls)
    db.flush()

    record_audit_event(
        db,
        actor_id=current_admin.id,
        actor_role="admin",
        action="CLASS_CREATED",
        resource_type="class",
        resource_id=cls.id,
        outcome="SUCCESS",
        metadata={
            "class_name": cls.class_name,
            "join_code": cls.join_code,
            "teacher_id": str(teacher_uuid) if teacher_uuid else None,
        },
    )
    db.commit()
    db.refresh(cls)

    return {
        "id": str(cls.id),
        "class_name": cls.class_name,
        "join_code": cls.join_code,
        "teacher_id": str(cls.teacher_id) if cls.teacher_id else None,
    }


@router.get("/classes/{class_id}")
def get_admin_class(
    class_id: str,
    current_admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    cid = _parse_uuid_or_400(class_id, "class_id")
    cls = db.query(Class).filter(Class.id == cid).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Classroom not found.")

    teachers = db.query(User).filter(User.role == "teacher").order_by(User.name.asc()).all()
    return {
        "classroom": {
            "id": str(cls.id),
            "class_name": cls.class_name,
            "join_code": cls.join_code,
            "teacher_id": str(cls.teacher_id) if cls.teacher_id else None,
        },
        "teachers": [
            {"id": str(t.id), "name": t.name, "email": t.email, "custom_id": t.custom_id}
            for t in teachers
        ],
    }


@router.patch("/classes/{class_id}")
def update_admin_class(
    class_id: str,
    payload: AdminClassPayload,
    current_admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    cid = _parse_uuid_or_400(class_id, "class_id")
    cls = db.query(Class).filter(Class.id == cid).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Classroom not found.")

    clean_code = payload.join_code.strip().upper()
    dup = db.query(Class).filter(func.upper(Class.join_code) == clean_code, Class.id != cid).first()
    if dup:
        raise HTTPException(status_code=400, detail="Join code is already in use by another classroom.")

    teacher_uuid: Optional[uuid.UUID] = None
    if payload.teacher_id:
        teacher_uuid = _parse_uuid_or_400(payload.teacher_id, "teacher_id")
        teacher = db.query(User).filter(User.id == teacher_uuid, User.role == "teacher").first()
        if not teacher:
            raise HTTPException(status_code=400, detail="Selected teacher account is invalid.")

    cls.class_name = payload.class_name.strip()
    cls.join_code = clean_code
    cls.teacher_id = teacher_uuid

    record_audit_event(
        db,
        actor_id=current_admin.id,
        actor_role="admin",
        action="CLASS_UPDATED",
        resource_type="class",
        resource_id=cls.id,
        outcome="SUCCESS",
        metadata={
            "class_name": cls.class_name,
            "join_code": cls.join_code,
            "teacher_id": str(teacher_uuid) if teacher_uuid else None,
        },
    )
    db.commit()
    return {"message": "Classroom updated successfully."}


@router.delete("/classes/{class_id}")
def delete_admin_class(
    class_id: str,
    current_admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    cid = _parse_uuid_or_400(class_id, "class_id")
    cls = db.query(Class).filter(Class.id == cid).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Classroom not found.")

    meta = {"class_name": cls.class_name, "join_code": cls.join_code}
    db.delete(cls)
    record_audit_event(
        db,
        actor_id=current_admin.id,
        actor_role="admin",
        action="CLASS_DELETED",
        resource_type="class",
        resource_id=cid,
        outcome="SUCCESS",
        metadata=meta,
    )
    db.commit()
    return {"message": "Classroom deleted successfully."}


# ── 4. Global Attendance Records (Single SQL Join) ───────────────────────────

@router.get("/attendance")
def list_admin_attendance(
    limit: int = Query(200, ge=1, le=1000),
    current_admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    all_classes = db.query(Class).order_by(Class.class_name.asc()).all()
    rows = (
        db.query(AttendanceRecord, User, AttendanceSession, Class)
        .join(User, User.id == AttendanceRecord.student_id)
        .join(AttendanceSession, AttendanceSession.id == AttendanceRecord.session_id)
        .join(Class, Class.id == AttendanceSession.class_id)
        .order_by(AttendanceRecord.marked_at.desc())
        .limit(limit)
        .all()
    )
    return {
        "classes": [{"id": str(c.id), "class_name": c.class_name} for c in all_classes],
        "records": [
            {
                "id": str(rec.id),
                "session_id": str(sess.id),
                "student_id": str(stu.id),
                "studentName": stu.name,
                "roll": stu.custom_id or "N/A",
                "className": cls.class_name,
                "classId": str(cls.id),
                "method": rec.method,
                "date": str(sess.date),
                "marked_at": rec.marked_at.isoformat() if rec.marked_at else None,
                "override_reason": rec.override_reason,
            }
            for rec, stu, sess, cls in rows
        ],
    }


# ── 5. Real Hash-Chained Institutional Audit Logs ────────────────────────────

@router.get("/audit-logs")
def list_audit_logs(
    limit: int = Query(100, ge=1, le=500),
    current_admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    verification = verify_audit_chain(db, limit=1000)
    rows = (
        db.query(AuditLog, User.email)
        .outerjoin(User, User.id == AuditLog.actor_id)
        .order_by(AuditLog.id.desc())
        .limit(limit)
        .all()
    )
    return {
        "chain_valid": verification["valid"],
        "checked_count": verification["checked_count"],
        "broken_at_id": verification["broken_at_id"],
        "logs": [
            {
                "id": f"AUD-{log.id:06d}",
                "seq": log.id,
                "timestamp": log.created_at.isoformat() if log.created_at else None,
                "actor": actor_email or (str(log.actor_id) if log.actor_id else "SYSTEM"),
                "actor_role": log.actor_role,
                "action": log.action,
                "resource": f"{log.resource_type}:{log.resource_id or '—'}",
                "result": log.outcome,
                "prev_hash": log.prev_hash,
                "hash": f"SHA256:{log.entry_hash}",
                "metadata": {k: v for k, v in (log.metadata_ or {}).items() if k != "_ts"},
            }
            for log, actor_email in rows
        ],
    }
