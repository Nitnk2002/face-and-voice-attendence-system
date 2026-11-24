"""
Safe CLI script to bootstrap an initial Admin account.
Replaces the insecure public POST /api/v1/auth/seed-admin HTTP endpoint.

Usage:
  ADMIN_EMAIL=admin@institution.edu ADMIN_PASSWORD='StrongPassword!123' python scripts/bootstrap_admin.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.security import get_password_hash, validate_password_strength
from domain.models.user import User
from infrastructure.database import SessionLocal


def main() -> None:
    email = (os.environ.get("ADMIN_EMAIL") or "").strip().lower()
    password = os.environ.get("ADMIN_PASSWORD") or ""
    name = (os.environ.get("ADMIN_NAME") or "System Administrator").strip()

    if not email or "@" not in email:
        print("ERROR: Set ADMIN_EMAIL environment variable to a valid email address.", file=sys.stderr)
        sys.exit(1)

    pw_err = validate_password_strength(password)
    if pw_err:
        print(f"ERROR: ADMIN_PASSWORD invalid: {pw_err}", file=sys.stderr)
        sys.exit(1)

    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            print(f"Admin account '{email}' already exists (role={existing.role}). No changes made.")
            return

        admin = User(
            name=name,
            email=email,
            hashed_password=get_password_hash(password),
            role="admin",
            custom_id="ADMIN-001",
        )
        db.add(admin)
        db.commit()
        print(f"Admin account '{email}' created successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
