from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Index, Integer, JSON, String, Uuid
from sqlalchemy.sql import func
from infrastructure.database import Base


class AuditLog(Base):
    """
    Append-only, cryptographically hash-chained institutional audit log.
    Mutations (UPDATE / DELETE) are blocked at the database trigger layer.
    """
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("idx_audit_logs_created_at", "created_at"),
        Index("idx_audit_logs_actor_id", "actor_id"),
    )

    # BigInteger with SQLite Integer variant so AUTOINCREMENT works on both Postgres & SQLite
    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    actor_id = Column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_role = Column(String(32), nullable=False)
    action = Column(String(80), nullable=False)
    resource_type = Column(String(64), nullable=False)
    resource_id = Column(String(128), nullable=True)
    outcome = Column(String(24), nullable=False, default="SUCCESS")
    metadata_ = Column("metadata", JSON, nullable=True)
    prev_hash = Column(String(64), nullable=False)
    entry_hash = Column(String(64), nullable=False, unique=True)
