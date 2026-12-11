import base64
import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.anti_spoofing import detect_face_spoof, detect_voice_spoof
from core.audit import record_audit_event
from core.config import settings
from core.dependencies import get_current_user, get_optional_user
from core.face_utils import extract_face_info
from core.rate_limit import rate_limit
from core.security import LOCKED_PASSWORD_SENTINEL
from core.voice_utils import encode_voice_from_bytes
from domain.models.attendance import Class, Enrollment, StudentBiometric
from domain.models.user import User
from infrastructure.database import get_db

logger = logging.getLogger("apni_kaksha.enrollment")
router = APIRouter()


@router.get("/validate-code", dependencies=[Depends(rate_limit("validate_code", 20, 60))])
def validate_join_code(
    code: str = Query(..., min_length=2, max_length=32),
    db: Session = Depends(get_db),
):
    """
    Validates a classroom join code server-side (replaces direct anon Supabase lookup on /join).
    Returns only minimal classroom display metadata.
    """
    clean_code = code.strip().upper()
    classroom = db.query(Class).filter(func.upper(Class.join_code) == clean_code).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Invalid classroom join code.")
    return {
        "id": str(classroom.id),
        "class_name": classroom.class_name,
        "join_code": classroom.join_code,
    }


@router.get("/check-student", dependencies=[Depends(rate_limit("check_student", 20, 60))])
async def check_student(
    email: Optional[str] = Query(None),
    roll_number: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Checks if a student already has a canonical profile and active biometrics.
    Requires authentication; students may only query their own email/roll number.
    """
    if not email and not roll_number:
        raise HTTPException(status_code=400, detail="Email or roll number required.")

    if current_user.role == "student":
        if email and email.strip().lower() != current_user.email.strip().lower():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only check your own biometric enrollment status.",
            )
        if roll_number and (current_user.custom_id or "").strip() != roll_number.strip():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only check your own biometric enrollment status.",
            )

    if email:
        user = db.query(User).filter(func.lower(User.email) == email.strip().lower()).first()
    else:
        user = db.query(User).filter(User.custom_id == roll_number.strip()).first()

    if not user:
        return {"exists": False, "has_biometrics": False}

    bio_rows = (
        db.query(StudentBiometric.biometric_type)
        .filter(StudentBiometric.student_id == user.id, StudentBiometric.is_active.is_(True))
        .all()
    )
    types = {row[0] for row in bio_rows}
    has_face = "face" in types
    has_voice = "voice" in types

    return {
        "exists": True,
        "student_id": str(user.id),
        "name": user.name,
        "email": user.email,
        "roll_number": user.custom_id,
        "has_biometrics": has_face and has_voice,
        "has_face": has_face,
        "has_voice": has_voice,
    }


@router.post("/process-biometrics", dependencies=[Depends(rate_limit("process_biometrics", 15, 60))])
async def process_biometrics(
    photo: UploadFile = File(...),
    audio: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    photo_bytes = await photo.read()
    audio_bytes = await audio.read()
    if len(photo_bytes) > settings.MAX_IMAGE_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Photo exceeds 5 MB limit.")
    if len(audio_bytes) > settings.MAX_AUDIO_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Audio exceeds 3 MB limit.")

    face_info = extract_face_info(photo_bytes)
    if face_info.get("ambiguous_multiple"):
        raise HTTPException(
            status_code=400,
            detail="Multiple competing faces detected. Please ensure only one person is in the frame.",
        )

    face_encoding = face_info.get("embedding")
    if not face_encoding:
        raise HTTPException(status_code=400, detail="No face detected in the photo. Please frame your face clearly and retry.")

    face_box = face_info.get("box")
    face_liveness = detect_face_spoof(photo_bytes, bbox=face_box)
    if not face_liveness["is_live"]:
        raise HTTPException(
            status_code=400,
            detail=f"Anti-Spoofing Alert: Spoofed face detected ({face_liveness['spoof_type']}). Please face the camera live without photos or screens.",
        )

    voice_liveness = detect_voice_spoof(audio_bytes)
    if not voice_liveness["is_live"]:
        spoof_msg = voice_liveness.get("spoof_type", "")
        if "too short" in spoof_msg.lower() or "corrupt" in spoof_msg.lower():
            raise HTTPException(
                status_code=400,
                detail="Voice recording is too short or quiet. Please speak clearly for at least 2-3 seconds.",
            )
        elif spoof_msg not in ["None", ""]:
            raise HTTPException(
                status_code=400,
                detail=f"Anti-Spoofing Alert: Audio replay detected ({spoof_msg}). Please speak live into the microphone.",
            )

    voice_encoding = encode_voice_from_bytes(audio_bytes)
    if not voice_encoding:
        raise HTTPException(
            status_code=400,
            detail="Voice print could not be extracted. Please speak for at least 2 to 3 seconds in a clear voice.",
        )

    return {
        "face_encoding": face_encoding,
        "voice_encoding": voice_encoding,
        "face_photo": base64.b64encode(photo_bytes).decode("utf-8"),
        "voice_audio": base64.b64encode(audio_bytes).decode("utf-8"),
    }


@router.post("/join-classroom", dependencies=[Depends(rate_limit("join_classroom", 10, 60))])
async def join_classroom(
    join_code: str = Form(...),
    name: str = Form(...),
    email: str = Form(...),
    enrollment_no: str = Form(...),
    reuse_existing: bool = Form(False),
    photo: Optional[UploadFile] = File(None),
    audio: Optional[UploadFile] = File(None),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """
    Atomic SQLAlchemy classroom enrollment & biometric registration handler:
    1. Resolves classroom by join code.
    2. Resolves or creates canonical student identity (never merges ambiguous email/roll conflicts).
    3. Extracts & verifies live face + voice biometrics (or reuses active canonical templates).
    4. Atomically deactivates prior biometrics, inserts new active biometrics, upserts active
       classroom membership, and appends a tamper-evident audit log in a single DB transaction.
    """
    classroom = db.query(Class).filter(func.upper(Class.join_code) == join_code.strip().upper()).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Invalid classroom join code.")

    email_clean = email.strip().lower()
    roll_clean = enrollment_no.strip()

    if current_user and current_user.role == "student" and email_clean != current_user.email.strip().lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated students can only enroll using their own account email.",
        )

    user_by_email = db.query(User).filter(func.lower(User.email) == email_clean).first()
    user_by_roll = db.query(User).filter(User.custom_id == roll_clean).first() if roll_clean else None

    # Never silently merge two distinct accounts if email and roll belong to different users!
    if user_by_email and user_by_roll and user_by_email.id != user_by_roll.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Enrollment number is already associated with a different student account. Please contact your instructor.",
        )

    existing_user = user_by_email or user_by_roll

    # Pre-compute biometrics BEFORE opening DB mutations so slow CV never holds row locks
    active_types = set()
    if existing_user:
        rows = (
            db.query(StudentBiometric.biometric_type)
            .filter(StudentBiometric.student_id == existing_user.id, StudentBiometric.is_active.is_(True))
            .all()
        )
        active_types = {r[0] for r in rows}

    has_valid_biometrics = ("face" in active_types) and ("voice" in active_types)
    biometrics_reused = False
    face_enc = None
    voice_enc = None
    photo_b64 = None
    audio_b64 = None

    if has_valid_biometrics and reuse_existing and (photo is None or audio is None):
        biometrics_reused = True
    else:
        if photo is None or audio is None:
            raise HTTPException(
                status_code=400,
                detail="Biometric registration requires camera capture and microphone recording.",
            )

        photo_bytes = await photo.read()
        audio_bytes = await audio.read()
        if len(photo_bytes) > settings.MAX_IMAGE_UPLOAD_BYTES:
            raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Photo exceeds 5 MB limit.")
        if len(audio_bytes) > settings.MAX_AUDIO_UPLOAD_BYTES:
            raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Audio exceeds 3 MB limit.")

        face_info = extract_face_info(photo_bytes)
        if face_info.get("ambiguous_multiple"):
            raise HTTPException(status_code=400, detail="Multiple competing faces detected. Frame one person clearly.")
        if not face_info.get("embedding"):
            raise HTTPException(status_code=400, detail="No face detected in photo. Please face the camera clearly in good lighting.")

        face_enc = face_info["embedding"]
        face_liveness = detect_face_spoof(photo_bytes, bbox=face_info.get("box"))
        if not face_liveness["is_live"]:
            raise HTTPException(status_code=400, detail=f"Anti-Spoofing Alert: {face_liveness['spoof_type']}")

        voice_liveness = detect_voice_spoof(audio_bytes)
        if not voice_liveness["is_live"]:
            spoof_msg = voice_liveness.get("spoof_type", "")
            if spoof_msg and spoof_msg != "None":
                raise HTTPException(status_code=400, detail=spoof_msg)

        voice_enc = encode_voice_from_bytes(audio_bytes)
        if not voice_enc:
            raise HTTPException(status_code=400, detail="Voice print could not be extracted. Please speak clearly for 2-3 seconds.")

        photo_b64 = base64.b64encode(photo_bytes).decode("utf-8")
        audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")

    # Single atomic database transaction for identity + biometrics + enrollment + audit log
    try:
        if not existing_user:
            student = User(
                name=name.strip(),
                email=email_clean,
                hashed_password=LOCKED_PASSWORD_SENTINEL,
                role="student",
                custom_id=roll_clean or None,
                is_active=True,
            )
            db.add(student)
            db.flush()
        else:
            student = existing_user
            if not student.custom_id and roll_clean:
                student.custom_id = roll_clean
                db.flush()

        if not biometrics_reused:
            db.query(StudentBiometric).filter(
                StudentBiometric.student_id == student.id,
                StudentBiometric.is_active.is_(True),
            ).update({"is_active": False}, synchronize_session=False)
            db.flush()

            db.add_all(
                [
                    StudentBiometric(
                        student_id=student.id,
                        biometric_type="face",
                        embedding=face_enc,
                        model_name="insightface_buffalo_sc_arcface",
                        model_version="1.0",
                        embedding_dimension=512,
                        sample_data=photo_b64,
                        is_active=True,
                    ),
                    StudentBiometric(
                        student_id=student.id,
                        biometric_type="voice",
                        embedding=voice_enc,
                        model_name="spectral_fft_256",
                        model_version="1.0",
                        embedding_dimension=len(voice_enc),
                        sample_data=audio_b64,
                        is_active=True,
                    ),
                ]
            )
            db.flush()

        existing_enrollment = (
            db.query(Enrollment)
            .filter(Enrollment.class_id == classroom.id, Enrollment.student_id == student.id)
            .first()
        )
        if existing_enrollment:
            if existing_enrollment.status != "active":
                existing_enrollment.status = "active"
                db.flush()
            enrollment_row = existing_enrollment
        else:
            try:
                with db.begin_nested():
                    enrollment_row = Enrollment(
                        class_id=classroom.id,
                        student_id=student.id,
                        status="active",
                    )
                    db.add(enrollment_row)
                    db.flush()
            except IntegrityError:
                enrollment_row = (
                    db.query(Enrollment)
                    .filter(Enrollment.class_id == classroom.id, Enrollment.student_id == student.id)
                    .first()
                )
                if enrollment_row and enrollment_row.status != "active":
                    enrollment_row.status = "active"
                    db.flush()

        record_audit_event(
            db,
            actor_id=current_user.id if current_user else student.id,
            actor_role=current_user.role if current_user else "student",
            action="STUDENT_ENROLLED",
            resource_type="enrollment",
            resource_id=enrollment_row.id if enrollment_row else None,
            outcome="SUCCESS",
            metadata={
                "class_id": str(classroom.id),
                "student_id": str(student.id),
                "biometrics_reused": biometrics_reused,
            },
        )
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        logger.exception("Atomic classroom enrollment transaction rolled back: %s", exc)
        raise HTTPException(
            status_code=500,
            detail="Could not complete classroom enrollment. No partial changes were saved; please try again.",
        )

    return {
        "success": True,
        "student_id": str(student.id),
        "class_id": str(classroom.id),
        "class_name": classroom.class_name,
        "biometrics_reused": biometrics_reused,
        "message": f"Successfully enrolled in {classroom.class_name}! Biometrics are active.",
    }
