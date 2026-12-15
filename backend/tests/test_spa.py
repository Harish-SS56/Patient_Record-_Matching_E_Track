"""The built UI is served with browser-routing support: deep links give the page, real misses stay misses."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from linkage import config
from linkage.api.app import create_app
from linkage.api.spa import is_page_request


@pytest.fixture()
def client(tmp_path, monkeypatch, test_url):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>Linkage</title><div id=root></div>", encoding="utf-8")
    (tmp_path / "assets" / "app-abc123.js").write_text("console.log(1)", encoding="utf-8")
    (tmp_path / "favicon.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")
    monkeypatch.setattr(config, "FRONTEND_DIST", tmp_path)
    with TestClient(create_app(database_url=test_url)) as c:
        yield c


@pytest.mark.parametrize("path", ["/", "/login", "/app", "/app/review", "/app/entities/42", "/some/unknown/screen"])
def test_screens_get_the_app(client, path):
    r = client.get(path)
    assert r.status_code == 200 and "<div id=root>" in r.text
    assert r.headers["cache-control"] == "no-cache"        # a new release must be picked up on the next visit


def test_a_missing_file_stays_a_404(client):
    # a script URL that no longer exists must not come back as an HTML page the browser then fails to run
    assert client.get("/assets/missing-0000.js").status_code == 404
    assert client.get("/robots.txt").status_code == 404


def test_hashed_assets_are_cached_for_a_year(client):
    r = client.get("/assets/app-abc123.js")
    assert r.status_code == 200
    assert "immutable" in r.headers["cache-control"] and "max-age=31536000" in r.headers["cache-control"]


def test_api_paths_are_never_answered_with_the_app(client):
    r = client.get("/v1/does-not-exist")
    assert r.status_code == 404 and r.headers["content-type"].startswith("application/json")
    assert client.get("/health").headers["content-type"].startswith("application/json")
    assert client.get("/version").headers["content-type"].startswith("application/json")


def test_only_reads_fall_back_to_the_app(client):
    assert client.post("/app/review", json={}).status_code in (404, 405)


def test_other_static_files_are_served(client):
    assert client.get("/favicon.svg").status_code == 200


@pytest.mark.parametrize(
    "path,method,expected",
    [("app/review", "GET", True), ("", "GET", True), ("app/review", "HEAD", True), ("app/review", "POST", False), ("v1/x", "GET", False),
     ("v1", "GET", False), ("docs", "GET", False), ("assets/x.js", "GET", False), ("a.b/c", "GET", True), ("favicon.svg", "GET", False), ("app\\review", "GET", True), ("v1\\x", "GET", False), (".", "GET", True)],
)
def test_is_page_request(path, method, expected):
    assert is_page_request(path, method) is expected
