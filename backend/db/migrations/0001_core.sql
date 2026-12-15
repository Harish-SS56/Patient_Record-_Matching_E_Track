-- 0001_core: extensions, source systems and the insert-only source_record table.
--
-- source_record keeps the original row (raw jsonb) next to its normalised columns. It is
-- insert-only: matching never edits a record, it only adds links. Blocking keys are generated
-- columns so they cannot drift from the values they derive from.

CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS fuzzystrmatch;

CREATE TABLE source_system (
    source_system_id smallint PRIMARY KEY,
    code             text NOT NULL UNIQUE CHECK (code ~ '^[A-Z][A-Z0-9_]*$'),
    description      text NOT NULL DEFAULT '',
    created_at       timestamptz NOT NULL DEFAULT now()
);

INSERT INTO source_system (source_system_id, code, description) VALUES
    (1, 'HOSP',   'Hospital registration: ISO dates, title-case names, structured address'),
    (2, 'CLINIC', 'Clinic registration: pipe-delimited, LAST, FIRST M, MM/DD/YYYY, one-line address'),
    (3, 'PHARM',  'Pharmacy: First Last, DD/MM/YYYY, +country-code phones, plan id prefix'),
    (4, 'CLAIMS', 'Claims: uppercase truncated names, YYYYMMDD, state and zip only'),
    (9, 'API',    'Records submitted through POST /v1/records');

CREATE TABLE source_record (
    record_id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_system_id  smallint NOT NULL REFERENCES source_system (source_system_id),
    source_record_key text     NOT NULL CHECK (source_record_key <> ''),
    ingest_batch      text     NOT NULL DEFAULT 'initial',
    -- optional rehearsal label (train / calib / dev / test); NULL for production records
    partition         text CHECK (partition IN ('train', 'calib', 'dev', 'test')),
    record_date       date,

    -- normalised values (computed by linkage.normalize at ingest)
    given_norm        text CHECK (given_norm <> ''),
    given_canon       text CHECK (given_canon <> ''),   -- nickname / spelling variant folded to one form
    family_norm       text CHECK (family_norm <> ''),
    middle_initial    char(1),
    dob               date CHECK (dob BETWEEN DATE '1880-01-01' AND DATE '2100-01-01'),
    sex               char(1) CHECK (sex IN ('M', 'F')),
    phone10           text CHECK (phone10 ~ '^[0-9]{10}$'),
    street_norm       text,
    city_norm         text,
    state_norm        text,
    postal            text CHECK (postal ~ '^[0-9]{5,6}$'),
    member_prefix     text,   -- leading characters of the member number, when the source keeps them
    member_suffix     text,   -- trailing characters, when the source keeps them

    raw               jsonb NOT NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),

    -- generated blocking keys
    birth_year        smallint GENERATED ALWAYS AS (EXTRACT(YEAR FROM dob)::smallint) STORED,
    family_dm         text GENERATED ALWAYS AS (NULLIF(dmetaphone(family_norm), '')) STORED,
    given_dm          text GENERATED ALWAYS AS (NULLIF(dmetaphone(given_canon), '')) STORED,
    name_key          text GENERATED ALWAYS AS
                        (NULLIF(btrim(coalesce(given_norm, '') || ' ' || coalesce(family_norm, '')), '')) STORED,
    member_suffix4    text GENERATED ALWAYS AS
                        (CASE WHEN length(member_suffix) >= 4 THEN right(member_suffix, 4) END) STORED,
    birth_md          text GENERATED ALWAYS AS
                        (lpad(EXTRACT(MONTH FROM dob)::int::text, 2, '0') || lpad(EXTRACT(DAY FROM dob)::int::text, 2, '0')) STORED,
    given_initial     char(1) GENERATED ALWAYS AS (left(given_norm, 1)) STORED,
    family_initial    char(1) GENERATED ALWAYS AS (left(family_norm, 1)) STORED,

    UNIQUE (source_system_id, source_record_key)
);

CREATE FUNCTION forbid_row_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% is insert-only (% rejected)', TG_TABLE_NAME, TG_OP;
END;
$$;

CREATE TRIGGER source_record_insert_only
    BEFORE UPDATE OR DELETE ON source_record
    FOR EACH ROW EXECUTE FUNCTION forbid_row_change();
