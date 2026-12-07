-- Keep existing users on the current password-authentication path.
-- New Supabase-only accounts explicitly set this column to FALSE.
BEGIN;

ALTER TABLE public.users
    ADD COLUMN password_auth_enabled boolean NOT NULL DEFAULT true;

COMMIT;
