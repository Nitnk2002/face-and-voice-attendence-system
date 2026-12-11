import re
from typing import List
from pydantic import field_validator
from pydantic_settings import BaseSettings

_WEAK_SECRET_DEFAULTS = {
    "super-secret-key-do-not-use-in-prod",
    "secret",
    "changeme",
    "generate-a-secure-random-secret-key-for-jwt",
}


class Settings(BaseSettings):
    PROJECT_NAME: str = "Apni Kaksha API"
    VERSION: str = "1.1.0"
    API_V1_STR: str = "/api/v1"
    APP_ENV: str = "development"  # "development" | "staging" | "production"

    # Security (SECRET_KEY is mandatory — no insecure default)
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Cookie settings (override COOKIE_SAMESITE=none & COOKIE_SECURE=true for cross-origin Vercel->Render prod)
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"
    COOKIE_DOMAIN: str | None = None

    # Explicit CORS allowlist (comma-separated origins; never wildcard with credentials)
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    # Optional regex for Vercel production/preview origins of this project
    ALLOWED_ORIGIN_REGEX: str = (
        r"^https://(apni-kaksha|face-and-voice-attendence-system)(-[a-zA-Z0-9-]+)?\.vercel\.app$"
    )

    # Database
    DATABASE_URL: str = "postgresql+pg8000://postgres:postgres@localhost:5432/apni_kaksha"

    # Supabase
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""

    # Upload limits (bytes)
    MAX_IMAGE_UPLOAD_BYTES: int = 5 * 1024 * 1024  # 5 MB
    MAX_AUDIO_UPLOAD_BYTES: int = 3 * 1024 * 1024  # 3 MB

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, v: str) -> str:
        clean = (v or "").strip()
        if not clean or clean.lower() in _WEAK_SECRET_DEFAULTS:
            raise ValueError(
                "SECRET_KEY must be set to a strong, unique secret (>= 32 characters). "
                "Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
            )
        if len(clean) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters long.")
        return clean

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() == "production"

    @property
    def allowed_origins_list(self) -> List[str]:
        return [o.strip().rstrip("/") for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    def is_origin_allowed(self, origin: str) -> bool:
        clean = (origin or "").strip().rstrip("/")
        if not clean:
            return False
        if clean in self.allowed_origins_list:
            return True
        pattern = (self.ALLOWED_ORIGIN_REGEX or "").strip()
        if pattern:
            try:
                return bool(re.fullmatch(pattern, clean))
            except re.error:
                return False
        return False

    @property
    def effective_cookie_secure(self) -> bool:
        return True if self.is_production else self.COOKIE_SECURE

    @property
    def effective_cookie_samesite(self) -> str:
        val = (self.COOKIE_SAMESITE or "lax").strip().lower()
        if val not in ("lax", "strict", "none"):
            return "lax"
        # Browsers require Secure=True when SameSite=None
        if val == "none" and not self.effective_cookie_secure:
            return "lax"
        return val

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
