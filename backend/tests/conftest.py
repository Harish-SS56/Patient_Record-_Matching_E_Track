"""Shared fixtures. Database tests need a PostgreSQL 17 database; point TEST_DATABASE_URL at an empty,
throw-away one (the schema is dropped and rebuilt). Without a reachable database they are skipped."""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import psycopg
import pytest

from linkage import config, db
from linkage.model import PairModel
from linkage.normalize import NormalisedRecord

TEST_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://linkage@localhost:55433/linkage_test")


def _reachable(url: str) -> bool:
    try:
        with psycopg.connect(url, connect_timeout=3):
            return True
    except psycopg.Error:
        return False


@pytest.fixture(scope="session")
def test_url() -> str:
    if not _reachable(TEST_URL):
        pytest.skip("no test database (set TEST_DATABASE_URL)")
    return TEST_URL


@pytest.fixture()
def conn(test_url):
    """A fresh, fully migrated schema for every test."""
    with db.connect(test_url, autocommit=True) as c:
        db.reset_schema(c)
        db.migrate(c)
        yield c


@pytest.fixture(scope="session")
def model() -> PairModel:
    dirs = sorted(p for p in config.ARTIFACT_DIR.glob("*") if (p / "model.txt").exists())
    if not dirs:
        pytest.skip("no trained model in backend/models (run: python -m linkage train)")
    return PairModel.load(dirs[-1])


def make_record(key: str, given: str, family: str, dob: date | None = None, *, source: str = "API", sex: str | None = None,
                phone: str | None = None, street: str | None = None, city: str | None = None,
                state: str | None = None, postal: str | None = None, suffix: str | None = None,
                prefix: str | None = None, middle: str | None = None) -> NormalisedRecord:
    from linkage.normalize import normalise
    return normalise({"key": key, "given": given, "family": family, "middle": middle, "dob": dob, "sex": sex,
                      "phone": phone, "street": street, "city": city, "state": state, "postal": postal,
                      "member_suffix": suffix, "member_prefix": prefix, "raw": {}}, source)
