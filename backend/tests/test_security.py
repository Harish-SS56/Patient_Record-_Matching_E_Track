"""Sign-in, roles, request ids, error shape, CORS and concurrent review decisions."""
from __future__ import annotations

import threading
from datetime import date

import pytest
from fastapi.testclient import TestClient

from conftest import make_record
from linkage import auth, db, incremental, training
from linkage.api.app import create_app

SECRET = "x" * 40
PASSWORD = "correct horse battery"


@pytest.fixture()
def secured(conn, model, test_url, monkeypatch):
    """The API with enforcement on and one user per role."""
    training.register(conn, model)
    monkeypatch.setenv("AUTH_REQUIRED", "true")
    monkeypatch.setenv("JWT_SECRET", SECRET)
    for name, role in (("vera", "viewer"), ("rita", "reviewer"), ("adam", "admin")):
        auth.create_user(conn, name, PASSWORD, role)
    with TestClient(create_app(database_url=test_url)) as c:
        yield c


def login(client, name, password=PASSWORD):
    return client.post("/v1/auth/login", json={"username": name, "password": password})


def bearer(client, name):
    return {"Authorization": f"Bearer {login(client, name).json()['access_token']}"}


# ---- passwords and tokens ----------------------------------------------------------------------------------------
def test_password_hash_is_salted_and_verifies():
    a, b = auth.hash_password(PASSWORD), auth.hash_password(PASSWORD)
    assert a != b and a.startswith("scrypt$") and PASSWORD not in a
    assert auth.verify_password(PASSWORD, a) and not auth.verify_password("wrong password!", a)
    assert not auth.verify_password(PASSWORD, "not-a-hash")


def test_short_passwords_are_refused():
    with pytest.raises(ValueError):
        auth.hash_password("short")


def test_a_tampered_or_expired_token_is_rejected(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", SECRET)
    token, _ = auth.issue_token(auth.Principal("vera", "viewer"))
    assert auth.read_token(token)["sub"] == "vera"
    assert auth.read_token(token[:-3] + "abc") is None
    monkeypatch.setenv("JWT_SECRET", "y" * 40)
    assert auth.read_token(token) is None                         # signed with another secret
    monkeypatch.setenv("JWT_TTL_MINUTES", "-1")
    monkeypatch.setenv("JWT_SECRET", SECRET)
    expired, _ = auth.issue_token(auth.Principal("vera", "viewer"))
    assert auth.read_token(expired) is None


# ---- enforcement ------------------------------------------------------------------------------------------------------
def test_v1_needs_a_credential_but_health_and_the_login_config_do_not(secured):
    assert secured.get("/health").status_code == 200
    assert secured.get("/version").status_code == 200
    cfg = secured.get("/v1/auth/config").json()
    assert cfg["login_required"] is True and cfg["login_enabled"] is True
    for path in ("/v1/stats", "/v1/review/queue", "/v1/metrics", "/v1/auth/me"):
        assert secured.get(path).status_code == 401, path
    assert secured.post("/v1/match", json={"record": {"given_name": "Ana"}}).status_code == 401


def test_login_gives_a_working_token_and_me_reports_the_role(secured):
    r = login(secured, "rita")
    assert r.status_code == 200 and r.json()["user"] == {"username": "rita", "role": "reviewer", "display_name": None}
    me = secured.get("/v1/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).json()
    assert me["username"] == "rita"
    assert PASSWORD not in r.text


def test_wrong_password_and_unknown_user_look_the_same(secured):
    a, b = login(secured, "rita", "not the password"), login(secured, "nobody")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_five_failures_lock_the_account_even_for_the_right_password(secured, conn):
    for _ in range(auth.MAX_FAILED):
        assert login(secured, "vera", "wrong wrong wrong").status_code == 401
    assert login(secured, "vera").status_code == 401
    conn.execute("UPDATE app_user SET locked_until = now() - interval '1 second' WHERE username = 'vera'")
    assert login(secured, "vera").status_code == 200


def test_a_deactivated_account_loses_access_immediately(secured, conn):
    headers = bearer(secured, "rita")
    assert secured.get("/v1/auth/me", headers=headers).status_code == 200
    conn.execute("UPDATE app_user SET active = false WHERE username = 'rita'")
    assert secured.get("/v1/auth/me", headers=headers).status_code == 401


def test_roles_are_enforced_on_writes(secured, conn):
    record = {"given_name": "Rajesh", "family_name": "Kumar", "dob": "1978-04-09", "source_record_key": "S-1"}
    viewer, reviewer = bearer(secured, "vera"), bearer(secured, "rita")
    assert secured.post("/v1/match", json={"record": record}, headers=viewer).status_code == 200       # reading is fine
    assert secured.post("/v1/records", json=record, headers=viewer).status_code == 403
    assert secured.post("/v1/records", json=record, headers=reviewer).status_code == 201
    decision = {"record_a": 1, "record_b": 2, "verdict": "different"}
    assert secured.post("/v1/review/decisions", json=decision, headers=viewer).status_code == 403


def test_the_reviewer_of_record_is_the_account_not_the_request_body(secured, conn):
    a = secured.post("/v1/records", json={"given_name": "Ana", "family_name": "Diaz", "dob": "1980-02-03", "source_record_key": "R1"},
                     headers=bearer(secured, "rita")).json()["record_id"]
    b = secured.post("/v1/records", json={"given_name": "Bo", "family_name": "Chen", "dob": "1990-05-05", "source_record_key": "R2"},
                     headers=bearer(secured, "rita")).json()["record_id"]
    r = secured.post("/v1/review/decisions", json={"record_a": a, "record_b": b, "verdict": "different", "reviewer": "someone else"},
                     headers=bearer(secured, "rita"))
    assert r.status_code == 200
    assert conn.execute("SELECT reviewer FROM review_decision").fetchone()[0] == "rita"


def test_the_shared_api_token_still_works_and_counts_as_reviewer(conn, model, test_url, monkeypatch):
    training.register(conn, model)
    monkeypatch.setenv("API_TOKEN", "shared-token-123")
    with TestClient(create_app(database_url=test_url)) as c:
        assert c.get("/v1/stats").status_code == 401
        assert c.get("/v1/stats", headers={"X-API-Key": "shared-token-123"}).status_code == 200
        assert c.get("/v1/stats", headers={"Authorization": "Bearer shared-token-123"}).status_code == 200
        assert c.get("/v1/stats", headers={"X-API-Key": "nope"}).status_code == 401


def test_enforcement_without_a_secret_refuses_to_start(conn, test_url, monkeypatch):
    monkeypatch.setenv("AUTH_REQUIRED", "true")
    monkeypatch.delenv("JWT_SECRET", raising=False)
    monkeypatch.delenv("API_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        with TestClient(create_app(database_url=test_url)):
            pass


def test_bootstrap_admin_is_created_once(conn, model, test_url, monkeypatch):
    training.register(conn, model)
    monkeypatch.setenv("BOOTSTRAP_ADMIN_USERNAME", "root.admin")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", PASSWORD)
    for _ in range(2):
        with TestClient(create_app(database_url=test_url)):
            pass
    assert conn.execute("SELECT count(*), min(role) FROM app_user").fetchone() == (1, "admin")


# ---- request id, error shape, headers, CORS --------------------------------------------------------------------------
@pytest.fixture()
def open_client(conn, model, test_url):
    training.register(conn, model)
    with TestClient(create_app(database_url=test_url), raise_server_exceptions=False) as c:
        yield c


def test_every_response_carries_a_request_id_and_security_headers(open_client):
    r = open_client.get("/health", headers={"X-Request-ID": "abc12345-trace"})
    assert r.headers["x-request-id"] == "abc12345-trace"
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    generated = open_client.get("/health").headers["x-request-id"]
    assert len(generated) == 32
    assert open_client.get("/health", headers={"X-Request-ID": "bad id with spaces"}).headers["x-request-id"] != "bad id with spaces"


def test_an_unexpected_error_is_a_json_500_with_the_request_id_and_no_internals(open_client, monkeypatch):
    from linkage import matcher

    def boom(*a, **k):
        raise RuntimeError("secret internal detail about /srv/path")
    monkeypatch.setattr(matcher, "score_probe", boom)
    r = open_client.post("/v1/match", json={"record": {"given_name": "Ana", "family_name": "Diaz"}})
    body = r.json()
    assert r.status_code == 500 and body["detail"] == "internal error" and len(body["request_id"]) >= 8
    assert "secret" not in r.text and "/srv" not in r.text


def test_cors_allows_only_listed_origins(conn, model, test_url, monkeypatch):
    training.register(conn, model)
    monkeypatch.setenv("CORS_ORIGINS", "https://app.example.org/")
    with TestClient(create_app(database_url=test_url)) as c:
        ok = c.options("/v1/stats", headers={"Origin": "https://app.example.org", "Access-Control-Request-Method": "GET"})
        bad = c.options("/v1/stats", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "https://app.example.org"
    assert "access-control-allow-origin" not in bad.headers


def test_the_pool_serves_concurrent_requests(open_client):
    errors = []

    def hit():
        for _ in range(8):
            if open_client.get("/v1/stats").status_code != 200:
                errors.append(1)
    threads = [threading.Thread(target=hit) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors


# ---- concurrent decisions --------------------------------------------------------------------------------------------
def test_simultaneous_merge_decisions_leave_one_consistent_entity(conn, model, test_url):
    mv = training.register(conn, model)
    ids = []
    for i, (g, f, d) in enumerate([("Ana", "Diaz", date(1980, 2, 3)), ("Bo", "Chen", date(1990, 5, 5)),
                                   ("Cy", "Okafor", date(1975, 9, 9))]):
        ids.append(incremental.link_record(conn, model, make_record(f"C{i}", g, f, d), model_version_id=mv)["record_id"])
    a, b, c = ids
    barrier = threading.Barrier(2)
    errors: list[Exception] = []

    def decide(x, y):
        try:
            with db.connect(test_url, autocommit=True) as own:
                barrier.wait(timeout=10)
                incremental.apply_decision(own, x, y, "same", "tester", None, mv)
        except Exception as exc:          # noqa: BLE001
            errors.append(exc)
    t1, t2 = threading.Thread(target=decide, args=(a, b)), threading.Thread(target=decide, args=(b, c))
    t1.start(); t2.start(); t1.join(); t2.join()
    assert not errors, errors
    entities = {r for (r,) in conn.execute("SELECT DISTINCT entity_id FROM record_entity_link WHERE is_current").fetchall()}
    assert len(entities) == 1, "three records declared the same person must end in one entity"
    survivor = entities.pop()
    assert conn.execute("SELECT count(*) FROM entity WHERE merged_into IS NOT NULL").fetchone()[0] == 2
    assert conn.execute("SELECT count(*) FROM record_entity_link WHERE is_current AND entity_id = %s", (survivor,)).fetchone()[0] == 3


def test_a_crash_inside_the_chat_stream_ends_with_an_error_event_not_silence(open_client, monkeypatch):
    from linkage import config
    from linkage.assistant import agent
    monkeypatch.setattr(config, "assistant_enabled", lambda: True)

    def broken(ctx, messages):
        yield {"type": "text", "delta": "Let me look"}
        raise KeyError("internal detail that must not leak")
    monkeypatch.setattr(agent, "stream_chat", broken)
    r = open_client.post("/v1/assistant/chat", json={"messages": [{"role": "user", "content": "hello"}]})
    assert r.status_code == 200
    assert '"type": "error"' in r.text and "Something went wrong" in r.text
    assert "internal detail" not in r.text
