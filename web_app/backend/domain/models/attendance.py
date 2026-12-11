import uuid
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    UniqueConstraint,
    Uuid as UUID,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from infrastructure.database import Base


class Class(Base):
    __tablename__ = "classes"
    __table_args__ = (Index("idx_classes_teacher_id", "teacher_id"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    teacher_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    class_name = Column(String, nullable=False)
    join_code = Column(String, unique=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    teacher = relationship("User", foreign_keys=[teacher_id])
    enrollments = relationship("Enrollment", back_populates="classroom", cascade="all, delete-orphan")
    sessions = relationship("AttendanceSession", back_populates="classroom", cascade="all, delete-orphan")


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("class_id", "student_id", name="uq_enrollments_class_student"),
        Index("idx_enrollments_class_status", "class_id", "status"),
        Index("idx_enrollments_student_status", "student_id", "status"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    class_id = Column(UUID(as_uuid=True), ForeignKey("classes.id", ondelete="CASCADE"), nullable=False)
    student_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status = Column(String, default="active", nullable=False)  # 'active', 'inactive', 'dropped'
    enrolled_at = Column(DateTime(timezone=True), server_default=func.now())

    # Legacy/Transition columns preserved for backward-compatibility
    face_encoding = Column(JSON, nullable=True)
    voice_encoding = Column(JSON, nullable=True)
    face_photo = Column(String, nullable=True)
    voice_audio = Column(String, nullable=True)

    classroom = relationship("Class", back_populates="enrollments")
    student = relationship("User", foreign_keys=[student_id])


class StudentBiometric(Base):
    __tablename__ = "student_biometrics"
    __table_args__ = (Index("idx_student_biometrics_lookup", "student_id", "biometric_type", "is_active"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    biometric_type = Column(String, nullable=False)  # 'face' or 'voice'
    embedding = Column(JSON, nullable=False)
    model_name = Column(String, nullable=False)
    model_version = Column(String, default="1.0")
    embedding_dimension = Column(Integer, nullable=False)
    sample_data = Column(String, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    student = relationship("User", foreign_keys=[student_id])


class AttendanceSession(Base):
    __tablename__ = "attendance_sessions"
    __table_args__ = (Index("idx_sessions_class_active", "class_id", "is_active"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    class_id = Column(UUID(as_uuid=True), ForeignKey("classes.id", ondelete="CASCADE"), nullable=False)
    date = Column(Date, nullable=False)
    is_active = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    classroom = relationship("Class", back_populates="sessions")
    records = relationship("AttendanceRecord", back_populates="session", cascade="all, delete-orphan")


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("session_id", "student_id", name="uq_attendance_records_session_student"),
        Index("idx_records_session_id", "session_id"),
        Index("idx_records_student_id", "student_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(UUID(as_uuid=True), ForeignKey("attendance_sessions.id", ondelete="CASCADE"), nullable=False)
    student_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    marked_at = Column(DateTime(timezone=True), server_default=func.now())
    method = Column(String, nullable=False, default="face")  # 'face', 'voice', 'manual'
    marked_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    override_reason = Column(String, nullable=True)

    session = relationship("AttendanceSession", back_populates="records")
    student = relationship("User", foreign_keys=[student_id])
    marker = relationship("User", foreign_keys=[marked_by])
