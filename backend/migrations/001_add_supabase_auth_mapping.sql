-- Review this migration against the target PostgreSQL schema before execution.
-- It only adds a nullable mapping column and its constraints; it does not
-- backfill or modify existing user records.

BEGIN;

-- Preserve the existing users.id primary key and add a nullable Supabase Auth
-- UUID mapping. PostgreSQL allows multiple NULL values in a unique constraint.
ALTER TABLE public.users
    ADD COLUMN auth_user_id uuid NULL;

-- Ensure each non-NULL Supabase Auth user maps to at most one application user.
ALTER TABLE public.users
    ADD CONSTRAINT users_auth_user_id_key UNIQUE (auth_user_id);

-- Reference Supabase Auth users. The default NO ACTION behavior prevents
-- deleting an Auth user while it is still mapped to an application user.
ALTER TABLE public.users
    ADD CONSTRAINT users_auth_user_id_fkey
    FOREIGN KEY (auth_user_id)
    REFERENCES auth.users (id);

COMMIT;
