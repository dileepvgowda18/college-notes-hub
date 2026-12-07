-- Refuse to add normalized-email uniqueness while collisions exist.
-- Review and resolve any reported collisions manually; this migration never
-- merges or deletes user records.
BEGIN;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM public.users
        WHERE email IS NOT NULL
        GROUP BY translate(
            btrim(
                email,
                ' ' || chr(9) || chr(10) || chr(11) || chr(12) || chr(13)
            ),
            'ABCDEFGHIJKLMNOPQRSTUVWXYZ',
            'abcdefghijklmnopqrstuvwxyz'
        )
        HAVING COUNT(*) > 1
    ) THEN
        RAISE EXCEPTION
            'Duplicate normalized public.users.email values must be reviewed before applying this migration';
    END IF;
END
$$;

CREATE UNIQUE INDEX users_normalized_email_key
    ON public.users (
        translate(
            btrim(
                email,
                ' ' || chr(9) || chr(10) || chr(11) || chr(12) || chr(13)
            ),
            'ABCDEFGHIJKLMNOPQRSTUVWXYZ',
            'abcdefghijklmnopqrstuvwxyz'
        )
    );

COMMIT;
