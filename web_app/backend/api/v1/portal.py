"""
Teacher & Student Scoped Portal Router (`api/v1/portal.py`).

Replaces all direct browser-to-Supabase `anon` queries across Faculty and Student
pages with strict server-side RBAC, teacher-classroom ownership (`teacher_id == current_user.id`),
and student self-isolation (`student_id == current_user.id`, zero client ID parameters).
"""
import random
import uuid
from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from core.audit import record_audit_event
from core.dependencies import require_roles
from domain.models.attendance import (
    AttendanceRecord,
    AttendanceSession,
    Class,
    Enrollment,
    StudentBiometric,
)
from domain.models.user import User
from infrastructure.database import get_db

router = APIRouter()


def _parse_uuid_or_400(raw: str, field_name: str = "id") -> uuid.UUID:
    try:
        return uuid.UUID(str(raw).strip())
    except Exception:
        raise HTTPException(status_code=400, detail=f"Invalid {field_name} format.")


def _get_authorized_class(db: Session, class_id: str, current_user: User) -> Class:
    cid = _parse_uuid_or_400(class_id, "class_id")
    cls = db.query(Class).filter(Class.id == cid).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Classroom not found.")
    if current_user.role == "teacher" and cls.teacher_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this classroom.",
        )
    return cls


def _generate_unique_join_code(db: Session) -> str:
    for _ in range(20):
        code = f"CS-{random.randint(100, 999)}"
        exists = db.query(Class.id).filter(func.upper(Class.join_code) == code).first()
        if not exists:
            return code
    return f"CS-{uuid.uuid4().hex[:6].upper()}"


# ── Schemas ──────────────────────────────────────────────────────────────────

class CreateTeacherClassRequest(BaseModel):
    class_name: str = Field(..., min_length=2, max_length=140)
    join_code: Optional[str] = Field(None, min_length=2, max_length=32)


class UpdateClassTitleRequest(BaseModel):
    class_name: str = Field(..., min_length=2, max_length=140)


class CreateSessionRequest(BaseModel):
    class_id: str
    date: Optional[str] = None


class UpdateSessionStatusRequest(BaseModel):
    is_active: bool


# ── Teacher Classroom & Roster Endpoints ─────────────────────────────────────

@router.get("/classes")
def list_teacher_classes(
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    q = db.query(Class)
    if current_user.role == "teacher":
        q = q.filter(Class.teacher_id == current_user.id)
    classes = q.order_by(Class.created_at.desc()).all()
    class_ids = [c.id for c in classes]

    counts = {}
    if class_ids:
        counts = dict(
            db.query(Enrollment.class_id, func.count(Enrollment.id))
            .filter(Enrollment.class_id.in_(class_ids), Enrollment.status == "active")
            .group_by(Enrollment.class_id)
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
            }
            for c in classes
        ]
    }


@router.post("/classes", status_code=status.HTTP_201_CREATED)
def create_teacher_class(
    payload: CreateTeacherClassRequest,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    if payload.join_code:
        clean_code = payload.join_code.strip().upper()
        dup = db.query(Class.id).filter(func.upper(Class.join_code) == clean_code).first()
        if dup:
            raise HTTPException(status_code=400, detail="Join code already in use.")
    else:
        clean_code = _generate_unique_join_code(db)

    cls = Class(
        class_name=payload.class_name.strip(),
        join_code=clean_code,
        teacher_id=current_user.id if current_user.role == "teacher" else None,
    )
    db.add(cls)
    db.flush()

    record_audit_event(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="CLASS_CREATED",
        resource_type="class",
        resource_id=cls.id,
        outcome="SUCCESS",
        metadata={"class_name": cls.class_name, "join_code": cls.join_code},
    )
    db.commit()
    db.refresh(cls)

    return {
        "id": str(cls.id),
        "class_name": cls.class_name,
        "join_code": cls.join_code,
        "teacher_id": str(cls.teacher_id) if cls.teacher_id else None,
        "created_at": cls.created_at.isoformat() if cls.created_at else None,
        "studentCount": 0,
    }


@router.get("/classes/{class_id}")
def get_teacher_class_details(
    class_id: str,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    cls = _get_authorized_class(db, class_id, current_user)

    student_rows = (
        db.query(Enrollment, User)
        .join(User, User.id == Enrollment.student_id)
        .filter(Enrollment.class_id == cls.id, Enrollment.status == "active")
        .order_by(User.name.asc())
        .all()
    )

    sessions = (
        db.query(AttendanceSession)
        .filter(AttendanceSession.class_id == cls.id)
        .order_by(AttendanceSession.created_at.desc())
        .all()
    )

    # Latest session records for dashboard/kiosk convenience
    latest_records = []
    if sessions:
        recs = (
            db.query(AttendanceRecord)
            .filter(AttendanceRecord.session_id == sessions[0].id)
            .all()
        )
        latest_records = [
            {
                "id": str(r.id),
                "student_id": str(r.student_id),
                "method": r.method,
                "marked_at": r.marked_at.isoformat() if r.marked_at else None,
            }
            for r in recs
        ]

    return {
        "classroom": {
            "id": str(cls.id),
            "class_name": cls.class_name,
            "join_code": cls.join_code,
            "teacher_id": str(cls.teacher_id) if cls.teacher_id else None,
            "created_at": cls.created_at.isoformat() if cls.created_at else None,
        },
        "students": [
            {
                "id": str(u.id),
                "enrollment_id": str(enr.id),
                "name": u.name,
                "email": u.email,
                "custom_id": u.custom_id,
                "enrolled_at": enr.enrolled_at.isoformat() if enr.enrolled_at else None,
            }
            for enr, u in student_rows
        ],
        "sessions": [
            {
                "id": str(s.id),
                "class_id": str(s.class_id),
                "date": str(s.date),
                "is_active": s.is_active,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in sessions
        ],
        "latest_session_records": latest_records,
    }


@router.patch("/classes/{class_id}")
def update_teacher_class_title(
    class_id: str,
    payload: UpdateClassTitleRequest,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    cls = _get_authorized_class(db, class_id, current_user)
    cls.class_name = payload.class_name.strip()
    record_audit_event(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="CLASS_UPDATED",
        resource_type="class",
        resource_id=cls.id,
        outcome="SUCCESS",
        metadata={"class_name": cls.class_name},
    )
    db.commit()
    return {"message": "Classroom title updated successfully.", "class_name": cls.class_name}


@router.get("/classes/{class_id}/students")
def list_class_students_with_biometrics(
    class_id: str,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    """
    Returns active students enrolled in `class_id` with biometric status badges
    derived from `student_biometrics` WITHOUT exposing raw embedding vectors.
    """
    cls = _get_authorized_class(db, class_id, current_user)
    rows = (
        db.query(Enrollment, User)
        .join(User, User.id == Enrollment.student_id)
        .filter(Enrollment.class_id == cls.id, Enrollment.status == "active")
        .order_by(User.name.asc())
        .all()
    )
    student_ids = [u.id for _, u in rows]
    bio_map: dict[uuid.UUID, set[str]] = {}
    if student_ids:
        bio_rows = (
            db.query(StudentBiometric.student_id, StudentBiometric.biometric_type)
            .filter(
                StudentBiometric.student_id.in_(student_ids),
                StudentBiometric.is_active.is_(True),
            )
            .all()
        )
        for sid, btype in bio_rows:
            bio_map.setdefault(sid, set()).add(btype)

    result = []
    for enr, u in rows:
        types = bio_map.get(u.id, set())
        has_face = "face" in types
        has_voice = "voice" in types
        if has_face and has_voice:
            bio_status = "both"
        elif has_face:
            bio_status = "face_only"
        elif has_voice:
            bio_status = "voice_only"
        else:
            bio_status = "none"

        result.append(
            {
                "id": str(enr.id),
                "studentId": str(u.id),
                "name": u.name,
                "email": u.email,
                "roll": u.custom_id or "N/A",
                "enrolledAt": enr.enrolled_at.isoformat() if enr.enrolled_at else None,
                "biometricStatus": bio_status,
            }
        )

    return {"students": result}


@router.delete("/enrollments/{enrollment_id}")
def drop_student_enrollment(
    enrollment_id: str,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    """
    Ends a student's active classroom membership (`status = 'dropped'`) while preserving
    historical attendance records for institutional compliance and auditability.
    """
    eid = _parse_uuid_or_400(enrollment_id, "enrollment_id")
    enr = db.query(Enrollment).filter(Enrollment.id == eid).first()
    if not enr:
        raise HTTPException(status_code=404, detail="Enrollment not found.")

    _get_authorized_class(db, str(enr.class_id), current_user)

    enr.status = "dropped"
    record_audit_event(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="ENROLLMENT_DROPPED",
        resource_type="enrollment",
        resource_id=enr.id,
        outcome="SUCCESS",
        metadata={"class_id": str(enr.class_id), "student_id": str(enr.student_id)},
    )
    db.commit()
    return {"message": "Student unenrolled; historical attendance records preserved."}


# ── Sessions Management Endpoints ────────────────────────────────────────────

@router.get("/sessions")
def list_sessions(
    class_id: Optional[str] = Query(None),
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    classes_q = db.query(Class)
    if current_user.role == "teacher":
        classes_q = classes_q.filter(Class.teacher_id == current_user.id)
    allowed_classes = {c.id: c for c in classes_q.all()}
    if not allowed_classes:
        return {"sessions": []}

    q = db.query(AttendanceSession).filter(AttendanceSession.class_id.in_(list(allowed_classes.keys())))
    if class_id:
        cid = _parse_uuid_or_400(class_id, "class_id")
        if cid not in allowed_classes:
            raise HTTPException(status_code=403, detail="You do not have access to this classroom.")
        q = q.filter(AttendanceSession.class_id == cid)

    sessions = q.order_by(AttendanceSession.created_at.desc()).all()
    sess_ids = [s.id for s in sessions]

    present_counts = {}
    if sess_ids:
        present_counts = dict(
            db.query(AttendanceRecord.session_id, func.count(AttendanceRecord.id))
            .filter(AttendanceRecord.session_id.in_(sess_ids))
            .group_by(AttendanceRecord.session_id)
            .all()
        )

    return {
        "sessions": [
            {
                "id": str(s.id),
                "class_id": str(s.class_id),
                "date": str(s.date),
                "is_active": s.is_active,
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "className": allowed_classes[s.class_id].class_name,
                "joinCode": allowed_classes[s.class_id].join_code,
                "presentCount": int(present_counts.get(s.id, 0)),
            }
            for s in sessions
        ]
    }


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def create_session(
    payload: CreateSessionRequest,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    cls = _get_authorized_class(db, payload.class_id, current_user)
    target_date = date.today()
    if payload.date:
        try:
            target_date = datetime.strptime(payload.date.strip(), "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format; expected YYYY-MM-DD.")

    sess = AttendanceSession(
        class_id=cls.id,
        date=target_date,
        is_active=True,
    )
    db.add(sess)
    db.flush()

    record_audit_event(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="SESSION_CREATED",
        resource_type="attendance_session",
        resource_id=sess.id,
        outcome="SUCCESS",
        metadata={"class_id": str(cls.id), "date": str(target_date)},
    )
    db.commit()
    db.refresh(sess)

    return {
        "id": str(sess.id),
        "class_id": str(sess.class_id),
        "date": str(sess.date),
        "is_active": sess.is_active,
        "created_at": sess.created_at.isoformat() if sess.created_at else None,
    }


@router.get("/sessions/{session_id}")
def get_session_details(
    session_id: str,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    sid = _parse_uuid_or_400(session_id, "session_id")
    sess = db.query(AttendanceSession).filter(AttendanceSession.id == sid).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found.")

    cls = _get_authorized_class(db, str(sess.class_id), current_user)

    enrolled_users = (
        db.query(User)
        .join(Enrollment, Enrollment.student_id == User.id)
        .filter(Enrollment.class_id == cls.id, Enrollment.status == "active")
        .order_by(User.name.asc())
        .all()
    )
    records = db.query(AttendanceRecord).filter(AttendanceRecord.session_id == sess.id).all()

    return {
        "session": {
            "id": str(sess.id),
            "class_id": str(sess.class_id),
            "date": str(sess.date),
            "is_active": sess.is_active,
            "created_at": sess.created_at.isoformat() if sess.created_at else None,
        },
        "className": cls.class_name,
        "enrolledStudents": [
            {"id": str(u.id), "name": u.name, "email": u.email, "custom_id": u.custom_id}
            for u in enrolled_users
        ],
        "records": [
            {
                "id": str(r.id),
                "student_id": str(r.student_id),
                "method": r.method,
                "marked_at": r.marked_at.isoformat() if r.marked_at else None,
                "override_reason": r.override_reason,
            }
            for r in records
        ],
    }


@router.patch("/sessions/{session_id}/status")
def update_session_status(
    session_id: str,
    payload: UpdateSessionStatusRequest,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    sid = _parse_uuid_or_400(session_id, "session_id")
    sess = db.query(AttendanceSession).filter(AttendanceSession.id == sid).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found.")

    _get_authorized_class(db, str(sess.class_id), current_user)

    sess.is_active = payload.is_active
    record_audit_event(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="SESSION_REOPENED" if payload.is_active else "SESSION_CLOSED",
        resource_type="attendance_session",
        resource_id=sess.id,
        outcome="SUCCESS",
        metadata={"class_id": str(sess.class_id), "is_active": sess.is_active},
    )
    db.commit()
    return {"id": str(sess.id), "is_active": sess.is_active}


# ── Teacher Analytics & Reports Summary ──────────────────────────────────────

@router.get("/reports")
def get_teacher_reports(
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    classes_q = db.query(Class)
    if current_user.role == "teacher":
        classes_q = classes_q.filter(Class.teacher_id == current_user.id)
    classes = classes_q.order_by(Class.created_at.desc()).all()
    if not classes:
        return {
            "stats": {"avgAttendance": 0, "totalRecords": 0, "activeClasses": 0, "eligibleCount": 0},
            "classes": [],
        }

    class_ids = [c.id for c in classes]
    student_counts = dict(
        db.query(Enrollment.class_id, func.count(Enrollment.id))
        .filter(Enrollment.class_id.in_(class_ids), Enrollment.status == "active")
        .group_by(Enrollment.class_id)
        .all()
    )
    session_counts = dict(
        db.query(AttendanceSession.class_id, func.count(AttendanceSession.id))
        .filter(AttendanceSession.class_id.in_(class_ids))
        .group_by(AttendanceSession.class_id)
        .all()
    )
    checkin_counts = dict(
        db.query(AttendanceSession.class_id, func.count(AttendanceRecord.id))
        .join(AttendanceRecord, AttendanceRecord.session_id == AttendanceSession.id)
        .filter(AttendanceSession.class_id.in_(class_ids))
        .group_by(AttendanceSession.class_id)
        .all()
    )

    summaries = []
    total_records = 0
    for c in classes:
        s_cnt = int(student_counts.get(c.id, 0))
        sess_cnt = int(session_counts.get(c.id, 0))
        chk_cnt = int(checkin_counts.get(c.id, 0))
        total_records += chk_cnt
        potential = s_cnt * sess_cnt
        rate = min(100, round((chk_cnt / potential) * 100)) if potential > 0 else 0
        summaries.append(
            {
                "id": str(c.id),
                "class_name": c.class_name,
                "studentCount": s_cnt,
                "sessionCount": sess_cnt,
                "attendanceRate": rate,
            }
        )

    avg_att = round(sum(item["attendanceRate"] for item in summaries) / len(summaries)) if summaries else 0
    eligible = sum(1 for item in summaries if item["attendanceRate"] >= 75)

    return {
        "stats": {
            "avgAttendance": avg_att,
            "totalRecords": total_records,
            "activeClasses": len(classes),
            "eligibleCount": eligible,
        },
        "classes": summaries,
    }


# ── Student Self-Scoped Endpoints (Zero IDOR — Bound to JWT Subject) ─────────

@router.get("/student/overview")
def get_student_overview(
    current_student: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    enrolled_rows = (
        db.query(Enrollment, Class)
        .join(Class, Class.id == Enrollment.class_id)
        .filter(Enrollment.student_id == current_student.id, Enrollment.status == "active")
        .order_by(Enrollment.enrolled_at.desc())
        .all()
    )
    classes = [
        {"id": str(c.id), "class_name": c.class_name, "join_code": c.join_code}
        for _, c in enrolled_rows
    ]
    class_uuids = [c.id for _, c in enrolled_rows]

    rec_rows = (
        db.query(AttendanceRecord, AttendanceSession, Class)
        .join(AttendanceSession, AttendanceSession.id == AttendanceRecord.session_id)
        .join(Class, Class.id == AttendanceSession.class_id)
        .filter(AttendanceRecord.student_id == current_student.id)
        .order_by(AttendanceRecord.marked_at.desc())
        .all()
    )

    total_sessions = 0
    if class_uuids:
        total_sessions = (
            db.query(func.count(AttendanceSession.id))
            .filter(AttendanceSession.class_id.in_(class_uuids))
            .scalar()
            or 0
        )

    present_sessions = len(rec_rows)
    pct = min(100, round((present_sessions / total_sessions) * 100)) if total_sessions > 0 else 0

    return {
        "profile": {
            "id": str(current_student.id),
            "name": current_student.name,
            "email": current_student.email,
            "custom_id": current_student.custom_id or "N/A",
        },
        "enrolled_classes": classes,
        "total_sessions": int(total_sessions),
        "present_sessions": present_sessions,
        "attendance_percentage": pct,
        "attendance_records": [
            {
                "id": str(r.id),
                "method": r.method,
                "marked_at": r.marked_at.isoformat() if r.marked_at else None,
                "attendance_sessions": {
                    "id": str(s.id),
                    "class_id": str(c.id),
                    "date": str(s.date),
                    "classes": {"class_name": c.class_name},
                },
            }
            for r, s, c in rec_rows
        ],
    }


@router.get("/student/classes")
def get_student_classes(
    current_student: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Enrollment, Class)
        .join(Class, Class.id == Enrollment.class_id)
        .filter(Enrollment.student_id == current_student.id, Enrollment.status == "active")
        .order_by(Enrollment.enrolled_at.desc())
        .all()
    )
    return {
        "classes": [
            {
                "id": str(c.id),
                "enrollmentId": str(e.id),
                "className": c.class_name,
                "joinCode": c.join_code,
                "enrolledAt": e.enrolled_at.isoformat() if e.enrolled_at else None,
            }
            for e, c in rows
        ]
    }


@router.get("/student/attendance")
def get_student_attendance(
    current_student: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    class_rows = (
        db.query(Class)
        .join(Enrollment, Enrollment.class_id == Class.id)
        .filter(Enrollment.student_id == current_student.id, Enrollment.status == "active")
        .all()
    )
    rec_rows = (
        db.query(AttendanceRecord, AttendanceSession, Class)
        .join(AttendanceSession, AttendanceSession.id == AttendanceRecord.session_id)
        .join(Class, Class.id == AttendanceSession.class_id)
        .filter(AttendanceRecord.student_id == current_student.id)
        .order_by(AttendanceRecord.marked_at.desc())
        .all()
    )
    return {
        "classes": [{"id": str(c.id), "class_name": c.class_name} for c in class_rows],
        "records": [
            {
                "id": str(r.id),
                "method": r.method,
                "markedAt": r.marked_at.isoformat() if r.marked_at else None,
                "classId": str(c.id),
                "className": c.class_name,
                "date": str(s.date),
            }
            for r, s, c in rec_rows
        ],
    }
