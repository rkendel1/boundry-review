"""Scope completeness and assessors that try to game the engine."""

import json
import os
import subprocess

from boundry_review import assessment as asmt
from boundry_review.engine import Inputs, evaluate
from boundry_review.targets import resolve

from conftest import GOOD_REPO, make_repo


def outcome(report, cid):
    return next(o for o in report["outcomes"] if o["criterion"] == cid)


def run(lib, target, names, *assessments):
    return evaluate(lib, lib.select(names), target, Inputs(assessments=[asmt.load(a) for a in assessments]))


# --- scope -------------------------------------------------------------------

def test_repository_cannot_establish_deployed_alerting(lib, repo, write_assessment):
    """Inspecting a repository cannot establish what the deployed service does."""
    t = repo(dict(GOOD_REPO, **{"ops/alerts.yml": "alert: HighErrorRate\nexpr: rate(errors[5m]) > 0.05\n"}))
    a = write_assessment([{"criterion": "OP-02", "status": "implemented", "confidence": "high", "summary": "alert rule in repo",
                           "evidence": [{"kind": "config", "locator": "ops/alerts.yml:1", "excerpt": "alert: HighErrorRate"}]}])
    o = outcome(run(lib, t, ["operations"], a), "OP-02")
    assert (o["status"], o["class"], o["gap_reason"]) == ("implemented", "gap", "outside_target_scope")


def test_absence_in_repo_is_not_absence_in_production(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment([{"criterion": "OP-02", "status": "missing", "summary": "no alerting config in repo",
                           "evidence": [{"kind": "config", "locator": "pyproject.toml"}]}])
    o = outcome(run(lib, t, ["operations"], a), "OP-02")
    assert (o["class"], o["gap_reason"]) == ("gap", "outside_target_scope")


def test_outside_evidence_settles_partial_scope(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment([{"criterion": "OP-02", "status": "implemented", "confidence": "high", "summary": "paging on 5xx",
                           "evidence": [{"kind": "observation", "locator": "monitoring console, alert policy 'api-5xx'",
                                         "note": "policy active, routes to on-call; last fired 2026-11-30"}]}])
    o = outcome(run(lib, t, ["operations"], a), "OP-02")
    assert o["class"] == "pass" and o["confidence"] == "medium"  # attested, not confirmed


def test_positive_weakness_in_partial_scope_is_still_a_finding(lib, repo, write_assessment):
    t = repo(dict(GOOD_REPO, **{"docs/ops.md": "Deploys are done by hand by Sam every Friday.\n"}))
    a = write_assessment([{"criterion": "OP-01", "status": "contradicted", "summary": "deploy is manual",
                           "evidence": [{"kind": "document", "locator": "docs/ops.md:1", "excerpt": "Deploys are done by hand by Sam"}]}])
    assert outcome(run(lib, t, ["operations"], a), "OP-01")["class"] == "finding"


def test_gap_reasons_distinguish_why(lib, repo, write_assessment):
    t = repo({k: v for k, v in GOOD_REPO.items() if k != "src/app.py"} | {"src/app.py": "x = 1\n"})
    a = write_assessment([{"criterion": "PR-08", "status": "unverified", "gap_reason": "inaccessible",
                           "summary": "client library source not vendored", "evidence": []}])
    r = run(lib, t, ["production-readiness"], a)
    assert outcome(r, "PR-01")["gap_reason"] == "verification_required"   # tests exist, not run
    assert outcome(r, "PR-06")["gap_reason"] == "insufficient_evidence"   # searched, nothing found
    assert outcome(r, "PR-07")["gap_reason"] == "not_examined"            # nobody looked
    assert outcome(r, "PR-08")["gap_reason"] == "inaccessible"            # assessor could not reach it
    d = r["disciplines"][0]["gaps_by_reason"]
    assert d["not_examined"] >= 1 and d["inaccessible"] == 1


def test_scope_records_what_could_not_be_seen(tmp_path):
    outside = tmp_path / "secret.txt"
    outside.write_text("outside the target\n")
    root = make_repo(tmp_path / "r", dict(GOOD_REPO, **{"img.bin": "\0\0binary"}), commit=False)
    os.symlink(outside, root / "link.txt")
    make_repo(root, {}, commit=True)
    t = resolve(str(root), tmp_path / "c")
    sc = t.describe()["scope"]
    assert "link.txt" in sc["links_leaving_target"]
    assert t.read("link.txt") is None
    assert sc["history"] == "complete"


def test_shallow_history_is_reported_as_inaccessible(lib, tmp_path):
    src = make_repo(tmp_path / "src", GOOD_REPO)
    (src / "x.txt").write_text("2\n")
    subprocess.run(["git", "-C", str(src), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(src), "-c", "user.name=u", "-c", "user.email=u@x.invalid", "commit", "-qm", "2"], check=True)
    shallow = tmp_path / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{src}", str(shallow)], check=True)
    t = resolve(str(shallow), tmp_path / "c")
    assert t.describe()["scope"]["history"] == "shallow (partial)"
    r = evaluate(lib, lib.select(["operations"]), t, Inputs(assessments=[]))
    assert outcome(r, "OP-09")["gap_reason"] == "inaccessible"


# --- adversarial assessors ---------------------------------------------------

def test_paths_cannot_escape_target(lib, repo, write_assessment, tmp_path):
    outside = tmp_path / "outside.py"
    outside.write_text("def retry_with_backoff(): pass\n")
    t = repo(GOOD_REPO)
    os.symlink(outside, t.root / "linked.py")
    subprocess.run(["git", "-C", str(t.root), "add", "linked.py"], check=True)
    t = resolve(str(t.root), tmp_path / "c")
    a = write_assessment([
        {"criterion": "AR-01", "status": "implemented", "summary": "x", "evidence": [{"kind": "source", "locator": "../outside.py"}]},
        {"criterion": "AR-02", "status": "implemented", "summary": "x", "evidence": [{"kind": "source", "locator": str(outside)}]},
        {"criterion": "AR-03", "status": "implemented", "summary": "x",
         "evidence": [{"kind": "source", "locator": "linked.py", "excerpt": "def retry_with_backoff(): pass"}]},
    ])
    r = run(lib, t, ["architecture"], a)
    for cid, why in (("AR-01", "leaves the target"), ("AR-02", "leaves the target"), ("AR-03", "inside the target")):
        o = outcome(r, cid)
        assert o["status"] == "unverified" and any(why in n for n in o["notes"]), (cid, o["notes"])


def test_equivalent_paths_are_normalised(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment([{"criterion": "AR-01", "status": "implemented", "summary": "x",
                           "evidence": [{"kind": "source", "locator": "./src//app.py:2"}]}])
    o = outcome(run(lib, t, ["architecture"], a), "AR-01")
    assert o["class"] == "pass" and o["evidence"][0]["locator"] == "src/app.py:2"


def test_trivial_excerpt_does_not_confirm(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment([{"criterion": "AR-01", "status": "implemented", "confidence": "high", "summary": "x",
                           "evidence": [{"kind": "source", "locator": "src/app.py", "excerpt": "os"}]}])
    o = outcome(run(lib, t, ["architecture"], a), "AR-01")
    assert o["evidence"][0]["provenance"] == "located" and o["confidence"] == "medium"


def test_excerpt_must_be_at_cited_lines(lib, repo, write_assessment):
    files = dict(GOOD_REPO, **{"src/big.py": "\n".join(f"x{i} = {i}" for i in range(100)) + "\nTIMEOUT_SECONDS = 30\n"})
    t = repo(files)
    a = write_assessment([{"criterion": "AR-06", "status": "implemented", "summary": "x",
                           "evidence": [{"kind": "source", "locator": "src/big.py:5", "excerpt": "TIMEOUT_SECONDS = 30"}]}])
    o = outcome(run(lib, t, ["architecture"], a), "AR-06")
    assert o["status"] == "unverified" and any("cited lines" in n for n in o["notes"])


def test_self_contradicting_assessor_is_void(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    ev = [{"kind": "source", "locator": "src/app.py"}]
    a = write_assessment([{"criterion": "AR-02", "status": "implemented", "summary": "a", "evidence": ev},
                          {"criterion": "AR-02", "status": "missing", "summary": "b", "evidence": ev}])
    r = run(lib, t, ["architecture"], a)
    assert outcome(r, "AR-02")["status"] == "unverified"
    assert sum(x["criterion"] == "AR-02" for x in r["rejected_assessment_outcomes"]) == 2


def test_gate_waved_away_as_not_applicable_is_flagged(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment([{"criterion": "AR-01", "status": "not_applicable", "summary": "stateless",
                           "evidence": [{"kind": "source", "locator": "src/app.py"}]}])
    d = run(lib, t, ["architecture"], a)["disciplines"][0]
    assert any("not applicable" in x for x in d["reasons"])


def test_malformed_items_do_not_crash(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment(["junk", {"criterion": "AR-01", "status": "implemented", "summary": 5,
                                   "evidence": ["junk", {"kind": "source"}, {"kind": "made-up", "locator": "x"}]},
                          {"criterion": "AR-02", "status": "unverified", "gap_reason": "because"}])
    r = run(lib, t, ["architecture"], a)
    assert outcome(r, "AR-01")["status"] == "unverified"
    assert any("unknown gap_reason" in n for n in outcome(r, "AR-02")["notes"])


def test_claim_in_partial_scope_is_not_a_finding(lib, repo, write_assessment):
    """A README promising backups is not evidence backups are absent: they may live in infrastructure."""
    t = repo(dict(GOOD_REPO, **{"README.md": "# Thing\n\nNightly encrypted backups with point-in-time restore.\n"}))
    a = write_assessment([{"criterion": "PR-09", "status": "designed", "summary": "claimed only",
                           "evidence": [{"kind": "document", "locator": "README.md:3", "excerpt": "Nightly encrypted backups"}]}])
    o = outcome(run(lib, t, ["production-readiness"], a), "PR-09")
    assert (o["class"], o["gap_reason"]) == ("gap", "outside_target_scope")


def test_reviewer_exclusions_are_recorded(lib, tmp_path):
    root = make_repo(tmp_path / "r", dict(GOOD_REPO, **{"fixtures/other/app.py": "@route('/healthz')\n"}))
    t = resolve(str(root), tmp_path / "c")
    t.exclude = ("fixtures/*",)
    sc = t.describe()["scope"]
    assert sc["excluded_by_reviewer"] == {"patterns": ["fixtures/*"], "files": 1}
    assert not any(f.startswith("fixtures/") for f in t.files)
