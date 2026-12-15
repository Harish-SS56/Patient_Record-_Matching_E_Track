-- Accounts for the web UI and API. Passwords are never stored: only a salted scrypt hash (see linkage/auth.py).
-- Roles: viewer (read), reviewer (read + record a decision + add records), admin (everything, including user management).
CREATE TABLE app_user (
    user_id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username        text NOT NULL CHECK (username ~ '^[A-Za-z0-9._@-]{3,64}$'),
    password_hash   text NOT NULL,
    role            text NOT NULL CHECK (role IN ('viewer', 'reviewer', 'admin')),
    display_name    text,
    active          boolean NOT NULL DEFAULT true,
    failed_attempts integer NOT NULL DEFAULT 0,
    locked_until    timestamptz,
    last_login_at   timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now()
);
-- case-insensitive uniqueness, and the lookup the login does
CREATE UNIQUE INDEX app_user_username_lower ON app_user (lower(username));
