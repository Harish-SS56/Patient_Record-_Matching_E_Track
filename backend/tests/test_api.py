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
