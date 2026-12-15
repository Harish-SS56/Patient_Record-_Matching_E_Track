-- Optional: a database role that can only read, for the assistant's `sql_query` tool.
--
-- Not a migration: roles and passwords belong to the deployment, not to the schema. Run once as the role that owns the tables
-- (so tables created later are covered too), with a superuser-capable login; psql variables keep the password out of the file.
-- Then set READONLY_DATABASE_URL for the application:
--
--   psql "$DATABASE_URL" -v pw="'choose-a-password'" -f backend/db/readonly_role.sql
--   READONLY_DATABASE_URL=postgresql://linkage_ro:choose-a-password@localhost:5432/linkage
--
-- With it set, `sql_query` runs on its own connection as this role. The text guard in `assistant/tools.py` still applies,
-- but a query that got past it would be refused by PostgreSQL itself.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'linkage_ro') THEN
        CREATE ROLE linkage_ro LOGIN;
    END IF;
END $$;
ALTER ROLE linkage_ro WITH PASSWORD :pw;
GRANT CONNECT ON DATABASE :"DBNAME" TO linkage_ro;
GRANT USAGE ON SCHEMA public TO linkage_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO linkage_ro;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO linkage_ro;
