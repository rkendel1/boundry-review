"""Runs recorded by engine 0.4.0 with library 2.1.0 must replay identically under later engines.

tests/fixtures/store-v0.4 was written by engine 0.4.0 (commit d67e51a, run from a
worktree of that commit) with durable-representation 2.1.0, before any v0.5 change:

  * claims-gap (shown as target-1), production-readiness + security, with the
    2026-12-v0.4 Claude assessment: PR-11 and PR-18 are both findings for one false
    backup claim (the double count v0.5 corrects in 2.2.0; this record keeps it)
  * agent-overreach (target-2), ai-systems, with the 2026-12-v0.4 Claude assessment
  * claims-gap, all disciplines, --context public_source=true: DX-05 'missing' from a
    missing LICENSE file alone (2.1.0 behaviour; 2.2.0 also reads manifests and the README)

The v0.5 changes (defect identity, PR-18, DX-05, DX-10, SE-09) ship as library 2.2.0
data. They must not alter these runs.
"""

import shutil
from pathlib import Path

from boundry_review.replay import replay
from boundry_review.store import Store

from detrepo import deterministic_repo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STORE = HERE / "fixtures" / "store-v0.4"


def _store(tmp_path):
    return Store(shutil.copytree(STORE, tmp_path / "s"))


def _runs(s):
    out = {}
    for r in s.all():
        ds = [d["id"] for d in r["disciplines"]]
        out["agent-overreach" if ds == ["ai-systems"] else ("claims-gap-all" if len(ds) > 2 else "claims-gap")] = r
    return out


def test_recorded_v04_store_verifies(tmp_path):
    s = _store(tmp_path)
    v = s.verify()
    assert v["runs"] == 3 and v["problems"] == []
    assert {r["engine"]["version"] for r in s.all()} == {"0.4.0"}
    assert {r["standard"]["version"] for r in s.all()} == {"2.1.0"}


def test_recorded_v04_runs_replay(tmp_path):
    s = _store(tmp_path)
    src = {name: deterministic_repo(tmp_path / name, ROOT / "calibration" / "targets" / name)
           for name in ("claims-gap", "agent-overreach")}
    for name, run in _runs(s).items():
        repo = "agent-overreach" if name == "agent-overreach" else "claims-gap"
        assert src[repo] == run["target"]["fingerprint"]["commit"]
        r = replay(s, run["run_id"], source=str(tmp_path / repo))
        assert r["reproduced"], (name, r["unexpected_differences"])
        assert r["decision"]["recorded"] == r["decision"]["replayed"]


def test_v04_semantics_preserved(tmp_path):
    """What 2.2.0 corrects is still what the 2.1.0 record says."""
    runs = _runs(_store(tmp_path))
    cg = runs["claims-gap"]
    assert {"production-readiness/PR-11", "production-readiness/PR-18"} <= set(cg["findings"])
    assert "defects" not in cg
    full = runs["claims-gap-all"]
    dx05 = next(o for o in full["outcomes"] if o["criterion"] == "DX-05")
    assert (dx05["status"], dx05["class"]) == ("missing", "finding")
