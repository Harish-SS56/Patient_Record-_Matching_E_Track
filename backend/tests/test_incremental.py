"""Incremental linking and review decisions, against a real database and the trained model."""
from __future__ import annotations

from datetime import date

import pytest

from conftest import make_record
from linkage import incremental, matcher, training
from linkage.ingest import insert_record


@pytest.fixture()
def mv(conn, model):
    return training.register(conn, model)


def test_a_copy_of_an_existing_patient_joins_their_entity_and_a_stranger_does_not(conn, model, mv):
    a = incremental.link_record(conn, model, make_record("N1", "Rajesh", "Kumar", date(1978, 4, 9), phone="9812345678",
                                                         street="12 Park Road", city="Pune", postal="411001"),
                                model_version_id=mv)
    assert a["action"] == "new_entity"
    b = incremental.link_record(conn, model, make_record("N2", "Rajesh", "Kumar", date(1978, 4, 9), phone="9812345678",
                                                         street="12 Park Rd", city="Pune", postal="411001", source="HOSP"),
                                model_version_id=mv)
    assert b["action"] == "attached" and b["entity_id"] == a["entity_id"]
    c = incremental.link_record(conn, model, make_record("N3", "Meera", "Iyer", date(1991, 11, 30)), model_version_id=mv)
    assert c["action"] == "new_entity" and c["entity_id"] != a["entity_id"]


def test_late_batch_links_without_touching_existing_links(conn, model, mv):
    first = incremental.link_record(conn, model, make_record("L1", "Sunita", "Verma", date(1969, 8, 21), phone="9000011111"),
                                    model_version_id=mv)
    before = conn.execute("SELECT count(*) FROM record_entity_link WHERE is_current").fetchone()[0]
    out = [incremental.link_record(conn, model, make_record(f"L{i}", g, f, d, phone=p), model_version_id=mv)
           for i, (g, f, d, p) in enumerate([("Sunita", "Verma", date(1969, 8, 21), "9000011111"),
                                              ("Anil", "Gupta", date(1975, 1, 1), None)], start=2)]
    assert out[0]["entity_id"] == first["entity_id"]
    assert out[1]["entity_id"] != first["entity_id"]
    after = conn.execute("SELECT count(*) FROM record_entity_link WHERE is_current").fetchone()[0]
    assert after == before + 2
    assert conn.execute("SELECT count(*) FROM record_entity_link WHERE NOT is_current").fetchone()[0] == 0


def test_human_same_decision_merges_entities_and_keeps_history(conn, model, mv):
    r1 = incremental.link_record(conn, model, make_record("H1", "Vikram", "Singh", date(1980, 2, 2)), model_version_id=mv)
    r2 = incremental.link_record(conn, model, make_record("H2", "Zubin", "Mehta", date(1955, 5, 5)), model_version_id=mv)
    assert r1["entity_id"] != r2["entity_id"]
    out = incremental.apply_decision(conn, r1["record_id"], r2["record_id"], "same", "tester", model_version_id=mv)
    assert "merged" in out["action"]
    ents = {e for (e,) in conn.execute("SELECT entity_id FROM record_entity_link WHERE is_current").fetchall()}
    assert len(ents) == 1
    assert conn.execute("SELECT count(*) FROM link_history WHERE reason LIKE 'human:merge%'").fetchone()[0] >= 1
    assert conn.execute("SELECT count(*) FROM review_decision").fetchone()[0] == 1


def test_human_different_decision_splits_a_wrong_merge(conn, model, mv):
    r1 = incremental.link_record(conn, model, make_record("S1", "Ravi", "Shah", date(1972, 3, 3), phone="9111122222"),
                                 model_version_id=mv)
    r2 = incremental.link_record(conn, model, make_record("S2", "Ravi", "Shah", date(1972, 3, 3), phone="9111122222",
                                                          source="HOSP"), model_version_id=mv)
    assert r2["entity_id"] == r1["entity_id"]
    out = incremental.apply_decision(conn, r1["record_id"], r2["record_id"], "different", "tester", model_version_id=mv)
    assert "new entity" in out["action"]
    e = dict(conn.execute("SELECT record_id, entity_id FROM record_entity_link WHERE is_current").fetchall())
    assert e[r1["record_id"]] != e[r2["record_id"]]


def test_link_history_never_loses_a_link(conn, model, mv):
    r1 = incremental.link_record(conn, model, make_record("K1", "Ravi", "Shah", date(1972, 3, 3), phone="9111122222"),
                                 model_version_id=mv)
    r2 = incremental.link_record(conn, model, make_record("K2", "Ravi", "Shah", date(1972, 3, 3), phone="9111122222",
                                                          source="HOSP"), model_version_id=mv)
    incremental.apply_decision(conn, r1["record_id"], r2["record_id"], "different", "tester", model_version_id=mv)
    total = conn.execute("SELECT count(*) FROM record_entity_link").fetchone()[0]
    current = conn.execute("SELECT count(*) FROM record_entity_link WHERE is_current").fetchone()[0]
    assert total == 3 and current == 2                                      # old link kept, marked not current


def test_late_batch_runner_handles_fifth_source_tsv(conn, model, mv, tmp_path):
    from linkage import late_batch

    incremental.link_record(
        conn,
        model,
        make_record("BASE-1", "Asha", "Rao", date(1991, 3, 2), phone="9876543210",
                    street="14 MG Road", city="Bengaluru", postal="560001"),
        model_version_id=mv,
    )
    tsv = tmp_path / "telehealth.tsv"
    tsv.write_text(
        "portal_visit_id\tfull_name\tdob_dmy\tgender\tphone\tstreet_addr\tcity\tstate\tpin_zip\tmember_ref\tabha_id\tsubmitted_at\n"
        "TH-1\tAsha M Rao\t02.03.1991\tF\t+91 98765 43210\t14 MG Rd\tBengaluru\tKarnataka\t560001\t78WXYZ\t91-1234-5678-9012\t2026-12-01\n"
        "TH-2\tKiran Verma\t15.08.1984\tM\t9988776655\t22 Park St\tKolkata\tWB\t700001\t11ABCD\t91-9988-7766-5544\t2026-12-01\n",
        encoding="utf-8",
    )
    recs = late_batch.iter_source_file(tsv, "TELEHEALTH")
    summary = late_batch.run_late_batch(conn, model, recs, batch="kickoff_test", model_version_id=mv)
    assert summary["records"] == 2
    assert summary["actions"].get("attached") == 1 and summary["actions"].get("new_entity") == 1


def test_a_fresh_database_registers_the_shipped_artifact(conn, model):
    """No train step needed: the committed model is registered and activated on first use."""
    assert conn.execute("SELECT count(*) FROM model_version").fetchone()[0] == 0
    loaded = training.load_active_model(conn)
    assert loaded.name == model.name
    assert conn.execute("SELECT name FROM model_version WHERE is_active").fetchone()[0] == model.name
    assert training.load_active_model(conn).name == model.name        # idempotent


# ---- a record with no strong identifier --------------------------------------------------------------------------
def test_a_record_with_only_a_name_is_never_attached_or_called_a_match(conn, model, mv):
    full = incremental.link_record(conn, model, make_record("S1", "Rajesh", "Kumar", date(1978, 4, 9), phone="9812345678",
                                                            street="12 Park Road", city="Pune", postal="411001"),
                                   model_version_id=mv)
    only_name = make_record("S2", "Rajesh", "Kumar", None, source="HOSP")
    assert matcher.is_sparse(only_name) and not matcher.is_sparse(make_record("S3", "Rajesh", "Kumar", date(1978, 4, 9)))
    res = incremental.link_record(conn, model, only_name, model_version_id=mv)
    assert res["action"] != "attached" and res["entity_id"] != full["entity_id"]      # its own entity, a person decides
    assert all(m["decision"] != "match" for m in res["matches"])
    if res["action"] == "new_entity_review":                                           # the pair is queued with its reason
        assert conn.execute("SELECT review_reason FROM candidate_pair WHERE needs_review").fetchone()[0] == "sparse_record"


@pytest.mark.parametrize("score, sparse, expected", [
    (0.95, False, "match"), (0.95, True, "review"), (0.5, True, "review"), (0.1, True, "no_match"), (0.1, False, "no_match"),
])
def test_decide_caps_a_sparse_probe_at_review(model, score, sparse, expected):
    assert matcher.decide(score, model.thresholds, sparse=sparse) == expected


def test_review_queue_breaks_ties_between_equal_calibrated_scores_by_the_raw_score(conn, mv):
    """The calibrated score is a step function, so equal scores are common; the one nearest the boundary comes first."""
    from linkage import review
    thresholds = {"t_review_low": 0.1, "t_review_high": 0.9}
    ids = [insert_record(conn, make_record(f"Q{k}", "Sam", f"Tester{k}", date(1990, 1, 1 + k)), batch="t") for k in range(5)]
    # (pair, calibrated score, raw score): two pairs tied at 0.488 (below the boundary), two tied at 0.612 (above), one untied
    rows = [((ids[0], ids[1]), 0.488, 0.30), ((ids[0], ids[2]), 0.488, 0.45), ((ids[0], ids[3]), 0.612, 0.70),
            ((ids[0], ids[4]), 0.612, 0.55), ((ids[1], ids[2]), 0.488, None)]
    for (a, b), s, r in rows:
        conn.execute("INSERT INTO candidate_pair (record_a, record_b, passes, score, raw_score, model_version_id) "
                     "VALUES (%s, %s, 1, %s, %s, %s)", (min(a, b), max(a, b), s, r, mv))
    total, pairs = review.queue_pairs(conn, mv, thresholds, limit=10)
    order = [(a, b) for a, b, _s, _why in pairs]
    def key(x, y):
        return (min(x, y), max(x, y))

    # 0.488 is nearer 0.5 than 0.612; within 0.488 the higher raw score first, a missing raw score last
    assert order[:3] == [key(ids[0], ids[2]), key(ids[0], ids[1]), key(ids[1], ids[2])]
    # within 0.612 the lower raw score (nearer the boundary) first
    assert order[3:] == [key(ids[0], ids[4]), key(ids[0], ids[3])]
    assert total == 5
