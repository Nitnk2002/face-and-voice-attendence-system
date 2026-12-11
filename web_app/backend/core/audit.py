"""
Tamper-Evident Cryptographic Hash-Chained Audit Service (`core/audit.py`).

Every audit entry links to the immediately preceding entry's `entry_hash` (`prev_hash`),
forming an append-only SHA-256 chain. Coupled with the PostgreSQL immutability trigger
(`trg_audit_logs_immutable`), any out-of-band modification or row deletion breaks chain verification.
"""
import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from domain.models.audit import AuditLog

GENESIS_HASH = "0" * 64


def _normalize_utc_ms(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    # Truncate to millisecond precision for deterministic cross-DB round-tripping
    return dt.replace(microsecond=(dt.microsecond // 1000) * 1000)


def _compute_entry_hash(
    *,
    prev_hash: str,
    ts_iso: str,
    actor_id: Optional[str],
    actor_role: str,
    action: str,
    resource_type: str,
    resource_id: Optional[str],
    outcome: str,
    metadata: Optional[Dict[str, Any]],
) -> str:
    meta_json = json.dumps(metadata or {}, sort_keys=True, separators=(",", ":"), default=str)
    canonical = "|".join(
        [
            prev_hash,
            ts_iso,
            actor_id or "SYSTEM",
            actor_role,
            action,
            resource_type,
            resource_id or "",
            outcome,
            meta_json,
        ]
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def record_audit_event(
    db: Session,
    *,
    actor_id: Optional[uuid.UUID | str],
    actor_role: str,
    action: str,
    resource_type: str,
    resource_id: Optional[str | uuid.UUID] = None,
    outcome: str = "SUCCESS",
    metadata: Optional[Dict[str, Any]] = None,
) -> AuditLog:
    """
    Appends a hash-chained audit record into the active SQLAlchemy session `db`.
    Does NOT call `db.commit()` itself so callers commit business state + audit log atomically.
    """
    db.flush()
    last_row = db.query(AuditLog).order_by(AuditLog.id.desc()).first()
    prev_hash = last_row.entry_hash if last_row else GENESIS_HASH

    now_utc = _normalize_utc_ms(datetime.now(timezone.utc))
    ts_iso = now_utc.isoformat(timespec="milliseconds")

    actor_uuid: Optional[uuid.UUID] = None
    if actor_id is not None:
        actor_uuid = actor_id if isinstance(actor_id, uuid.UUID) else uuid.UUID(str(actor_id))

    res_id_str = str(resource_id) if resource_id is not None else None
    stored_meta = dict(metadata or {})
    stored_meta["_ts"] = ts_iso

    entry_hash = _compute_entry_hash(
        prev_hash=prev_hash,
        ts_iso=ts_iso,
        actor_id=str(actor_uuid) if actor_uuid else None,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=res_id_str,
        outcome=outcome,
        metadata=stored_meta,
    )

    entry = AuditLog(
        created_at=now_utc,
        actor_id=actor_uuid,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=res_id_str,
        outcome=outcome,
        metadata_=stored_meta,
        prev_hash=prev_hash,
        entry_hash=entry_hash,
    )
    db.add(entry)
    db.flush()
    return entry


def verify_audit_chain(db: Session, limit: int = 1000) -> Dict[str, Any]:
    """
    Recomputes SHA-256 linkage from oldest to newest audit log entry to detect tampering or gaps.
    """
    rows = db.query(AuditLog).order_by(AuditLog.id.asc()).limit(limit).all()
    expected_prev = GENESIS_HASH

    for row in rows:
        if row.prev_hash != expected_prev:
            return {
                "valid": False,
                "checked_count": len(rows),
                "broken_at_id": row.id,
                "reason": "prev_hash mismatch (missing or reordered row)",
            }

        meta = dict(row.metadata_ or {})
        ts_iso = meta.get("_ts") or _normalize_utc_ms(row.created_at).isoformat(timespec="milliseconds")
        recomputed = _compute_entry_hash(
            prev_hash=row.prev_hash,
            ts_iso=ts_iso,
            actor_id=str(row.actor_id) if row.actor_id else None,
            actor_role=row.actor_role,
            action=row.action,
            resource_type=row.resource_type,
            resource_id=row.resource_id,
            outcome=row.outcome,
            metadata=meta,
        )
        if recomputed != row.entry_hash:
            return {
                "valid": False,
                "checked_count": len(rows),
                "broken_at_id": row.id,
                "reason": "entry_hash mismatch (row payload modified)",
            }
        expected_prev = row.entry_hash

    return {
        "valid": True,
        "checked_count": len(rows),
        "broken_at_id": None,
        "reason": None,
    }
