"""Schema, constraints and blocking, against a real PostgreSQL (skipped without TEST_DATABASE_URL)."""
from __future__ import annotations

from datetime import date

import psycopg
import pytest

from conftest import make_record
from linkage import blocking, db, matcher
from linkage.ingest import insert_record


def _add(conn, key, given, family, dob, **kw):
    return insert_record(conn, make_record(key, given, family, dob, **kw), batch="test")


def test_source_record_is_immutable(conn):
    rid = _add(conn, "A1", "Asha", "Rao", date(1990, 1, 2))
    with pytest.raises(psycopg.errors.RaiseException):
        conn.execute("UPDATE source_record SET given_norm = 'x' WHERE record_id = %s", (rid,))
    with pytest.raises(psycopg.errors.RaiseException):
        conn.execute("DELETE FROM source_record WHERE record_id = %s", (rid,))


def test_duplicate_source_key_is_rejected(conn):
    _add(conn, "A1", "Asha", "Rao", date(1990, 1, 2))
    with pytest.raises(psycopg.errors.UniqueViolation):
        _add(conn, "A1", "Asha", "Rao", date(1990, 1, 2))


def test_constraints_reject_impossible_values(conn):
    rec = make_record("BAD1", "Asha", "Rao", date(1990, 1, 2))
    rec.postal = "ABC"
    with pytest.raises(psycopg.errors.CheckViolation):
        insert_record(conn, rec, batch="test")
    rec2 = make_record("BAD2", "Asha", "Rao", date(1990, 1, 2))
    rec2.dob = date(1850, 1, 1)
    with pytest.raises(psycopg.errors.CheckViolation):
        insert_record(conn, rec2, batch="test")


def test_one_current_entity_per_record(conn):
    rid = _add(conn, "A1", "Asha", "Rao", date(1990, 1, 2))
    e = conn.execute("INSERT INTO entity DEFAULT VALUES RETURNING entity_id").fetchone()[0]
    conn.execute("INSERT INTO record_entity_link (record_id, entity_id, link_kind) VALUES (%s, %s, 'batch')", (rid, e))
    with pytest.raises(psycopg.errors.UniqueViolation):
        conn.execute("INSERT INTO record_entity_link (record_id, entity_id, link_kind) VALUES (%s, %s, 'batch')", (rid, e))


def test_blocking_proposes_typo_nickname_and_swapped_pairs_but_not_strangers(conn):
    d = date(1985, 6, 15)
    base = _add(conn, "R1", "Michael", "Walker", d, phone="5551234567")
    nick = _add(conn, "R2", "Mike", "Walker", d)                                # nickname, same date
    typo = _add(conn, "R3", "Michael", "Walkr", date(1985, 9, 9), phone="5551234567")   # surname typo, same phone
    swap = _add(conn, "R4", "Walker", "Michael", d)                              # names swapped
    stranger = _add(conn, "R5", "Priya", "Nair", date(1962, 2, 2))
    blocking.generate_candidates(conn, None, log=lambda *_: None)
    pairs = {(a, b) for a, b in conn.execute("SELECT record_a, record_b FROM candidate_pair").fetchall()}
    def key(x, y):
        return (min(x, y), max(x, y))

    assert key(base, nick) in pairs
    assert key(base, typo) in pairs
    assert key(base, swap) in pairs
    assert not any(stranger in p for p in pairs)


def _batch_and_online(conn, a: dict, b: dict):
    """Store record `a`, block, and return (passes of the stored pair a-b, passes the online matcher gives `b` against a)."""
    ra = insert_record(conn, make_record("A", **a), batch="test")
    rb = insert_record(conn, make_record("B", **b), batch="test")
    blocking.generate_candidates(conn, None, log=lambda *_: None)
    row = conn.execute("SELECT passes FROM candidate_pair WHERE record_a = %s AND record_b = %s", (ra, rb)).fetchone()
    online = matcher.find_candidates(conn, make_record("P", **b), exclude=rb)
    return (row[0] if row else None), online.get(ra)


def test_b10_proposes_a_pair_with_the_same_birth_date_and_two_garbled_names(conn):
    d = date(1982, 4, 9)
    # no phonetic key, initial, phone or address in common: only the date of birth plus a loose name test links them
    batch, online = _batch_and_online(conn, dict(given="Dmitri", family="Volkov", dob=d),
                                      dict(given="Mitri", family="Wolkov", dob=d))
    assert batch == blocking.PASS_BITS["B10"]
    assert online & blocking.PASS_BITS["B10"]                  # the online matcher proposes it for the same reason


def test_b10_does_not_link_two_strangers_who_share_a_birth_date(conn):
    d = date(1982, 4, 9)
    batch, online = _batch_and_online(conn, dict(given="Charles", family="Hudson", dob=d),
                                      dict(given="Karl", family="Judson", dob=d))
    assert batch is None and online is None


def test_b11_proposes_a_pair_at_the_same_address_when_name_and_birth_date_are_both_off(conn):
    batch, online = _batch_and_online(
        conn, dict(given="Marguerite", family="Delacroix", dob=date(1985, 6, 15), postal="60614"),
        dict(given="Margarita", family="Delacroiz", dob=date(1971, 9, 1), postal="60614"))
    assert batch == blocking.PASS_BITS["B11"]
    assert online & blocking.PASS_BITS["B11"]


def test_b11_needs_the_postal_code_to_agree(conn):
    batch, online = _batch_and_online(
        conn, dict(given="Marguerite", family="Delacroix", dob=date(1985, 6, 15), postal="60614"),
        dict(given="Margarita", family="Delacroiz", dob=date(1971, 9, 1), postal="73301"))
    assert batch is None and online is None


def test_candidate_pairs_are_stored_once_in_a_canonical_order(conn):
    d = date(1985, 6, 15)
    _add(conn, "R1", "Michael", "Walker", d, phone="5551234567")
    _add(conn, "R2", "Michael", "Walker", d, phone="5551234567")
    blocking.generate_candidates(conn, None, log=lambda *_: None)
    rows = conn.execute("SELECT record_a, record_b, passes FROM candidate_pair").fetchall()
    assert len(rows) == 1 and rows[0][0] < rows[0][1] and rows[0][2] > 1     # several passes proposed it


def test_migrations_are_idempotent(conn):
    from linkage import db
    assert db.migrate(conn) == []                                              # nothing left to apply


def test_kickoff_source_and_external_health_id_migration(conn):
    codes = {r[0] for r in conn.execute("SELECT code FROM source_system").fetchall()}
    assert "TELEHEALTH" in codes

    bad = make_record("BAD_ABHA", "Asha", "Rao", date(1991, 3, 2), source="TELEHEALTH")
    bad.external_health_id = "12345"                                          # must be 14 digits
    with pytest.raises(psycopg.errors.CheckViolation):
        insert_record(conn, bad, batch="test")

    r1 = make_record("T1", "Asha", "Rao", date(1991, 3, 2), source="TELEHEALTH")
    r1.external_health_id = "91123456789012"
    r2 = make_record("T2", "Meera", "Iyer", date(1975, 11, 12), source="API")
    r2.external_health_id = "91123456789012"
    id1 = insert_record(conn, r1, batch="test")
    id2 = insert_record(conn, r2, batch="test")

    blocking.generate_candidates(conn, None, log=lambda *_: None)
    row = conn.execute(
        "SELECT passes FROM candidate_pair WHERE record_a = %s AND record_b = %s",
        (min(id1, id2), max(id1, id2)),
    ).fetchone()
    assert row is not None and (row[0] & blocking.PASS_BITS["B9"]) != 0


def test_pending_migrations_lists_files_the_database_has_not_recorded(conn, tmp_path):
    assert db.pending_migrations(conn) == []                                  # the test database is fully migrated
    (tmp_path / "9998_extra.sql").write_text("SELECT 1;", encoding="utf-8")
    assert db.pending_migrations(conn, tmp_path) == ["9998_extra.sql"]
