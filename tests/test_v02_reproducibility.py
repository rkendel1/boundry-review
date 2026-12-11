"""Runs recorded by engine 0.2 must replay identically under later engines.

The store in tests/fixtures/store-v0.2 was written by engine 0.2.0 with library
durable-representation 1.1.0. Engine changes that alter these results are
breaking changes to historical reviews.
"""

import json
import shutil
from pathlib import Path

from boundry_review.replay import replay
from boundry_review.store import Store

from detrepo import deterministic_repo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STORE = HERE / "fixtures" / "store-v0.2"


def _runs():
    return {json.loads(p.read_text())["target"]["kind"]: p.stem for p in (STORE / "runs").glob("*.json")}


def test_recorded_v02_store_verifies(tmp_path):
    s = Store(shutil.copytree(STORE, tmp_path / "s"))
    v = s.verify()
    assert v["runs"] == 2 and v["problems"] == []
    assert {r["engine"]["version"] for r in s.all()} == {"0.2.0"}


def test_recorded_v02_repository_run_replays(tmp_path):
    s = Store(shutil.copytree(STORE, tmp_path / "s"))
    run = _runs()["repository"]
    commit = deterministic_repo(tmp_path / "claims-gap", ROOT / "calibration" / "targets" / "claims-gap")
    assert commit == s.get(run)["target"]["fingerprint"]["commit"]
    r = replay(s, run, source=str(tmp_path / "claims-gap"))
    assert r["reproduced"], r["unexpected_differences"]
    assert r["target_state"] == "identical" and r["expected_differences"] == []


def test_recorded_v02_document_run_replays(tmp_path):
    s = Store(shutil.copytree(STORE, tmp_path / "s"))
    r = replay(s, _runs()["document"])
    assert r["reproduced"], r["unexpected_differences"]
