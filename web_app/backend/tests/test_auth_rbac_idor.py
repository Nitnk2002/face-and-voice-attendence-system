"""
Phase 3.1 Security Test Suite: Authentication, Portal Isolation, Multi-Browser Sessions,
RBAC, IDOR Prevention, Rate Limiting, CORS, and Security Headers.

Runs completely isolated against an in-memory SQLite database — never touches production data.
"""
import os
import sys
import uuid
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock

# Ensure strong test SECRET_KEY before importing app/config
os.environ["SECRET_KEY"] = "test-suite-strong-secret-key-at-least-48-chars-long-0123456789"
os.environ["APP_ENV"] = "development"
os.environ["ALLOWED_ORIGINS"] = "http://localhost:3000,https://apni-kaksha.vercel.app"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bcrypt
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from pydantic import ValidationError

from core.config import Settings
from core.rate_limit import rate_limiter
from core.security import create_access_token, get_password_hash, hash_token
from domain.models.user import User
from domain.models.auth import UserSession, PasswordResetToken
from domain.models.attendance import Class
from infrastructure.database import Base, get_db
from main import app

_ORIG_GENSALT = bcrypt.gensalt
CSRF_HEADERS = {"X-Requested-With": "XMLHttpRequest", "Origin": "http://localhost:3000"}


class _MockQuery:
    """Minimal mock for Supabase chained table queries used in RBAC/IDOR unit tests."""

    def __init__(self, data):
        self._data = data

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, *_args, **_kwargs):
        return self

    def in_(self, *_args, **_kwargs):
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def maybe_single(self):
        return self

    def execute(self):
        res = MagicMock()
        res.data = self._data
        return res


class TestAuthRBACAndIDOR(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use fast bcrypt work factor (rounds=4) in unit tests to prevent CPU timeouts while still exercising real bcrypt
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

        # Seed isolated test users
        db = cls.SessionLocal()
        cls.admin_user = User(
            id=uuid.uuid4(),
            name="Test Admin",
            email="admin@test.edu",
            hashed_password=get_password_hash("AdminPass123!"),
            role="admin",
            custom_id="ADM-01",
        )
        cls.teacher_a = User(
            id=uuid.uuid4(),
            name="Teacher Alpha",
            email="teacher.a@test.edu",
            hashed_password=get_password_hash("TeacherPass123!"),
            role="teacher",
            custom_id="FAC-01",
        )
        cls.teacher_b = User(
            id=uuid.uuid4(),
            name="Teacher Beta",
            email="teacher.b@test.edu",
            hashed_password=get_password_hash("TeacherPass123!"),
            role="teacher",
            custom_id="FAC-02",
        )
        cls.student_a = User(
            id=uuid.uuid4(),
            name="Student Alpha",
            email="student.a@test.edu",
            hashed_password=get_password_hash("StudentPass123!"),
            role="student",
            custom_id="STU-01",
        )
        cls.student_b = User(
            id=uuid.uuid4(),
            name="Student Beta",
            email="Student.MixedCase@Test.edu",
            hashed_password=get_password_hash("StudentPass123!"),
            role="student",
            custom_id="STU-02",
        )
        cls.class_a = Class(
            id=uuid.uuid4(),
            teacher_id=cls.teacher_a.id,
            class_name="CS-101 Algorithms",
            join_code="CS-101",
        )
        db.add_all([cls.admin_user, cls.teacher_a, cls.teacher_b, cls.student_a, cls.student_b, cls.class_a])
        db.commit()
        db.close()

    @classmethod
    def tearDownClass(cls):
        bcrypt.gensalt = _ORIG_GENSALT
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=cls.engine)

    def setUp(self):
        rate_limiter.reset()
        self.client.cookies.clear()

    def _login(self, email: str, password: str, portal: str | None = None, client: TestClient | None = None):
        c = client or self.client
        data = {"username": email, "password": password}
        if portal:
            data["portal"] = portal
        return c.post("/api/v1/auth/login", data=data)

    # ── 1. Config & Secret Hardening ─────────────────────────────────────────

    def test_01_weak_or_short_secret_key_rejected(self):
        with self.assertRaises(ValidationError):
            Settings(SECRET_KEY="super-secret-key-do-not-use-in-prod")
        with self.assertRaises(ValidationError):
            Settings(SECRET_KEY="too-short-secret")

    def test_02_seed_admin_endpoint_removed(self):
        res = self.client.post("/api/v1/auth/seed-admin")
        self.assertEqual(res.status_code, 404)

    # ── 2. Portal-Enforced Role Login Matrix ─────────────────────────────────

    def test_03_valid_portal_logins_succeed_with_httponly_cookie(self):
        cases = [
            ("admin@test.edu", "AdminPass123!", "admin"),
            ("teacher.a@test.edu", "TeacherPass123!", "teacher"),
            ("student.a@test.edu", "StudentPass123!", "student"),
        ]
        for email, pw, portal in cases:
            self.client.cookies.clear()
            res = self._login(email, pw, portal=portal)
            self.assertEqual(res.status_code, 200, f"Failed for {portal}: {res.text}")
            body = res.json()
            self.assertEqual(body["role"], portal)
            self.assertIn("access_token", body)
            set_cookie = res.headers.get("set-cookie", "").lower()
            self.assertIn("apni_refresh_token=", set_cookie)
            self.assertIn("httponly", set_cookie)

    def test_04_cross_portal_logins_denied_with_403(self):
        forbidden_matrix = [
            ("student.a@test.edu", "StudentPass123!", "admin"),
            ("student.a@test.edu", "StudentPass123!", "teacher"),
            ("teacher.a@test.edu", "TeacherPass123!", "admin"),
            ("teacher.a@test.edu", "TeacherPass123!", "student"),
            ("admin@test.edu", "AdminPass123!", "student"),
            ("admin@test.edu", "AdminPass123!", "teacher"),
        ]
        for email, pw, wrong_portal in forbidden_matrix:
            res = self._login(email, pw, portal=wrong_portal)
            self.assertEqual(res.status_code, 403, f"Expected 403 for {email} on {wrong_portal}")
            self.assertNotIn("apni_refresh_token=", res.headers.get("set-cookie", "").lower())

    # ── 3. Signup & Admin User Provisioning ──────────────────────────────────

    def test_05_public_signup_blocks_admin_and_teacher_escalation(self):
        for role in ("admin", "teacher"):
            res = self.client.post(
                "/api/v1/auth/signup",
                json={
                    "name": "Sneaky User",
                    "email": f"sneaky.{role}@test.edu",
                    "password": "StrongPassword123!",
                    "role": role,
                },
            )
            self.assertEqual(res.status_code, 403)

        # Student self-signup succeeds
        res = self.client.post(
            "/api/v1/auth/signup",
            json={
                "name": "New Student",
                "email": "new.student@test.edu",
                "password": "StrongPassword123!",
                "role": "student",
            },
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["user"]["role"], "student")

    def test_06_admin_create_user_requires_admin_role(self):
        # Unauthenticated -> 401
        res = self.client.post(
            "/api/v1/auth/admin/create-user",
            json={"name": "New Fac", "email": "fac.new@test.edu", "password": "StrongPassword123!", "role": "teacher"},
        )
        self.assertEqual(res.status_code, 401)

        # Teacher -> 403
        t_tok = self._login("teacher.a@test.edu", "TeacherPass123!", "teacher").json()["access_token"]
        res = self.client.post(
            "/api/v1/auth/admin/create-user",
            headers={"Authorization": f"Bearer {t_tok}"},
            json={"name": "New Fac", "email": "fac.new@test.edu", "password": "StrongPassword123!", "role": "teacher"},
        )
        self.assertEqual(res.status_code, 403)

        # Admin -> 201
        a_tok = self._login("admin@test.edu", "AdminPass123!", "admin").json()["access_token"]
        res = self.client.post(
            "/api/v1/auth/admin/create-user",
            headers={"Authorization": f"Bearer {a_tok}"},
            json={"name": "New Fac", "email": "fac.new@test.edu", "password": "StrongPassword123!", "role": "teacher"},
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["user"]["role"], "teacher")

    # ── 4. Multi-Browser Independent Sessions & Revocation ───────────────────

    def test_07_multi_browser_independent_sessions_and_logout(self):
        browser_a = TestClient(app)
        browser_b = TestClient(app)

        res_a = self._login("teacher.a@test.edu", "TeacherPass123!", "teacher", client=browser_a)
        res_b = self._login("teacher.a@test.edu", "TeacherPass123!", "teacher", client=browser_b)
        self.assertEqual(res_a.status_code, 200)
        self.assertEqual(res_b.status_code, 200)

        tok_a = res_a.json()["access_token"]
        tok_b = res_b.json()["access_token"]

        # Logout Browser A ONLY (with required CSRF headers)
        out_a = browser_a.post("/api/v1/auth/logout", headers=CSRF_HEADERS)
        self.assertEqual(out_a.status_code, 200)

        # Browser A's access token and refresh cookie are now revoked
        me_a = browser_a.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok_a}"})
        self.assertEqual(me_a.status_code, 401)
        ref_a = browser_a.post("/api/v1/auth/refresh", headers=CSRF_HEADERS)
        self.assertEqual(ref_a.status_code, 401)

        # Browser B remains completely active and can refresh independently!
        me_b = browser_b.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok_b}"})
        self.assertEqual(me_b.status_code, 200)
        ref_b = browser_b.post("/api/v1/auth/refresh", headers=CSRF_HEADERS)
        self.assertEqual(ref_b.status_code, 200)
        self.assertIn("access_token", ref_b.json())

    def test_08_expired_jwt_rejected(self):
        expired_tok = create_access_token(
            subject=self.teacher_a.id,
            role="teacher",
            expires_delta=timedelta(minutes=-5),
        )
        res = self.client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_tok}"})
        self.assertEqual(res.status_code, 401)

    # ── 5. Forgot / Reset Password (No Token Leak & Single-Use) ──────────────

    def test_09_forgot_password_never_leaks_token_and_reset_is_single_use(self):
        res = self.client.post("/api/v1/auth/forgot-password", json={"email": "student.mixedcase@test.edu"})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertNotIn("dev_reset_token", body)
        self.assertNotIn("token", body)

        # Insert known single-use reset token in test DB to verify single-use enforcement
        raw_reset = "test-single-use-reset-token-1234567890abcdef"
        db = self.SessionLocal()
        db.add(
            PasswordResetToken(
                user_id=self.student_b.id,
                token_hash=hash_token(raw_reset),
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
            )
        )
        db.commit()
        db.close()

        # First reset succeeds
        r1 = self.client.post(
            "/api/v1/auth/reset-password",
            json={"token": raw_reset, "new_password": "NewStudentPass99!"},
        )
        self.assertEqual(r1.status_code, 200)

        # Replay of the same token fails with 400
        r2 = self.client.post(
            "/api/v1/auth/reset-password",
            json={"token": raw_reset, "new_password": "AnotherPass99!"},
        )
        self.assertEqual(r2.status_code, 400)

    # ── 6. Attendance RBAC & Classroom Ownership (IDOR Prevention) ───────────

    def test_10_attendance_endpoints_enforce_auth_rbac_and_teacher_ownership(self):
        # 1. Unauthenticated -> 401
        res = self.client.post(
            "/api/v1/attendance/",
            json={"class_id": "cls-1", "student_id": str(self.student_a.id)},
        )
        self.assertEqual(res.status_code, 401)

        # 2. Student attempting manual attendance -> 403
        s_tok = self._login("student.a@test.edu", "StudentPass123!", "student").json()["access_token"]
        res = self.client.post(
            "/api/v1/attendance/",
            headers={"Authorization": f"Bearer {s_tok}"},
            json={"class_id": "cls-1", "student_id": str(self.student_a.id)},
        )
        self.assertEqual(res.status_code, 403)

        # 3. Teacher B attempting to mark attendance in Teacher A's classroom -> 403 (IDOR blocked via SQLAlchemy!)
        tb_tok = self._login("teacher.b@test.edu", "TeacherPass123!", "teacher").json()["access_token"]
        res = self.client.post(
            "/api/v1/attendance/",
            headers={"Authorization": f"Bearer {tb_tok}"},
            json={"class_id": str(self.class_a.id), "student_id": str(self.student_a.id)},
        )
        self.assertEqual(res.status_code, 403)

        # 4. Unauthenticated /scan-face -> 401
        res = self.client.post(
            "/api/v1/attendance/scan-face",
            data={"class_id": str(self.class_a.id)},
            files={"file": ("cam.jpg", b"fake-jpeg", "image/jpeg")},
        )
        self.assertEqual(res.status_code, 401)

    # ── 7. Enrollment Enumeration & Student-to-Student IDOR ──────────────────

    def test_11_check_student_blocks_unauthenticated_and_cross_student_idor(self):
        # Unauthenticated -> 401
        res = self.client.get("/api/v1/enrollment/check-student?email=student.b@test.edu")
        self.assertEqual(res.status_code, 401)

        # Student A trying to enumerate Student B -> 403
        sa_tok = self._login("student.a@test.edu", "StudentPass123!", "student").json()["access_token"]
        res = self.client.get(
            "/api/v1/enrollment/check-student?email=student.b@test.edu",
            headers={"Authorization": f"Bearer {sa_tok}"},
        )
        self.assertEqual(res.status_code, 403)

    # ── 8. Rate Limiting, Strict CORS & Security Headers ─────────────────────

    def test_12_login_rate_limiting_returns_429(self):
        for _ in range(10):
            res = self._login("student.a@test.edu", "WrongPassword!", "student")
            self.assertEqual(res.status_code, 401)
        # 11th request within 60s must be rate-limited
        res = self._login("student.a@test.edu", "WrongPassword!", "student")
        self.assertEqual(res.status_code, 429)
        self.assertIn("retry-after", res.headers)

    def test_13_strict_cors_and_security_headers(self):
        # Allowed origin gets CORS header + security headers
        ok_res = self.client.get("/health", headers={"Origin": "https://apni-kaksha.vercel.app"})
        self.assertEqual(ok_res.status_code, 200)
        self.assertEqual(ok_res.headers.get("access-control-allow-origin"), "https://apni-kaksha.vercel.app")
        self.assertEqual(ok_res.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(ok_res.headers.get("x-frame-options"), "DENY")

        # Disallowed origin MUST NOT receive access-control-allow-origin
        evil_res = self.client.get("/health", headers={"Origin": "https://evil-attacker.example"})
        self.assertEqual(evil_res.status_code, 200)
        self.assertIsNone(evil_res.headers.get("access-control-allow-origin"))

    def test_14_csrf_protection_on_refresh_and_logout_and_mixed_case_email(self):
        # Mixed-case legacy Postgres email login succeeds cleanly (password updated in test_09)
        login_res = self._login("student.mixedcase@test.edu", "NewStudentPass99!", "student")
        self.assertEqual(login_res.status_code, 200)

        # Missing X-Requested-With header on /refresh and /logout -> 403
        no_hdr_refresh = self.client.post("/api/v1/auth/refresh", headers={"Origin": "http://localhost:3000"})
        self.assertEqual(no_hdr_refresh.status_code, 403)
        no_hdr_logout = self.client.post("/api/v1/auth/logout", headers={"Origin": "http://localhost:3000"})
        self.assertEqual(no_hdr_logout.status_code, 403)

        # Untrusted Origin on /refresh and /logout -> 403 even if X-Requested-With is forged
        evil_refresh = self.client.post(
            "/api/v1/auth/refresh",
            headers={"X-Requested-With": "XMLHttpRequest", "Origin": "https://evil-attacker.example"},
        )
        self.assertEqual(evil_refresh.status_code, 403)
        evil_logout = self.client.post(
            "/api/v1/auth/logout",
            headers={"X-Requested-With": "XMLHttpRequest", "Origin": "https://evil-attacker.example"},
        )
        self.assertEqual(evil_logout.status_code, 403)

        # Trusted Origin + X-Requested-With succeeds
        good_refresh = self.client.post("/api/v1/auth/refresh", headers=CSRF_HEADERS)
        self.assertEqual(good_refresh.status_code, 200)


if __name__ == "__main__":
    unittest.main()
