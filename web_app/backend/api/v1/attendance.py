import json
import logging
import uuid
from datetime import date, datetime, timezone
from typing import Optional

import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.anti_spoofing import detect_face_spoof, detect_voice_spoof
from core.audit import record_audit_event
from core.config import settings
from core.dependencies import require_roles
from core.face_utils import extract_face_info, find_best_face_match
from core.voice_utils import encode_voice_from_bytes
from domain.models.attendance import (
    AttendanceRecord,
    AttendanceSession,
    Class,
    Enrollment,
    StudentBiometric,
)
from domain.models.user import User
from infrastructure.database import get_db

logger = logging.getLogger("apni_kaksha.attendance")
router = APIRouter()


def _parse_uuid_or_400(raw: str, field_name: str = "identifier") -> uuid.UUID:
    try:
        return uuid.UUID(str(raw).strip())
    except Exception:
        raise HTTPException(status_code=400, detail=f"Invalid {field_name} format.")


def _assert_classroom_access(classroom: Class, current_user: User) -> None:
    if current_user.role == "admin":
        return
    if not classroom.teacher_id or classroom.teacher_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access or modify attendance for this classroom.",
        )


def _resolve_open_session(
    db: Session,
    *,
    class_uuid: uuid.UUID,
    session_id: Optional[str],
    current_user: User,
    allow_admin_closed_override: bool = False,
    override_reason: Optional[str] = None,
) -> AttendanceSession:
    """
    Resolves the target attendance session and strictly enforces:
    1. Session belongs to `class_uuid`.
    2. Closed sessions (`is_active == False`) reject new attendance with 409 Conflict
       (unless overridden by an Admin providing an explicit override_reason).
    """
    if session_id:
        sess_uuid = _parse_uuid_or_400(session_id, "session_id")
        sess = db.query(AttendanceSession).filter(AttendanceSession.id == sess_uuid).first()
        if not sess:
            raise HTTPException(status_code=404, detail="Attendance session not found.")
        if sess.class_id != class_uuid:
            raise HTTPException(
                status_code=400,
                detail="Security Violation: Attendance session does not belong to the requested classroom.",
            )
        if not sess.is_active:
            if allow_admin_closed_override and current_user.role == "admin" and (override_reason or "").strip():
                return sess
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This attendance session is closed and no longer accepts new check-ins.",
            )
        return sess

    active_sess = (
        db.query(AttendanceSession)
        .filter(AttendanceSession.class_id == class_uuid, AttendanceSession.is_active.is_(True))
        .order_by(AttendanceSession.created_at.desc())
        .first()
    )
    if active_sess:
        return active_sess

    new_sess = AttendanceSession(
        class_id=class_uuid,
        date=date.today(),
        is_active=True,
    )
    db.add(new_sess)
    db.flush()
    return new_sess


def _upsert_attendance_record(
    db: Session,
    *,
    session_uuid: uuid.UUID,
    student_uuid: uuid.UUID,
    method: str,
    marked_by: Optional[uuid.UUID] = None,
    override_reason: Optional[str] = None,
) -> AttendanceRecord:
    """
    Dialect-agnostic, race-safe idempotent attendance upsert on `(session_id, student_id)`.
    Raises on real database failure so callers NEVER falsely report success.
    """
    existing = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.session_id == session_uuid,
            AttendanceRecord.student_id == student_uuid,
        )
        .first()
    )
    if existing:
        if method == "manual" and override_reason:
            existing.override_reason = override_reason
            existing.marked_by = marked_by
        db.flush()
        return existing

    try:
        with db.begin_nested():
            rec = AttendanceRecord(
                session_id=session_uuid,
                student_id=student_uuid,
                method=method,
                marked_by=marked_by,
                override_reason=override_reason,
                marked_at=datetime.now(timezone.utc),
            )
            db.add(rec)
            db.flush()
            return rec
    except IntegrityError:
        # Concurrent request inserted the same (session_id, student_id) between SELECT and INSERT
        winner = (
            db.query(AttendanceRecord)
            .filter(
                AttendanceRecord.session_id == session_uuid,
                AttendanceRecord.student_id == student_uuid,
            )
            .first()
        )
        if not winner:
            raise
        return winner


# ── Manual Attendance Endpoint ───────────────────────────────────────────────

class AttendanceCreate(BaseModel):
    class_id: str
    student_id: str
    status: str = "Present"
    notes: Optional[str] = Field(None, max_length=500)
    override_reason: Optional[str] = Field(None, max_length=500)
    session_id: Optional[str] = None


@router.post("/")
def mark_manual_attendance(
    data: AttendanceCreate,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    """
    Marks manual attendance inside an atomic SQLAlchemy transaction with:
    - Classroom ownership verification
    - Active classroom membership verification
    - Closed-session protection (409 unless Admin provides override_reason)
    - Immutable hash-chained audit logging
    """
    class_uuid = _parse_uuid_or_400(data.class_id, "class_id")
    student_uuid = _parse_uuid_or_400(data.student_id, "student_id")
    reason = (data.override_reason or data.notes or "Instructor manual verification").strip()

    classroom = db.query(Class).filter(Class.id == class_uuid).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found.")
    _assert_classroom_access(classroom, current_user)

    enrollment = (
        db.query(Enrollment)
        .filter(
            Enrollment.class_id == class_uuid,
            Enrollment.student_id == student_uuid,
            Enrollment.status == "active",
        )
        .first()
    )
    if not enrollment:
        raise HTTPException(status_code=400, detail="Student is not an active member of this classroom.")

    sess = _resolve_open_session(
        db,
        class_uuid=class_uuid,
        session_id=data.session_id,
        current_user=current_user,
        allow_admin_closed_override=True,
        override_reason=data.override_reason or data.notes,
    )

    try:
        rec = _upsert_attendance_record(
            db,
            session_uuid=sess.id,
            student_uuid=student_uuid,
            method="manual",
            marked_by=current_user.id,
            override_reason=reason,
        )
        record_audit_event(
            db,
            actor_id=current_user.id,
            actor_role=current_user.role,
            action="MANUAL_ATTENDANCE_MARKED",
            resource_type="attendance_record",
            resource_id=rec.id,
            outcome="SUCCESS",
            metadata={
                "class_id": str(class_uuid),
                "session_id": str(sess.id),
                "student_id": str(student_uuid),
                "override_reason": reason,
            },
        )
        db.commit()
        db.refresh(rec)
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        logger.exception("Manual attendance persistence failed: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to persist attendance record.")

    return {
        "status": "success",
        "state": "verified",
        "session_id": str(sess.id),
        "student_id": str(student_uuid),
        "class_id": str(class_uuid),
        "record": {
            "id": str(rec.id),
            "session_id": str(sess.id),
            "student_id": str(student_uuid),
            "marked_at": rec.marked_at.isoformat() if rec.marked_at else datetime.now(timezone.utc).isoformat(),
            "method": rec.method,
            "marked_by": str(rec.marked_by) if rec.marked_by else None,
            "override_reason": rec.override_reason,
        },
    }


# ── Attendance History Endpoint (Single SQL Join — Zero N+1) ─────────────────

@router.get("/history")
def list_attendance_history(
    class_id: Optional[str] = Query(None),
    limit: int = Query(150, ge=1, le=500),
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    """
    Returns enriched attendance logs scoped to the teacher's assigned classes (or all for admin)
    using a single joined SQL query (eliminates N+1 browser fetches).
    """
    classes_q = db.query(Class)
    if current_user.role == "teacher":
        classes_q = classes_q.filter(Class.teacher_id == current_user.id)
    allowed_classes = classes_q.order_by(Class.created_at.desc()).all()
    allowed_class_ids = [c.id for c in allowed_classes]

    if not allowed_class_ids:
        return {"classes": [], "records": []}

    q = (
        db.query(AttendanceRecord, User, AttendanceSession, Class)
        .join(User, User.id == AttendanceRecord.student_id)
        .join(AttendanceSession, AttendanceSession.id == AttendanceRecord.session_id)
        .join(Class, Class.id == AttendanceSession.class_id)
        .filter(Class.id.in_(allowed_class_ids))
    )

    if class_id and class_id != "all":
        filter_uuid = _parse_uuid_or_400(class_id, "class_id")
        if filter_uuid not in allowed_class_ids:
            raise HTTPException(status_code=403, detail="You do not have access to this classroom.")
        q = q.filter(Class.id == filter_uuid)

    rows = q.order_by(AttendanceRecord.marked_at.desc()).limit(limit).all()

    return {
        "classes": [{"id": str(c.id), "class_name": c.class_name, "join_code": c.join_code} for c in allowed_classes],
        "records": [
            {
                "id": str(rec.id),
                "session_id": str(sess.id),
                "student_id": str(stu.id),
                "studentName": stu.name,
                "roll": stu.custom_id or "N/A",
                "email": stu.email,
                "classId": str(cls.id),
                "className": cls.class_name,
                "method": rec.method,
                "date": str(sess.date),
                "marked_at": rec.marked_at.isoformat() if rec.marked_at else None,
                "override_reason": rec.override_reason,
            }
            for rec, stu, sess, cls in rows
        ],
    }


# ── AI Biometric Face Scanning Endpoint ──────────────────────────────────────

@router.post("/scan-face")
async def scan_face(
    class_id: str = Form(...),
    session_id: Optional[str] = Form(None),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    file_bytes = await file.read()
    if len(file_bytes) > settings.MAX_IMAGE_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Image upload exceeds 5 MB limit.")

    class_uuid = _parse_uuid_or_400(class_id, "class_id")
    classroom = db.query(Class).filter(Class.id == class_uuid).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found.")
    _assert_classroom_access(classroom, current_user)

    sess = _resolve_open_session(db, class_uuid=class_uuid, session_id=session_id, current_user=current_user)

    # Strict classroom isolation: load active enrollments for THIS class only
    enrollments = (
        db.query(Enrollment)
        .filter(Enrollment.class_id == class_uuid, Enrollment.status == "active")
        .all()
    )
    if not enrollments:
        return {
            "matched": False,
            "detail": "Classroom isolation: No students are currently enrolled in this classroom.",
        }

    enrolled_uuids = list({e.student_id for e in enrollments if e.student_id})

    bio_rows = (
        db.query(StudentBiometric)
        .filter(
            StudentBiometric.student_id.in_(enrolled_uuids),
            StudentBiometric.biometric_type == "face",
            StudentBiometric.is_active.is_(True),
        )
        .all()
    )

    known_encodings = []
    student_uuids = []
    found_uuids = set()

    for b in bio_rows:
        enc = b.embedding
        if isinstance(enc, str):
            try:
                enc = json.loads(enc)
            except Exception:
                continue
        if enc and len(enc) == 512:
            known_encodings.append(enc)
            student_uuids.append(b.student_id)
            found_uuids.add(b.student_id)

    missing_uuids = [u for u in enrolled_uuids if u not in found_uuids]
    if missing_uuids:
        for e in enrollments:
            if e.student_id in missing_uuids and e.face_encoding:
                enc = e.face_encoding
                if isinstance(enc, str):
                    try:
                        enc = json.loads(enc)
                    except Exception:
                        continue
                if enc and len(enc) == 512:
                    known_encodings.append(enc)
                    student_uuids.append(e.student_id)

    if not known_encodings:
        return {
            "matched": False,
            "detail": "Classroom isolation: Enrolled students in this class have not yet registered face biometrics.",
        }

    face_info = extract_face_info(file_bytes)
    candidate_encoding = face_info.get("embedding")
    if not candidate_encoding:
        return {
            "state": "rejected",
            "matched": False,
            "detail": "No face detected in the frame. Please look directly at the camera.",
        }

    if face_info.get("ambiguous_multiple"):
        return {
            "state": "rejected",
            "matched": False,
            "multiple_faces": True,
            "detail": "Multiple students detected in frame. Please ensure only one student stands in front of the camera.",
        }

    face_box = face_info.get("box")
    liveness_check = detect_face_spoof(file_bytes, bbox=face_box)

    if not liveness_check["is_live"]:
        return {
            "state": liveness_check["state"],
            "matched": False,
            "spoof_detected": liveness_check["state"] == "spoof_suspected",
            "review_required": liveness_check["state"] == "review_required",
            "spoof_type": liveness_check["spoof_type"],
            "liveness_score": liveness_check["liveness_score"],
            "model_live_prob": liveness_check.get("model_live_prob", 0.0),
            "model_replay_prob": liveness_check.get("model_replay_prob", 0.0),
            "detail": f"Presentation Security Alert: {liveness_check['spoof_type']}",
        }

    best_idx, score = find_best_face_match(known_encodings, candidate_encoding)
    if best_idx == -1:
        return {
            "state": "rejected",
            "matched": False,
            "detail": "Face not recognized among enrolled students of this classroom.",
        }

    matched_uuid = student_uuids[best_idx]
    if matched_uuid not in enrolled_uuids:
        return {
            "state": "rejected",
            "matched": False,
            "detail": "Security Violation: Candidate is not an active member of this classroom.",
        }

    student = db.query(User).filter(User.id == matched_uuid).first()
    student_name = student.name if student else "Student"
    custom_id = (student.custom_id or "") if student else ""

    # Persist atomically — NEVER swallow DB errors or report verified without a committed row
    try:
        rec = _upsert_attendance_record(
            db,
            session_uuid=sess.id,
            student_uuid=matched_uuid,
            method="face",
            marked_by=current_user.id,
        )
        record_audit_event(
            db,
            actor_id=current_user.id,
            actor_role=current_user.role,
            action="BIOMETRIC_CHECKIN_FACE",
            resource_type="attendance_record",
            resource_id=rec.id,
            outcome="SUCCESS",
            metadata={
                "class_id": str(class_uuid),
                "session_id": str(sess.id),
                "student_id": str(matched_uuid),
                "similarity": round(score, 3),
                "liveness_score": liveness_check["liveness_score"],
            },
        )
        db.commit()
        db.refresh(rec)
    except Exception as exc:
        db.rollback()
        logger.exception("Face attendance persistence failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Biometric match succeeded, but attendance could not be saved to the database. Please retry.",
        )

    return {
        "state": "verified",
        "matched": True,
        "student_id": str(matched_uuid),
        "name": student_name,
        "roll_number": custom_id,
        "score": round(score, 3),
        "class_id": str(class_uuid),
        "classroom_name": classroom.class_name,
        "session_id": str(sess.id),
        "liveness_score": liveness_check["liveness_score"],
        "record": {
            "id": str(rec.id),
            "session_id": str(sess.id),
            "student_id": str(matched_uuid),
            "marked_at": rec.marked_at.isoformat() if rec.marked_at else datetime.now(timezone.utc).isoformat(),
            "method": rec.method,
        },
    }


# ── AI Biometric Voice Scanning Endpoint ─────────────────────────────────────

@router.post("/scan-voice")
async def scan_voice(
    class_id: str = Form(...),
    session_id: Optional[str] = Form(None),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    file_bytes = await file.read()
    if len(file_bytes) > settings.MAX_AUDIO_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Audio upload exceeds 3 MB limit.")

    class_uuid = _parse_uuid_or_400(class_id, "class_id")
    classroom = db.query(Class).filter(Class.id == class_uuid).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found.")
    _assert_classroom_access(classroom, current_user)

    sess = _resolve_open_session(db, class_uuid=class_uuid, session_id=session_id, current_user=current_user)

    enrollments = (
        db.query(Enrollment)
        .filter(Enrollment.class_id == class_uuid, Enrollment.status == "active")
        .all()
    )
    if not enrollments:
        return {
            "matched": False,
            "detail": "Classroom isolation: No students are currently enrolled in this classroom.",
        }

    enrolled_uuids = list({e.student_id for e in enrollments if e.student_id})

    voice_liveness = detect_voice_spoof(file_bytes)
    if not voice_liveness["is_live"]:
        return {
            "matched": False,
            "spoof_detected": True,
            "spoof_type": voice_liveness["spoof_type"],
            "detail": f"Voice Verification Rejected: {voice_liveness['spoof_type']}",
        }

    candidate_encoding = encode_voice_from_bytes(file_bytes)
    if not candidate_encoding:
        raise HTTPException(status_code=400, detail="Could not process voice audio. Ensure WAV format and speak clearly.")

    bio_rows = (
        db.query(StudentBiometric)
        .filter(
            StudentBiometric.student_id.in_(enrolled_uuids),
            StudentBiometric.biometric_type == "voice",
            StudentBiometric.is_active.is_(True),
        )
        .all()
    )

    known_encodings = []
    student_uuids = []
    found_uuids = set()

    for b in bio_rows:
        enc = b.embedding
        if isinstance(enc, str):
            try:
                enc = json.loads(enc)
            except Exception:
                continue
        if enc and len(enc) == len(candidate_encoding):
            known_encodings.append(enc)
            student_uuids.append(b.student_id)
            found_uuids.add(b.student_id)

    missing_uuids = [u for u in enrolled_uuids if u not in found_uuids]
    if missing_uuids:
        for e in enrollments:
            if e.student_id in missing_uuids and e.voice_encoding:
                enc = e.voice_encoding
                if isinstance(enc, str):
                    try:
                        enc = json.loads(enc)
                    except Exception:
                        continue
                if enc and len(enc) == len(candidate_encoding):
                    known_encodings.append(enc)
                    student_uuids.append(e.student_id)

    if not known_encodings:
        return {
            "matched": False,
            "detail": "Classroom isolation: Enrolled students in this class have not yet registered voice biometrics.",
        }

    candidate = np.array(candidate_encoding, dtype=np.float32)
    c_norm = np.linalg.norm(candidate)

    best_idx = -1
    best_score = 0.0
    for idx, known_enc in enumerate(known_encodings):
        known = np.array(known_enc, dtype=np.float32)
        if len(known) != len(candidate):
            continue
        sim = float(np.dot(known, candidate) / (np.linalg.norm(known) * c_norm + 1e-8))
        if sim >= 0.70 and sim > best_score:
            best_score = sim
            best_idx = idx

    if best_idx == -1:
        return {"matched": False, "detail": "Voice not recognized among enrolled students of this classroom."}

    matched_uuid = student_uuids[best_idx]
    if matched_uuid not in enrolled_uuids:
        return {"matched": False, "detail": "Security Violation: Candidate is not an active member of this classroom."}

    student = db.query(User).filter(User.id == matched_uuid).first()
    student_name = student.name if student else "Student"
    custom_id = (student.custom_id or "") if student else ""

    try:
        rec = _upsert_attendance_record(
            db,
            session_uuid=sess.id,
            student_uuid=matched_uuid,
            method="voice",
            marked_by=current_user.id,
        )
        record_audit_event(
            db,
            actor_id=current_user.id,
            actor_role=current_user.role,
            action="BIOMETRIC_CHECKIN_VOICE",
            resource_type="attendance_record",
            resource_id=rec.id,
            outcome="SUCCESS",
            metadata={
                "class_id": str(class_uuid),
                "session_id": str(sess.id),
                "student_id": str(matched_uuid),
                "similarity": round(best_score, 3),
            },
        )
        db.commit()
        db.refresh(rec)
    except Exception as exc:
        db.rollback()
        logger.exception("Voice attendance persistence failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Voice match succeeded, but attendance could not be saved to the database. Please retry.",
        )

    return {
        "state": "verified",
        "matched": True,
        "student_id": str(matched_uuid),
        "name": student_name,
        "roll_number": custom_id,
        "score": round(best_score, 3),
        "class_id": str(class_uuid),
        "classroom_name": classroom.class_name,
        "session_id": str(sess.id),
        "record": {
            "id": str(rec.id),
            "session_id": str(sess.id),
            "student_id": str(matched_uuid),
            "marked_at": rec.marked_at.isoformat() if rec.marked_at else datetime.now(timezone.utc).isoformat(),
            "method": rec.method,
        },
    }
