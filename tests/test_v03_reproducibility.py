"""Runs recorded by engine 0.3 with library 2.0.0 must replay identically under later engines.

tests/fixtures/store-v0.3 was written by engine 0.3.0 with durable-representation
2.0.0, before any v0.4 change:

  * claims-gap, production-readiness + security, with the 2026-12-v2 Claude assessment
  * agent-overreach, ai-systems, with the 2026-12-v2 Claude assessment
    (includes the AI-06 applicability challenge the 2.0.0 rule produced)
  * claims-gap, all disciplines, --context publicly_distributed=false
    (ai-systems is not applicable because no AI was detected: 2.0.0 semantics,
    which 2.1.0 changes; this run must keep its original result)

The v0.4 fixes (AI-06 delegation, requirements*.txt classification, absence is
not evidence) ship as library 2.1.0 data. They must not alter these runs.
"""

import json
import shutil
from pathlib import Path

from boundry_review.replay import replay
from boundry_review.store import Store

from detrepo import deterministic_repo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STORE = HERE / "fixtures" / "store-v0.3"


def _store(tmp_path):
    return Store(shutil.copytree(STORE, tmp_path / "s"))


def _runs(s):
    out = {}
    for r in s.all():
        ds = [d["id"] for d in r["disciplines"]]
        name = "agent-overreach" if ds == ["ai-systems"] else ("claims-gap-all" if len(ds) > 2 else "claims-gap")
        out[name] = r
    return out


def test_recorded_v03_store_verifies(tmp_path):
    s = _store(tmp_path)
    v = s.verify()
    assert v["runs"] == 3 and v["problems"] == []
    assert {r["engine"]["version"] for r in s.all()} == {"0.3.0"}
    assert {r["standard"]["version"] for r in s.all()} == {"2.0.0"}


def test_recorded_v03_runs_replay(tmp_path):
    s = _store(tmp_path)
    src = {name: deterministic_repo(tmp_path / name, ROOT / "calibration" / "targets" / name)
           for name in ("claims-gap", "agent-overreach")}
    for name, run in _runs(s).items():
        repo = "agent-overreach" if name == "agent-overreach" else "claims-gap"
        assert src[repo] == run["target"]["fingerprint"]["commit"]
        r = replay(s, run["run_id"], source=str(tmp_path / repo))
        assert r["reproduced"], (name, r["unexpected_differences"])
        assert r["decision"]["recorded"] == r["decision"]["replayed"]


def test_v03_semantics_preserved(tmp_path):
    """The specific 2.0.0 behaviours v0.4 corrects in 2.1.0 are still what the record says."""
    runs = _runs(_store(tmp_path))
    full = runs["claims-gap-all"]
    assert "ai-systems" in full["overall"]["not_evaluable_disciplines"]
    assert full["applicability"]["has_ai_components"]["strength"] == "absence"
    ao = runs["agent-overreach"]
    assert any(c["criterion"] == "AI-06" for c in ao.get("applicability_challenges", []))
