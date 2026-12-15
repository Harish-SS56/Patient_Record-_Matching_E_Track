"""Schema, constraints and blocking, against a real PostgreSQL (skipped without TEST_DATABASE_URL)."""
from __future__ import annotations

from datetime import date

import psycopg
import pytest

from conftest import make_record
from linkage import blocking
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
    key = lambda x, y: (min(x, y), max(x, y))
    assert key(base, nick) in pairs
    assert key(base, typo) in pairs
    assert key(base, swap) in pairs
    assert not any(stranger in p for p in pairs)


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
