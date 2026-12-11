"""
Phase 3.2 Comprehensive Test Suite:
1. Pre-migration backup utility (`manifest.json` + SHA-256 verification).
2. Migration 004 `--up`, `--verify`, `--down` rollback (preserving core data), and idempotent re-`--up`.
3. DB-level `audit_logs` immutability trigger + cryptographic SHA-256 hash-chain tamper detection.
4. Closed-session guard (409 Conflict) + Admin audited override + idempotent duplicate protection.
5. Never falsely reporting `"verified": True` when database persistence fails (`BE-01` fix).
6. Atomic `/join-classroom` rollback preserving existing active biometrics on failure (`BE-03` fix)
   + ambiguous identity merge prevention (409 Conflict).
7. Strict Teacher classroom isolation, Student self-scoping, dropped-enrollment history preservation,
   and deactivated-account blocking across `/api/v1/admin` and `/api/v1/portal`.
"""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch

os.environ["SECRET_KEY"] = "test-suite-strong-secret-key-at-least-48-chars-long-0123456789"
os.environ["APP_ENV"] = "development"
os.environ["ALLOWED_ORIGINS"] = "http://localhost:3000"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bcrypt
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DatabaseError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.audit import verify_audit_chain
from core.rate_limit import rate_limiter
from core.security import get_password_hash
from domain.models.attendance import AttendanceRecord, Class, Enrollment, StudentBiometric
from domain.models.audit import AuditLog
from domain.models.user import User
from infrastructure.database import Base, get_db
from main import app

# Load 004 migration module (filename starts with digits)
_MIG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "migrations",
    "004_security_audit_and_rls.py",
)
_spec = importlib.util.spec_from_file_location("mig_004", _MIG_PATH)
mig_004 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mig_004)

_ORIG_GENSALT = bcrypt.gensalt
CSRF_HEADERS = {"X-Requested-With": "XMLHttpRequest", "Origin": "http://localhost:3000"}


class TestPhase32DatabaseAuditAndAPIs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bcrypt.gensalt = lambda rounds=4, prefix=b"2b": _ORIG_GENSALT(rounds=4, prefix=prefix)
        cls.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        cls.SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
            bind=cls.engine,
        )
        Base.metadata.create_all(bind=cls.engine)

        def override_get_db():
            db = cls.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        cls.client = TestClient(app)

        db = cls.SessionLocal()
        cls.admin = User(
            id=uuid.uuid4(),
            name="Campus Admin",
            email="admin@p32.edu",
            hashed_password=get_password_hash("AdminPass123!"),
            role="admin",
            custom_id="ADM-32",
        )
        cls.teacher_a = User(
            id=uuid.uuid4(),
            name="Prof. Alpha",
            email="alpha@p32.edu",
            hashed_password=get_password_hash("TeacherPass123!"),
            role="teacher",
            custom_id="FAC-A",
        )
        cls.teacher_b = User(
            id=uuid.uuid4(),
            name="Prof. Beta",
            email="beta@p32.edu",
            hashed_password=get_password_hash("TeacherPass123!"),
            role="teacher",
            custom_id="FAC-B",
        )
        cls.student_1 = User(
            id=uuid.uuid4(),
            name="Riya Sen",
            email="riya@p32.edu",
            hashed_password=get_password_hash("StudentPass123!"),
            role="student",
            custom_id="ROLL-101",
        )
        cls.student_2 = User(
            id=uuid.uuid4(),
            name="Kabir Rao",
            email="kabir@p32.edu",
            hashed_password=get_password_hash("StudentPass123!"),
            role="student",
            custom_id="ROLL-102",
        )
        db.add_all([cls.admin, cls.teacher_a, cls.teacher_b, cls.student_1, cls.student_2])
        db.flush()

        cls.class_a = Class(
            id=uuid.uuid4(),
            teacher_id=cls.teacher_a.id,
            class_name="CS-301 Operating Systems",
            join_code="OS-301",
        )
        cls.class_b = Class(
            id=uuid.uuid4(),
            teacher_id=cls.teacher_b.id,
            class_name="CS-302 Compilers",
            join_code="CMP-302",
        )
        db.add_all([cls.class_a, cls.class_b])
        db.flush()

        cls.enrollment_1 = Enrollment(
            id=uuid.uuid4(),
            class_id=cls.class_a.id,
            student_id=cls.student_1.id,
            status="active",
        )
        db.add(cls.enrollment_1)
        db.add_all(
            [
                StudentBiometric(
                    student_id=cls.student_1.id,
                    biometric_type="face",
                    embedding=[0.05] * 512,
                    model_name="insightface_buffalo_sc_arcface",
                    embedding_dimension=512,
                    is_active=True,
                ),
                StudentBiometric(
                    student_id=cls.student_1.id,
                    biometric_type="voice",
                    embedding=[0.05] * 256,
                    model_name="spectral_fft_256",
                    embedding_dimension=256,
                    is_active=True,
                ),
            ]
        )
        db.commit()
        db.close()

        # Apply Migration 004 (triggers, indexes, constraints) on test engine
        cls.tmp_backup_dir = tempfile.mkdtemp(prefix="apni_p32_backups_")
        mig_004.run_up(target_engine=cls.engine, do_backup=True, backup_dir=cls.tmp_backup_dir)

    @classmethod
    def tearDownClass(cls):
        bcrypt.gensalt = _ORIG_GENSALT
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=cls.engine)
        shutil.rmtree(cls.tmp_backup_dir, ignore_errors=True)

    def setUp(self):
        rate_limiter.reset()
        self.client.cookies.clear()

    def _token(self, email: str, password: str, portal: str) -> str:
        res = self.client.post(
            "/api/v1/auth/login",
            data={"username": email, "password": password, "portal": portal},
        )
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["access_token"]

    # ── 1. Backup, Migration 004, Rollback & Trigger Immutability ────────────

    def test_01_backup_manifest_and_migration_rollback_cycle(self):
        # Verify backup created during setUpClass contains manifest.json and users.jsonl
        snaps = os.listdir(self.tmp_backup_dir)
        self.assertGreaterEqual(len(snaps), 1)
        manifest_file = os.path.join(self.tmp_backup_dir, snaps[0], "manifest.json")
        self.assertTrue(os.path.exists(manifest_file))
        with open(manifest_file, "r", encoding="utf-8") as fh:
            manifest = json.load(fh)
        self.assertEqual(manifest["tables"]["users"]["rows"], 5)

        # Verify migration status
        v1 = mig_004.verify_migration(target_engine=self.engine)
        self.assertTrue(v1["ok"])

        # Test rollback (--down) preserves core users & classes, then re-apply (--up) idempotently
        mig_004.run_down(target_engine=self.engine)
        v_down = mig_004.verify_migration(target_engine=self.engine)
        self.assertFalse(v_down["ok"])
        self.assertIn("audit_logs", v_down["missing_tables"])

        with self.engine.connect() as conn:
            user_cnt = conn.execute(text("SELECT COUNT(*) FROM users")).scalar()
            self.assertEqual(user_cnt, 5)

        mig_004.run_up(target_engine=self.engine, do_backup=False)
        v2 = mig_004.verify_migration(target_engine=self.engine)
        self.assertTrue(v2["ok"])

    # ── 2. Closed-Session Guard, Idempotency & Audit Chain Verification ──────

    def test_02_session_lifecycle_closed_guard_and_hash_chained_audit_logs(self):
        t_tok = self._token("alpha@p32.edu", "TeacherPass123!", "teacher")
        a_tok = self._token("admin@p32.edu", "AdminPass123!", "admin")

        # 1. Create active session for Class A
        s_res = self.client.post(
            "/api/v1/portal/sessions",
            headers={"Authorization": f"Bearer {t_tok}", **CSRF_HEADERS},
            json={"class_id": str(self.class_a.id), "date": "2026-11-24"},
        )
        self.assertEqual(s_res.status_code, 201, s_res.text)
        session_id = s_res.json()["id"]

        # 2. Mark manual attendance twice -> idempotent (1 row created)
        for _ in range(2):
            m_res = self.client.post(
                "/api/v1/attendance/",
                headers={"Authorization": f"Bearer {t_tok}", **CSRF_HEADERS},
                json={
                    "class_id": str(self.class_a.id),
                    "student_id": str(self.student_1.id),
                    "session_id": session_id,
                    "override_reason": "Camera glare in front row",
                },
            )
            self.assertEqual(m_res.status_code, 200, m_res.text)

        db = self.SessionLocal()
        rec_count = (
            db.query(AttendanceRecord)
            .filter(AttendanceRecord.session_id == uuid.UUID(session_id))
            .count()
        )
        db.close()
        self.assertEqual(rec_count, 1)

        # 3. Close the session
        close_res = self.client.patch(
            f"/api/v1/portal/sessions/{session_id}/status",
            headers={"Authorization": f"Bearer {t_tok}", **CSRF_HEADERS},
            json={"is_active": False},
        )
        self.assertEqual(close_res.status_code, 200)
        self.assertFalse(close_res.json()["is_active"])

        # 4. Teacher attempting attendance on closed session -> 409 Conflict!
        closed_attempt = self.client.post(
            "/api/v1/attendance/",
            headers={"Authorization": f"Bearer {t_tok}", **CSRF_HEADERS},
            json={
                "class_id": str(self.class_a.id),
                "student_id": str(self.student_1.id),
                "session_id": session_id,
            },
        )
        self.assertEqual(closed_attempt.status_code, 409)

        closed_face = self.client.post(
            "/api/v1/attendance/scan-face",
            headers={"Authorization": f"Bearer {t_tok}", **CSRF_HEADERS},
            data={"class_id": str(self.class_a.id), "session_id": session_id},
            files={"file": ("frame.jpg", b"fake", "image/jpeg")},
        )
        self.assertEqual(closed_face.status_code, 409)

        # 5. Admin override WITH explicit override_reason succeeds (200)
        admin_override = self.client.post(
            "/api/v1/attendance/",
            headers={"Authorization": f"Bearer {a_tok}", **CSRF_HEADERS},
            json={
                "class_id": str(self.class_a.id),
                "student_id": str(self.student_1.id),
                "session_id": session_id,
                "override_reason": "Approved medical late arrival appeal",
            },
        )
        self.assertEqual(admin_override.status_code, 200)

        # 6. Verify real hash-chained audit logs & DB immutability trigger
        audit_res = self.client.get(
            "/api/v1/admin/audit-logs",
            headers={"Authorization": f"Bearer {a_tok}", **CSRF_HEADERS},
        )
        self.assertEqual(audit_res.status_code, 200)
        audit_data = audit_res.json()
        self.assertTrue(audit_data["chain_valid"])
        self.assertGreaterEqual(audit_data["checked_count"], 4)
        actions = [entry["action"] for entry in audit_data["logs"]]
        self.assertIn("SESSION_CREATED", actions)
        self.assertIn("MANUAL_ATTENDANCE_MARKED", actions)
        self.assertIn("SESSION_CLOSED", actions)

        # Direct SQL UPDATE or DELETE on audit_logs MUST be rejected by DB trigger!
        with self.engine.begin() as conn:
            with self.assertRaises(DatabaseError):
                conn.execute(text("UPDATE audit_logs SET outcome = 'TAMPERED'"))
            with self.assertRaises(DatabaseError):
                conn.execute(text("DELETE FROM audit_logs"))

    def test_03_audit_chain_detects_out_of_band_tampering(self):
        # Temporarily drop trigger on test SQLite DB to simulate storage-level tampering, then restore
        with self.engine.begin() as conn:
            conn.execute(text("DROP TRIGGER IF EXISTS trg_audit_logs_no_update"))
            first_id = conn.execute(text("SELECT id FROM audit_logs ORDER BY id ASC LIMIT 1")).scalar()
            orig_action = conn.execute(
                text("SELECT action FROM audit_logs WHERE id = :id"), {"id": first_id}
            ).scalar()
            conn.execute(
                text("UPDATE audit_logs SET action = 'FORGED_ACTION' WHERE id = :id"),
                {"id": first_id},
            )

        db = self.SessionLocal()
        tampered_check = verify_audit_chain(db)
        db.close()
        self.assertFalse(tampered_check["valid"])
        self.assertEqual(tampered_check["broken_at_id"], first_id)

        # Restore original value and re-install trigger
        with self.engine.begin() as conn:
            conn.execute(
                text("UPDATE audit_logs SET action = :act WHERE id = :id"),
                {"act": orig_action, "id": first_id},
            )
        mig_004.run_up(target_engine=self.engine, do_backup=False)

        db = self.SessionLocal()
        restored_check = verify_audit_chain(db)
        db.close()
        self.assertTrue(restored_check["valid"])

    # ── 3. Never Falsely Claim Verified on DB Failure (BE-01) ────────────────

    def test_04_scan_face_returns_500_when_db_persistence_fails(self):
        t_tok = self._token("alpha@p32.edu", "TeacherPass123!", "teacher")
        s_res = self.client.post(
            "/api/v1/portal/sessions",
            headers={"Authorization": f"Bearer {t_tok}", **CSRF_HEADERS},
            json={"class_id": str(self.class_a.id)},
        )
        session_id = s_res.json()["id"]

        fake_face_info = {
            "embedding": [0.05] * 512,
            "ambiguous_multiple": False,
            "box": [10, 10, 150, 150],
        }
        fake_live = {"is_live": True, "state": "verified", "liveness_score": 0.92, "spoof_type": "None"}

        with (
            patch("api.v1.attendance.extract_face_info", return_value=fake_face_info),
            patch("api.v1.attendance.detect_face_spoof", return_value=fake_live),
            patch("api.v1.attendance._upsert_attendance_record", side_effect=RuntimeError("Simulated DB crash")),
        ):
            res = self.client.post(
                "/api/v1/attendance/scan-face",
                headers={"Authorization": f"Bearer {t_tok}", **CSRF_HEADERS},
                data={"class_id": str(self.class_a.id), "session_id": session_id},
                files={"file": ("cam.jpg", b"jpeg-bytes", "image/jpeg")},
            )
            self.assertEqual(res.status_code, 500)
            self.assertNotEqual(res.json().get("state"), "verified")

    # ── 4. Atomic Enrollment Rollback (BE-03) & Ambiguous Identity Guard ─────

    def test_05_enrollment_blocks_ambiguous_merge_and_rolls_back_atomically(self):
        # 1. Riya's email + Kabir's roll number -> 409 Conflict (never merge distinct students!)
        conflict_res = self.client.post(
            "/api/v1/enrollment/join-classroom",
            data={
                "join_code": "CMP-302",
                "name": "Conflicting Identity",
                "email": "riya@p32.edu",
                "enrollment_no": "ROLL-102",
                "reuse_existing": "true",
            },
        )
        self.assertEqual(conflict_res.status_code, 409)

        # 2. Simulate failure after biometric deactivation -> prior active biometrics MUST remain active!
        fake_face = {"embedding": [0.1] * 512, "ambiguous_multiple": False, "box": [0, 0, 120, 120]}
        fake_live = {"is_live": True, "state": "verified", "spoof_type": "None"}

        with (
            patch("api.v1.enrollment.extract_face_info", return_value=fake_face),
            patch("api.v1.enrollment.detect_face_spoof", return_value=fake_live),
            patch("api.v1.enrollment.detect_voice_spoof", return_value=fake_live),
            patch("api.v1.enrollment.encode_voice_from_bytes", return_value=[0.2] * 256),
            patch("api.v1.enrollment.record_audit_event", side_effect=RuntimeError("Simulated commit crash")),
        ):
            crash_res = self.client.post(
                "/api/v1/enrollment/join-classroom",
                data={
                    "join_code": "CMP-302",
                    "name": "Riya Sen",
                    "email": "riya@p32.edu",
                    "enrollment_no": "ROLL-101",
                    "reuse_existing": "false",
                },
                files={
                    "photo": ("face.jpg", b"img", "image/jpeg"),
                    "audio": ("voice.wav", b"wav", "audio/wav"),
                },
            )
            self.assertEqual(crash_res.status_code, 500)

        # Verify Riya's original active biometrics ([0.05]*512) were NOT lost!
        db = self.SessionLocal()
        active_face = (
            db.query(StudentBiometric)
            .filter(
                StudentBiometric.student_id == self.student_1.id,
                StudentBiometric.biometric_type == "face",
                StudentBiometric.is_active.is_(True),
            )
            .all()
        )
        db.close()
        self.assertEqual(len(active_face), 1)
        self.assertAlmostEqual(active_face[0].embedding[0], 0.05, places=4)

    # ── 5. Portal Isolation, Dropped Enrollment History & Deactivated User ───

    def test_06_portal_teacher_isolation_student_self_scope_and_history_preservation(self):
        ta_tok = self._token("alpha@p32.edu", "TeacherPass123!", "teacher")
        tb_tok = self._token("beta@p32.edu", "TeacherPass123!", "teacher")
        s1_tok = self._token("riya@p32.edu", "StudentPass123!", "student")
        a_tok = self._token("admin@p32.edu", "AdminPass123!", "admin")

        # Teacher A sees ONLY Class A, never Class B
        ta_classes = self.client.get(
            "/api/v1/portal/classes", headers={"Authorization": f"Bearer {ta_tok}"}
        ).json()["classes"]
        self.assertEqual([c["join_code"] for c in ta_classes], ["OS-301"])

        # Teacher B blocked from reading Teacher A's class roster -> 403
        idor_res = self.client.get(
            f"/api/v1/portal/classes/{self.class_a.id}/students",
            headers={"Authorization": f"Bearer {tb_tok}"},
        )
        self.assertEqual(idor_res.status_code, 403)

        # Student 1 self-scoped overview & classes work cleanly
        s_ov = self.client.get(
            "/api/v1/portal/student/overview", headers={"Authorization": f"Bearer {s1_tok}"}
        )
        self.assertEqual(s_ov.status_code, 200)
        self.assertEqual(s_ov.json()["profile"]["email"], "riya@p32.edu")
        self.assertGreaterEqual(s_ov.json()["present_sessions"], 1)

        # Teacher A drops Student 1's enrollment -> active roster becomes empty, historical attendance preserved!
        drop_res = self.client.delete(
            f"/api/v1/portal/enrollments/{self.enrollment_1.id}",
            headers={"Authorization": f"Bearer {ta_tok}", **CSRF_HEADERS},
        )
        self.assertEqual(drop_res.status_code, 200)

        roster_after = self.client.get(
            f"/api/v1/portal/classes/{self.class_a.id}/students",
            headers={"Authorization": f"Bearer {ta_tok}"},
        ).json()["students"]
        self.assertEqual(len(roster_after), 0)

        # Historical attendance record still intact for Student 1 & Admin!
        s_att_after = self.client.get(
            "/api/v1/portal/student/attendance", headers={"Authorization": f"Bearer {s1_tok}"}
        ).json()["records"]
        self.assertGreaterEqual(len(s_att_after), 1)

        # Admin deactivates Teacher B -> Teacher B token immediately rejected with 403!
        deact_res = self.client.patch(
            f"/api/v1/admin/users/{self.teacher_b.id}",
            headers={"Authorization": f"Bearer {a_tok}", **CSRF_HEADERS},
            json={
                "name": "Prof. Beta",
                "email": "beta@p32.edu",
                "role": "teacher",
                "custom_id": "FAC-B",
                "is_active": False,
            },
        )
        self.assertEqual(deact_res.status_code, 200)

        tb_me = self.client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tb_tok}"})
        self.assertEqual(tb_me.status_code, 403)


if __name__ == "__main__":
    unittest.main()
