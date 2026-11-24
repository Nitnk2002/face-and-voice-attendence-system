-- ============================================================================
-- Rollback 004: Reverts Phase 3.2 Schema, Audit Trigger, Indexes, and RLS
-- Preserves all core users, classes, enrollments, biometrics, sessions,
-- attendance_records, and Phase 3.1 auth session tables without data loss.
-- ============================================================================

BEGIN;

-- 1. Revert RLS policies & disable RLS (restores pre-3.2 PostgREST behavior if rolling back)
DROP POLICY IF EXISTS realtime_read_attendance_records ON public.attendance_records;

ALTER TABLE IF EXISTS public.audit_logs DISABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.attendance_records DISABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.attendance_sessions DISABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.student_biometrics DISABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.enrollments DISABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.classes DISABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.password_reset_tokens DISABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.user_sessions DISABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.users DISABLE ROW LEVEL SECURITY;

GRANT SELECT, INSERT, UPDATE, DELETE ON
    public.users,
    public.classes,
    public.enrollments,
    public.student_biometrics,
    public.attendance_sessions,
    public.attendance_records
TO anon, authenticated;

-- 2. Drop Audit Logs immutability trigger, function, indexes, and table
DROP TRIGGER IF EXISTS trg_audit_logs_immutable ON public.audit_logs;
DROP FUNCTION IF EXISTS public.prevent_audit_log_mutation();
DROP INDEX IF EXISTS public.idx_audit_logs_created_at;
DROP INDEX IF EXISTS public.idx_audit_logs_actor_id;
DROP TABLE IF EXISTS public.audit_logs;

-- 3. Drop Phase 3.2 Performance Indexes
DROP INDEX IF EXISTS public.idx_classes_teacher_id;
DROP INDEX IF EXISTS public.idx_enrollments_class_status;
DROP INDEX IF EXISTS public.idx_enrollments_student_status;
DROP INDEX IF EXISTS public.idx_sessions_class_active;
DROP INDEX IF EXISTS public.idx_records_session_id;
DROP INDEX IF EXISTS public.idx_records_student_id;
DROP INDEX IF EXISTS public.idx_users_email_lower;

-- 4. Drop Phase 3.2 additive columns on attendance_records and users
ALTER TABLE public.attendance_records
    DROP COLUMN IF EXISTS marked_by,
    DROP COLUMN IF EXISTS override_reason;

ALTER TABLE public.users
    DROP COLUMN IF EXISTS is_active,
    DROP COLUMN IF EXISTS updated_at;

COMMIT;
