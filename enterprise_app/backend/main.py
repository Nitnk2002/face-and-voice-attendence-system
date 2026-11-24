import logging
import uuid
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from core.config import settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("apni_kaksha")

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=None if settings.is_production else f"{settings.API_V1_STR}/openapi.json",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
)

# Initialize database tables and schema migrations safely on startup
try:
    from infrastructure.database import Base, engine
    from domain.models import user, attendance, auth as auth_models  # noqa: F401
    Base.metadata.create_all(bind=engine)

    # Ensure 'admin' is an allowed role
    from sqlalchemy import text
    with engine.connect() as conn:
        conn.execute(text("""
            DO $$ BEGIN
                IF EXISTS (
                    SELECT 1 FROM information_schema.table_constraints
                    WHERE table_name='users' AND constraint_name='users_role_check'
                ) THEN
                    ALTER TABLE users DROP CONSTRAINT users_role_check;
                END IF;
            END $$;
        """))
        conn.execute(text("""
            DO $$ BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.table_constraints
                    WHERE table_name='users' AND constraint_name='users_role_check_v2'
                ) THEN
                    ALTER TABLE users ADD CONSTRAINT users_role_check_v2
                    CHECK (role IN ('teacher', 'student', 'admin'));
                END IF;
            END $$;
        """))
        conn.commit()
    logger.info("[STARTUP] Database connection and schema verification successful.")
except Exception as db_init_err:
    logger.warning("[STARTUP WARNING] Database initialization encountered an error: %s", db_init_err)
    logger.warning("[STARTUP WARNING] The application will continue running so health endpoints remain responsive.")


# Strict CORS allowlist (never wildcard with credentials)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(self), microphone=(self), geolocation=()")
    if settings.is_production:
        response.headers.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains; preload")
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    request_id = str(uuid.uuid4())
    logger.exception("Unhandled exception [request_id=%s] on %s %s", request_id, request.method, request.url.path)

    origin = (request.headers.get("origin") or "").rstrip("/")
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
    }
    if origin and origin in settings.allowed_origins_list:
        headers["access-control-allow-origin"] = origin
        headers["access-control-allow-credentials"] = "true"
        headers["vary"] = "Origin"

    content = {
        "detail": "An internal server error occurred.",
        "request_id": request_id,
    }
    return JSONResponse(status_code=500, content=content, headers=headers)


@app.get("/")
def root():
    return {"status": "ok", "project": settings.PROJECT_NAME, "version": settings.VERSION}


@app.get("/health")
@app.get("/api/health")
@app.get("/api/v1/health")
def health_check():
    return {"status": "ok", "version": settings.VERSION}


from api.v1 import auth, attendance, enrollment  # noqa: E402

app.include_router(auth.router, prefix=f"{settings.API_V1_STR}/auth", tags=["auth"])
app.include_router(attendance.router, prefix=f"{settings.API_V1_STR}/attendance", tags=["attendance"])
app.include_router(enrollment.router, prefix=f"{settings.API_V1_STR}/enrollment", tags=["enrollment"])
