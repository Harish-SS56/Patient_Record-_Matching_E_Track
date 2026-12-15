"""API smoke and validation tests. The app is built against the test database."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from linkage import training
from linkage.api.app import create_app


@pytest.fixture()
def client(conn, model, test_url):
    training.register(conn, model)
    with TestClient(create_app(database_url=test_url)) as c:
        yield c


BODY = {"given_name": "Rajesh", "family_name": "Kumar", "dob": "1978-04-09", "sex": "M", "phone": "9812345678",
        "address_line1": "12 Park Road", "city": "Pune", "postal_code": "411001", "source_system": "API"}


def test_health_and_version(client):
    assert client.get("/health").json()["status"] == "ok"
    v = client.get("/version").json()
    assert v["model"]["name"] and "git_sha" in v and "t_link" in v["thresholds"]


def test_health_says_so_when_the_database_schema_is_behind(client, monkeypatch):
    from linkage import db
    monkeypatch.setattr(db, "pending_migrations", lambda conn, directory=None: ["0099_future.sql"])
    r = client.get("/health")
    assert r.status_code == 503 and "linkage migrate" in r.json()["detail"] and "0099_future.sql" in r.json()["detail"]


def test_openapi_lists_the_contract(client):
    paths = client.get("/openapi.json").json()["paths"]
    for p in ("/v1/match", "/v1/records", "/v1/review/queue", "/v1/review/decisions", "/health", "/version"):
        assert p in paths


def test_add_then_match_finds_the_record(client):
    r = client.post("/v1/records", json={**BODY, "source_record_key": "T-1"})
    assert r.status_code == 201 and r.json()["action"] == "new_entity"
    m = client.post("/v1/match", json={"record": {**BODY, "address_line1": "12 Park Rd"}}).json()
    assert m["matches"] and m["matches"][0]["entity_id"] == r.json()["entity_id"]
    assert m["matches"][0]["decision"] == "match"
    assert m["matches"][0]["records"][0]["reasons"], "every match explains itself"


def test_duplicate_source_key_is_a_conflict(client):
    assert client.post("/v1/records", json={**BODY, "source_record_key": "T-1"}).status_code == 201
    assert client.post("/v1/records", json={**BODY, "source_record_key": "T-1"}).status_code == 409


@pytest.mark.parametrize("patch", [
    {"dob": "1850-01-01"}, {"dob": "not-a-date"}, {"sex": "robot"}, {"given_name": None, "family_name": None, "phone": None, "dob": None},
    {"surprise_field": 1},
])
def test_invalid_input_is_rejected_with_422(client, patch):
    assert client.post("/v1/records", json={**BODY, **patch}).status_code == 422


def test_unknown_ids_are_404(client):
    assert client.get("/v1/records/999999").status_code == 404
    assert client.get("/v1/entities/999999").status_code == 404


def test_review_decision_round_trip(client):
    a = client.post("/v1/records", json={**BODY, "source_record_key": "R-1"}).json()
    b = client.post("/v1/records", json={**BODY, "given_name": "Zubin", "family_name": "Mehta", "phone": None,
                                         "dob": "1955-05-05", "source_record_key": "R-2"}).json()
    r = client.post("/v1/review/decisions", json={"record_a": a["record_id"], "record_b": b["record_id"],
                                                  "verdict": "same", "reviewer": "tester"})
    assert r.status_code == 200 and "merged" in r.json()["action"]
    ent_a = client.get(f"/v1/entities/{a['entity_id']}").json()
    ent_b = client.get(f"/v1/entities/{b['entity_id']}").json()      # merged away: resolves to the survivor
    assert ent_a["entity_id"] == ent_b["entity_id"]
    assert {r["record_id"] for r in ent_a["records"]} == {a["record_id"], b["record_id"]}
    assert any("human:merge" in h["reason"] for h in ent_a["history"])


def test_decision_on_missing_record_is_404(client):
    r = client.post("/v1/review/decisions", json={"record_a": 1, "record_b": 2, "verdict": "same", "reviewer": "t"})
    assert r.status_code == 404


def test_review_queue_shape(client):
    q = client.get("/v1/review/queue?limit=5").json()
    assert set(q) == {"total", "items"}


def test_telehealth_extra_field_and_high_score_bridge_in_review_queue(client, conn):
    a = client.post("/v1/records", json={
        **BODY,
        "source_system": "TELEHEALTH",
        "source_record_key": "TH-A",
        "external_health_id": "91-1234-5678-9012",
    })
    assert a.status_code == 201
    ra = a.json()["record_id"]
    rec_view = client.get(f"/v1/records/{ra}").json()
    assert rec_view["source_system"] == "TELEHEALTH"
    assert rec_view["external_health_id"] == "91123456789012"

    # Second distinct entity; force a high-score flagged bridge (>= t_review_high) into candidate_pair
    b = client.post("/v1/records", json={
        **BODY,
        "given_name": "Rajesh",
        "family_name": "Kumaar",
        "dob": None,
        "phone": None,
        "address_line1": "99 Other Street",
        "postal_code": "411002",
        "source_record_key": "TH-B",
    }).json()
    lo, hi = min(ra, b["record_id"]), max(ra, b["record_id"])
    mv_id = conn.execute("SELECT model_version_id FROM model_version WHERE is_active").fetchone()[0]
    conn.execute(
        "INSERT INTO candidate_pair (record_a, record_b, passes, score, model_version_id, needs_review, review_reason) "
        "VALUES (%s, %s, 1, 0.96, %s, true, 'ambiguous_bridge') "
        "ON CONFLICT (record_a, record_b) DO UPDATE SET score = 0.96, needs_review = true, review_reason = 'ambiguous_bridge'",
        (lo, hi, mv_id),
    )

    q = client.get("/v1/review/queue?limit=10").json()
    assert q["total"] >= 1 and q["items"]
    item = q["items"][0]
    assert item["score"] >= 0.90
    assert item["review_reason"] == "ambiguous_bridge"
    assert item["reasons"], "flagged review items include plain-language reasons"

    # Resolving the pair removes it from the queue
    res = client.post("/v1/review/decisions", json={
        "record_a": lo, "record_b": hi, "verdict": "different", "reviewer": "tester",
    })
    assert res.status_code == 200
    q_after = client.get("/v1/review/queue?limit=10").json()
    assert q_after["total"] == 0


def test_a_name_only_probe_is_never_a_confident_match(client):
    client.post("/v1/records", json={**BODY, "source_record_key": "T-1"})
    full = client.post("/v1/match", json={"record": BODY}).json()
    assert full["matches"][0]["decision"] == "match" and full["limited_evidence"] is False and full["note"] is None
    sparse = client.post("/v1/match", json={"record": {"given_name": "Rajesh", "family_name": "Kumar", "sex": "M"}}).json()
    assert sparse["limited_evidence"] is True and "date of birth" in sparse["note"]
    assert sparse["matches"] and all(m["decision"] != "match" for m in sparse["matches"])


def test_a_configured_token_is_required_for_v1_but_not_for_health_or_the_docs(conn, model, test_url, monkeypatch):
    training.register(conn, model)
    monkeypatch.setenv("API_TOKEN", "s3cret-token")
    with TestClient(create_app(database_url=test_url)) as c:
        assert c.get("/health").status_code == 200 and c.get("/version").status_code == 200       # probes stay open
        assert c.get("/openapi.json").status_code == 200
        denied = c.post("/v1/match", json={"record": BODY, "limit": 3})
        assert denied.status_code == 401 and denied.headers["www-authenticate"] == "Bearer"
        assert c.post("/v1/match", json={"record": BODY, "limit": 3}, headers={"X-API-Key": "wrong"}).status_code == 401
        assert c.post("/v1/match", json={"record": BODY, "limit": 3}, headers={"Authorization": "Bearer wrong"}).status_code == 401
        assert c.post("/v1/match", json={"record": BODY, "limit": 3}, headers={"X-API-Key": "s3cret-token"}).status_code == 200
        assert c.post("/v1/match", json={"record": BODY, "limit": 3}, headers={"Authorization": "Bearer s3cret-token"}).status_code == 200
        assert c.options("/v1/match").status_code != 401                                          # CORS preflight carries no token


def test_without_a_token_configured_the_api_is_open(client):
    assert client.post("/v1/match", json={"record": BODY, "limit": 3}).status_code == 200
