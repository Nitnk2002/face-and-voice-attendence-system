"""
Migration 004 Runner & Rollback Verifier (`migrations/004_security_audit_and_rls.py`).

Supports:
  - Automatic pre-migration backup (`--backup`, enabled by default on `--up`)
  - Applying Migration 004 (`--up`)
  - Rolling back Migration 004 (`--down`)
  - Verifying schema & RLS state (`--verify`)

Works against Supabase PostgreSQL (executes `004_security_audit_and_rls.sql` / `004_rollback.sql`)
and provides an equivalent SQLite path for automated CI/local unit testing of up/down cycles.
"""
import argparse
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import inspect, text
from infrastructure.database import engine
from scripts.backup_database import create_backup

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("migration_004")

HERE = os.path.dirname(os.path.abspath(__file__))
UP_SQL_PATH = os.path.join(HERE, "004_security_audit_and_rls.sql")
DOWN_SQL_PATH = os.path.join(HERE, "004_rollback.sql")


def _apply_sqlite_up(conn) -> None:
    """SQLite-compatible equivalent of Migration 004 for automated migration/rollback tests."""
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS user_sessions (
            id CHAR(32) PRIMARY KEY,
            user_id CHAR(32) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            refresh_token_hash VARCHAR(128) NOT NULL UNIQUE,
            user_agent VARCHAR(512),
            ip_hash VARCHAR(64),
            expires_at DATETIME NOT NULL,
            revoked_at DATETIME,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
    """))
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS password_reset_tokens (
            id CHAR(32) PRIMARY KEY,
            user_id CHAR(32) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            token_hash VARCHAR(128) NOT NULL UNIQUE,
            expires_at DATETIME NOT NULL,
            used_at DATETIME,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
    """))

    existing_user_cols = {r[1] for r in conn.execute(text("PRAGMA table_info(users)")).fetchall()}
    if "is_active" not in existing_user_cols:
        conn.execute(text("ALTER TABLE users ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1"))
    if "updated_at" not in existing_user_cols:
        conn.execute(text("ALTER TABLE users ADD COLUMN updated_at DATETIME"))

    existing_rec_cols = {r[1] for r in conn.execute(text("PRAGMA table_info(attendance_records)")).fetchall()}
    if "marked_by" not in existing_rec_cols:
        conn.execute(text("ALTER TABLE attendance_records ADD COLUMN marked_by CHAR(32)"))
    if "override_reason" not in existing_rec_cols:
        conn.execute(text("ALTER TABLE attendance_records ADD COLUMN override_reason TEXT"))

    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            actor_id CHAR(32),
            actor_role VARCHAR(32) NOT NULL,
            action VARCHAR(80) NOT NULL,
            resource_type VARCHAR(64) NOT NULL,
            resource_id VARCHAR(128),
            outcome VARCHAR(24) NOT NULL DEFAULT 'SUCCESS',
            metadata JSON,
            prev_hash VARCHAR(64) NOT NULL,
            entry_hash VARCHAR(64) NOT NULL UNIQUE
        );
    """))
    conn.execute(text("DROP TRIGGER IF EXISTS trg_audit_logs_no_update"))
    conn.execute(text("""
        CREATE TRIGGER trg_audit_logs_no_update
        BEFORE UPDATE ON audit_logs
        BEGIN
            SELECT RAISE(ABORT, 'audit_logs is append-only: UPDATE prohibited');
        END;
    """))
    conn.execute(text("DROP TRIGGER IF EXISTS trg_audit_logs_no_delete"))
    conn.execute(text("""
        CREATE TRIGGER trg_audit_logs_no_delete
        BEFORE DELETE ON audit_logs
        BEGIN
            SELECT RAISE(ABORT, 'audit_logs is append-only: DELETE prohibited');
        END;
    """))
    conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_enrollments_class_student ON enrollments (class_id, student_id)"))
    conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_attendance_records_session_student ON attendance_records (session_id, student_id)"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS idx_classes_teacher_id ON classes (teacher_id)"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at ON audit_logs (created_at DESC)"))


def _apply_sqlite_down(conn) -> None:
    """SQLite-compatible rollback of Migration 004 for automated rollback verification."""
    conn.execute(text("DROP TRIGGER IF EXISTS trg_audit_logs_no_update"))
    conn.execute(text("DROP TRIGGER IF EXISTS trg_audit_logs_no_delete"))
    conn.execute(text("DROP INDEX IF EXISTS idx_audit_logs_created_at"))
    conn.execute(text("DROP TABLE IF EXISTS audit_logs"))
    conn.execute(text("DROP INDEX IF EXISTS idx_classes_teacher_id"))


def run_up(target_engine=None, do_backup: bool = True, backup_dir: str | None = None) -> str | None:
    eng = target_engine or engine
    snap_path = None
    if do_backup:
        out_root = backup_dir or os.path.join(os.path.dirname(HERE), "backups")
        snap_path = create_backup(out_root, target_engine=eng)
        logger.info("Pre-migration backup created at: %s", snap_path)

    with eng.begin() as conn:
        if eng.dialect.name == "sqlite":
            _apply_sqlite_up(conn)
        else:
            with open(UP_SQL_PATH, "r", encoding="utf-8") as fh:
                sql_script = fh.read()
            # Strip outer BEGIN/COMMIT since eng.begin() manages the transaction
            cleaned = sql_script.replace("BEGIN;", "").replace("COMMIT;", "")
            conn.exec_driver_sql(cleaned)

    logger.info("Migration 004 applied successfully.")
    return snap_path


def run_down(target_engine=None) -> None:
    eng = target_engine or engine
    with eng.begin() as conn:
        if eng.dialect.name == "sqlite":
            _apply_sqlite_down(conn)
        else:
            with open(DOWN_SQL_PATH, "r", encoding="utf-8") as fh:
                sql_script = fh.read()
            cleaned = sql_script.replace("BEGIN;", "").replace("COMMIT;", "")
            conn.exec_driver_sql(cleaned)
    logger.info("Migration 004 rolled back successfully.")


def verify_migration(target_engine=None) -> dict:
    eng = target_engine or engine
    insp = inspect(eng)
    tables = set(insp.get_table_names())
    required = {"users", "user_sessions", "password_reset_tokens", "classes", "enrollments", "attendance_sessions", "attendance_records", "audit_logs"}
    missing = sorted(required - tables)

    rls_status = {}
    if eng.dialect.name != "sqlite":
        with eng.connect() as conn:
            rows = conn.execute(
                text("SELECT tablename, rowsecurity FROM pg_tables WHERE schemaname = 'public'")
            ).fetchall()
            rls_status = {r[0]: bool(r[1]) for r in rows}

    return {
        "ok": len(missing) == 0,
        "missing_tables": missing,
        "rls_status": rls_status,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Migration 004 Runner (Security, Audit Logs, Constraints & RLS)")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--up", action="store_true", help="Backup database and apply Migration 004")
    group.add_argument("--down", action="store_true", help="Roll back Migration 004")
    group.add_argument("--verify", action="store_true", help="Verify Migration 004 tables and RLS")
    parser.add_argument("--no-backup", action="store_true", help="Skip pre-migration backup on --up")
    args = parser.parse_args()

    if args.up:
        run_up(do_backup=not args.no_backup)
    elif args.down:
        run_down()
    elif args.verify:
        status = verify_migration()
        logger.info("Verification result: %s", status)
        if not status["ok"]:
            sys.exit(1)


if __name__ == "__main__":
    main()
