-- ============================================================================
-- Migration 004: Security Sessions, Hash-Chained Audit Logs, Constraints,
--                Performance Indexes, and Supabase Row Level Security (RLS)
-- Target: PostgreSQL / Supabase
-- Idempotent: Safe to run multiple times without data loss.
-- ============================================================================

BEGIN;

-- 1. Phase 3.1 Auth Tables (Native PostgreSQL UUID defaults & cascades)
CREATE TABLE IF NOT EXISTS public.user_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    refresh_token_hash VARCHAR(128) NOT NULL UNIQUE,
    user_agent VARCHAR(512),
    ip_hash VARCHAR(64),
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_user_sessions_user_id
    ON public.user_sessions (user_id);
CREATE INDEX IF NOT EXISTS idx_user_sessions_refresh_hash
    ON public.user_sessions (refresh_token_hash);

CREATE TABLE IF NOT EXISTS public.password_reset_tokens (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    token_hash VARCHAR(128) NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_user_id
    ON public.password_reset_tokens (user_id);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_hash
    ON public.password_reset_tokens (token_hash);

-- 2. Users Role Check, Status Columns & Case-Insensitive Email Index
DO $$ BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.table_constraints
        WHERE table_schema = 'public' AND table_name = 'users' AND constraint_name = 'users_role_check'
    ) THEN
        ALTER TABLE public.users DROP CONSTRAINT users_role_check;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.table_constraints
        WHERE table_schema = 'public' AND table_name = 'users' AND constraint_name = 'users_role_check_v2'
    ) THEN
        ALTER TABLE public.users ADD CONSTRAINT users_role_check_v2
            CHECK (role IN ('teacher', 'student', 'admin'));
    END IF;
END $$;

ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT true,
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT now();

CREATE INDEX IF NOT EXISTS idx_users_email_lower
    ON public.users (LOWER(email));

-- 3. Attendance Records Manual Override Audit Columns
ALTER TABLE public.attendance_records
    ADD COLUMN IF NOT EXISTS marked_by UUID REFERENCES public.users(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS override_reason TEXT;

-- 4. Safe Deduplication & Unique Constraints on Enrollments and Attendance Records
-- Deduplicate enrollments keeping earliest row if duplicates ever existed
DELETE FROM public.enrollments a
USING public.enrollments b
WHERE a.ctid > b.ctid
  AND a.class_id = b.class_id
  AND a.student_id = b.student_id;

DO $$ BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.enrollments'::regclass
          AND contype = 'u'
          AND pg_get_constraintdef(oid) LIKE '%(class_id, student_id)%'
    ) THEN
        ALTER TABLE public.enrollments
            ADD CONSTRAINT uq_enrollments_class_student UNIQUE (class_id, student_id);
    END IF;
END $$;

-- Deduplicate attendance_records keeping earliest mark if duplicates ever existed
DELETE FROM public.attendance_records a
USING public.attendance_records b
WHERE a.ctid > b.ctid
  AND a.session_id = b.session_id
  AND a.student_id = b.student_id;

DO $$ BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.attendance_records'::regclass
          AND contype = 'u'
          AND pg_get_constraintdef(oid) LIKE '%(session_id, student_id)%'
    ) THEN
        ALTER TABLE public.attendance_records
            ADD CONSTRAINT uq_attendance_records_session_student UNIQUE (session_id, student_id);
    END IF;
END $$;

-- 5. Tamper-Evident Append-Only Audit Logs Table & Immutability Trigger
CREATE TABLE IF NOT EXISTS public.audit_logs (
    id BIGSERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor_id UUID REFERENCES public.users(id) ON DELETE SET NULL,
    actor_role VARCHAR(32) NOT NULL,
    action VARCHAR(80) NOT NULL,
    resource_type VARCHAR(64) NOT NULL,
    resource_id VARCHAR(128),
    outcome VARCHAR(24) NOT NULL DEFAULT 'SUCCESS',
    metadata JSONB,
    prev_hash VARCHAR(64) NOT NULL,
    entry_hash VARCHAR(64) NOT NULL UNIQUE
);

CREATE OR REPLACE FUNCTION public.prevent_audit_log_mutation()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'audit_logs is append-only: % operations are prohibited', TG_OP;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_logs_immutable ON public.audit_logs;
CREATE TRIGGER trg_audit_logs_immutable
BEFORE UPDATE OR DELETE ON public.audit_logs
FOR EACH ROW EXECUTE FUNCTION public.prevent_audit_log_mutation();

-- 6. Performance Indexes
CREATE INDEX IF NOT EXISTS idx_classes_teacher_id
    ON public.classes (teacher_id);
CREATE INDEX IF NOT EXISTS idx_enrollments_class_status
    ON public.enrollments (class_id, status);
CREATE INDEX IF NOT EXISTS idx_enrollments_student_status
    ON public.enrollments (student_id, status);
CREATE INDEX IF NOT EXISTS idx_sessions_class_active
    ON public.attendance_sessions (class_id, is_active);
CREATE INDEX IF NOT EXISTS idx_records_session_id
    ON public.attendance_records (session_id);
CREATE INDEX IF NOT EXISTS idx_records_student_id
    ON public.attendance_records (student_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at
    ON public.audit_logs (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_logs_actor_id
    ON public.audit_logs (actor_id);

-- 7. Supabase Row Level Security (RLS) Lockdown
-- FastAPI connects via DATABASE_URL (table owner / postgres role) which bypasses RLS.
-- Browser PostgREST requests with SUPABASE_ANON_KEY are strictly denied on all PII/auth tables.
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.password_reset_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.classes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.enrollments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.student_biometrics ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.attendance_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.attendance_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;

-- Explicitly revoke direct write privileges from anon/authenticated roles
REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON
    public.users,
    public.user_sessions,
    public.password_reset_tokens,
    public.classes,
    public.enrollments,
    public.student_biometrics,
    public.attendance_sessions,
    public.attendance_records,
    public.audit_logs
FROM anon, authenticated;

-- Allow read-only Realtime broadcast on UUID-only attendance_records so live kiosk subscriptions work
DROP POLICY IF EXISTS realtime_read_attendance_records ON public.attendance_records;
CREATE POLICY realtime_read_attendance_records
    ON public.attendance_records
    FOR SELECT
    TO anon, authenticated
    USING (true);

COMMIT;
