"""Library 2.1.0 (engine 0.4): the v0.4 defect fixes and founder decisions.

Each behaviour is switched on by 2.1.0 data. Every test that shows a change also
shows that 2.0.0 still gives its original answer: historical runs keep their
meaning (see also test_v03_reproducibility.py).
"""

import json

from boundry_review import __version__
from boundry_review import assessment as asmt
from boundry_review.applicability import Resolver, parse_context
from boundry_review.cli import main
from boundry_review.engine import Inputs, evaluate
from boundry_review.library import library_path, load_library
from boundry_review.lint import lint
from boundry_review.store import compare

from conftest import GOOD_REPO, V2, make_repo

V21 = "durable-representation@2.1.0"
LIB20 = load_library(library_path(V2))
LIB21 = load_library(library_path(V21))

AI_SRC = "import anthropic\nclient = anthropic.Anthropic()\n"
TOOLS_SRC = AI_SRC + "TOOLS = []\nr = client.messages.create(model='m', tools=[{'name': 'x'}], messages=[])\n"
DELEGATION_SRC = "from crewai import Agent, Crew\ncrew = Crew(agents=[])\n"


def outcome(report, cid):
    return next(o for o in report["outcomes"] if o["criterion"] == cid)


def run(lib, target, names, *assessments, context=None):
    return evaluate(lib, lib.select(names), target,
                    Inputs(assessments=[asmt.load(a) for a in assessments], context=context or {}))


def ans(cid, status, ev, scope="complete", summary="x"):
    return {"criterion": cid, "status": status, "confidence": "high", "summary": summary, "scope": scope,
            "evidence": ev}


SRC_EV = [{"kind": "source", "locator": "src/app.py:1"}]


# --- versioning ------------------------------------------------------------------

def test_2_1_0_is_a_minor_release_beside_2_0_0():
    assert LIB21.standard.version == "2.1.0" and LIB20.standard.version == "2.0.0"
    assert LIB21.standard.rule("undetected_is_unknown") and not LIB20.standard.rule("undetected_is_unknown")
    assert LIB21.standard.path_kinds and not LIB20.standard.path_kinds
    # Every 2.0.0 criterion id is either still defined in 2.1.0 or retired with a replacement.
    for d in LIB20.disciplines.values():
        for c in d.criteria:
            assert LIB21.criterion(c.id) or LIB21.retired(c.id), c.id


# --- defect 2: requirements*.txt is configuration in 2.1.0, a document in 2.0.0 ----

def test_requirements_classification_is_versioned(repo, write_assessment):
    t = repo(GOOD_REPO | {"requirements.txt": "flask==3.0.0\n"})
    a = write_assessment([ans("SE-04", "implemented", [{"kind": "config", "locator": "requirements.txt:1"}])])
    old = outcome(run(LIB20, t, ["security"], a), "SE-04")
    new = outcome(run(LIB21, t, ["security"], a), "SE-04")
    ev_old = next(e for e in old["evidence"] if e["locator"].startswith("requirements.txt"))
    ev_new = next(e for e in new["evidence"] if e["locator"].startswith("requirements.txt"))
    # 2.0.0: re-derived as a document, capped at 'designed' (the original semantics, kept).
    assert ev_old["kind"] == "document" and old["status"] == "designed"
    # 2.1.0: configuration, so 'implemented' stands.
    assert ev_new["kind"] == "config" and new["status"] == "implemented"
    # The target object was reused across libraries: classification follows the library of each run.
    assert outcome(run(LIB20, t, ["security"], a), "SE-04")["status"] == "designed"


def test_path_kinds_must_name_a_known_evidence_kind(tmp_path):
    import shutil
    from boundry_review.library import LibraryError
    import pytest
    d = shutil.copytree(library_path(V21), tmp_path / "lib")
    s = (d / "standard.toml").read_text().replace('glob = "constraints*.txt"\nkind = "config"',
                                                  'glob = "constraints*.txt"\nkind = "spreadsheet"')
    (d / "standard.toml").write_text(s)
    with pytest.raises(LibraryError, match="path_kinds"):
        load_library(d)


# --- founder decision: not detecting AI is not evidence that there is none ----------

def test_no_ai_detected_is_unknown_not_not_applicable(repo):
    t = repo(GOOD_REPO)
    old = run(LIB20, t, ["ai-systems", "founder"])
    assert "ai-systems" in old["overall"]["not_evaluable_disciplines"]            # 2.0.0, unchanged
    assert outcome(old, "FR-03")["class"] == "not_applicable"
    new = run(LIB21, t, ["ai-systems", "founder"])
    assert "ai-systems" not in new["overall"]["not_evaluable_disciplines"]
    fact = new["applicability"]["has_ai_components"]
    assert fact["value"] is None and fact["strength"] == "undetected"
    ai = [o for o in new["outcomes"] if o["discipline"] == "ai-systems"]
    assert ai and all(o["class"] == "gap" and o["gap_reason"] == "applicability_unknown" for o in ai)
    assert not any(o["class"] == "finding" for o in ai)  # unknown is never a finding
    d = next(x for x in new["disciplines"] if x["id"] == "ai-systems")
    assert any("--context" in r for r in d["reasons"])
    fr3 = outcome(new, "FR-03")
    assert (fr3["class"], fr3["gap_reason"], fr3["gate_status"]) == ("gap", "applicability_unknown", "provisional")


def test_declared_absence_of_ai_settles_it(repo):
    r = run(LIB21, repo(GOOD_REPO), ["ai-systems", "founder"], context={"has_ai_components": False})
    assert "ai-systems" in r["overall"]["not_evaluable_disciplines"]
    assert outcome(r, "FR-03")["class"] == "not_applicable"
    assert r["applicability"]["has_ai_components"]["strength"] == "declared"


def test_indirect_ai_use_is_not_declared_absent(repo):
    # A model reached through a plain HTTP client at an unrecognised endpoint: not detected.
    t = repo(GOOD_REPO | {"src/summarize.py": "import requests\nr = requests.post(INTERNAL_LLM_GATEWAY, json=p)\n"})
    r = run(LIB21, t, ["ai-systems"])
    assert r["applicability"]["has_ai_components"]["value"] is None
    assert "ai-systems" not in r["overall"]["not_evaluable_disciplines"]


def test_positive_ai_evidence_still_wins_over_a_declaration(repo):
    r = run(LIB21, repo(GOOD_REPO | {"src/llm.py": AI_SRC}), ["ai-systems"], context={"has_ai_components": False})
    f = r["applicability"]["has_ai_components"]
    assert f["value"] is True and f["conflict"]


# --- defect 1: AI-06. Tool availability, delegation, authorization, execution --------

def _ai_states(r):
    return {o["criterion"]: o.get("applicability", {}).get("state") for o in r["outcomes"]}


def test_tools_without_delegation_do_not_make_delegation_apply(repo):
    t = repo(GOOD_REPO | {"src/agent.py": TOOLS_SRC})
    s = _ai_states(run(LIB21, t, ["ai-systems"]))
    assert s["AI-05"] == "applies"           # tool availability -> authorization applies
    assert s["AI-15"] == "applies"           # ... and containment of execution
    assert s["AI-17"] == "unknown"           # delegation is not implied by tools
    assert "AI-06" not in s                  # retired in 2.1.0


def test_delegation_applies_on_positive_evidence_of_delegation(repo):
    t = repo(GOOD_REPO | {"src/llm.py": AI_SRC, "src/crew.py": DELEGATION_SRC})
    r = run(LIB21, t, ["ai-systems"])
    s = _ai_states(r)
    assert s["AI-17"] == "applies"
    assert r["applicability"]["delegates_work"]["strength"] == "positive"
    assert s["AI-05"] == "unknown"           # delegation is not tool availability


def test_declared_no_delegation_leaves_authorization_and_execution_applicable(repo):
    t = repo(GOOD_REPO | {"src/agent.py": TOOLS_SRC})
    r = run(LIB21, t, ["ai-systems"], context={"delegates_work": False})
    s = _ai_states(r)
    assert outcome(r, "AI-17")["class"] == "not_applicable"
    assert s["AI-05"] == "applies" and s["AI-14"] == "applies" and s["AI-15"] == "applies"


def test_authorization_and_execution_are_separate_findings(repo, write_assessment):
    t = repo(GOOD_REPO | {"src/agent.py": TOOLS_SRC})
    a = write_assessment([
        ans("AI-05", "missing", [{"kind": "source", "locator": "src/agent.py:4"}], summary="tool result executed directly"),
        ans("AI-15", "implemented", [{"kind": "source", "locator": "src/agent.py:1"}], summary="stop control exists"),
    ])
    r = run(LIB21, t, ["ai-systems"], a)
    assert outcome(r, "AI-05")["class"] == "finding"
    assert outcome(r, "AI-15")["status"] == "implemented"  # containment does not excuse missing authorization


def test_correct_no_delegation_answer_is_accepted_in_2_1_0_and_still_rejected_in_2_0_0(repo, write_assessment):
    """The v0.3 experiment's defect, as a regression test in both directions."""
    t = repo(GOOD_REPO | {"src/agent.py": TOOLS_SRC})
    na = {"status": "not_applicable", "confidence": "high", "summary": "no work is delegated",
          "evidence": [{"kind": "source", "locator": "src/agent.py:4"}], "scope": "complete"}
    old = run(LIB20, t, ["ai-systems"], write_assessment([{"criterion": "AI-06"} | na], name="o.json"))
    assert any(c["criterion"] == "AI-06" for c in old["applicability_challenges"])     # 2.0.0 semantics kept
    new = run(LIB21, t, ["ai-systems"], write_assessment([{"criterion": "AI-17"} | na], name="n.json"))
    o = outcome(new, "AI-17")
    assert o["class"] == "not_applicable" and any("settled as not applicable by assessment" in n for n in o["notes"])
    assert not new.get("applicability_challenges")
    # Without complete inspection the same answer does not settle it.
    partial = run(LIB21, t, ["ai-systems"], write_assessment([{"criterion": "AI-17"} | na | {"scope": "partial"}],
                                                              name="p.json"))
    assert outcome(partial, "AI-17")["gap_reason"] == "applicability_unknown"
    # Answering the retired id is redirected, not silently applied.
    old_id = run(LIB21, t, ["ai-systems"], write_assessment([{"criterion": "AI-06"} | na], name="x.json"))
    assert any("retired" in x["reason"] and "AI-17" in x["reason"] for x in old_id["rejected_assessment_outcomes"])


def test_delegation_patterns_do_not_match_this_repository():
    from boundry_review.applicability import delegates_work
    from boundry_review.targets import resolve
    import pathlib
    root = pathlib.Path(__file__).resolve().parent.parent
    t = resolve(str(root), root / ".boundry-review-cache-unused")
    t.exclude = ("tests/*",)
    assert delegates_work(t).value is not True


# --- founder decision: backups -------------------------------------------------------

DB_REPO = GOOD_REPO | {"src/db.py": "import sqlite3\nconn = sqlite3.connect('app.db')\n"}


def test_infrastructure_backups_cannot_be_refuted_from_a_repository(repo, write_assessment):
    t = repo(DB_REPO)
    for status in ("missing", "contradicted", "partial"):
        a = write_assessment([ans("PR-19", status, SRC_EV, summary="no backup config in repo")], name=f"{status}.json")
        o = outcome(run(LIB21, t, ["production-readiness"], a, context={"is_deployed_service": True}), "PR-19")
        assert (o["class"], o["gap_reason"]) == ("gap", "outside_target_scope"), status


def test_infrastructure_backups_can_be_established_by_infrastructure_code(repo, write_assessment):
    t = repo(DB_REPO | {"infra/db.tf": "resource \"aws_db_instance\" \"x\" {\n  backup_retention_period = 7\n}\n"})
    a = write_assessment([ans("PR-19", "implemented", [{"kind": "config", "locator": "infra/db.tf:2"}])])
    o = outcome(run(LIB21, t, ["production-readiness"], a), "PR-19")
    assert o["class"] == "pass"


def test_application_backup_claim_refuted_by_complete_inspection_is_a_finding(repo, write_assessment):
    t = repo(DB_REPO | {"README.md": "# Thing\n\nThe app backs up its database every night.\n"})
    a = write_assessment([ans("PR-18", "contradicted", [
        {"kind": "document", "locator": "README.md:3", "excerpt": "The app backs up its database every night."},
        {"kind": "source", "locator": "src/db.py:2"}], summary="claimed backup job does not exist")])
    o = outcome(run(LIB21, t, ["production-readiness"], a), "PR-18")
    assert (o["status"], o["class"]) == ("contradicted", "finding")


def test_backups_not_the_applications_job_is_an_accepted_answer(repo, write_assessment):
    a = write_assessment([ans("PR-18", "not_applicable", [{"kind": "config", "locator": "pyproject.toml:1"}],
                              summary="managed database; the platform backs it up")])
    r = run(LIB21, repo(DB_REPO), ["production-readiness"], a)
    assert outcome(r, "PR-18")["class"] == "not_applicable"
    assert not r.get("applicability_challenges")


def test_pr16_is_retired_with_lineage(repo, write_assessment):
    a = write_assessment([ans("PR-16", "missing", SRC_EV)])
    r = run(LIB21, repo(DB_REPO), ["production-readiness"], a)
    rej = next(x for x in r["rejected_assessment_outcomes"] if x["criterion"] == "PR-16")
    assert all(i in rej["reason"] for i in ("PR-18", "PR-19", "PR-20"))
    assert LIB21.retired("PR-09")["replaced_by"] == ["PR-15", "PR-18", "PR-19", "PR-20", "PR-17"]


# --- founder decision: distribution is not assumed ----------------------------------

def test_distribution_unknown_is_a_gap_not_a_license_finding(repo):
    t = repo({k: v for k, v in GOOD_REPO.items() if k != "LICENSE"} |
             {"README.md": "# Thing\n\nUse it to keep your accounting ledger.\n"})
    r = run(LIB21, t, ["dx", "security"])
    for cid in ("DX-05", "DX-07", "DX-10", "SE-09"):
        o = outcome(r, cid)
        assert (o["class"], o["gap_reason"]) == ("gap", "applicability_unknown"), cid


def test_release_workflow_establishes_distribution_and_the_license_requirement(repo):
    t = repo({k: v for k, v in GOOD_REPO.items() if k != "LICENSE"} |
             {".github/workflows/release.yml": "on: push\njobs:\n  r:\n    steps:\n      - uses: softprops/action-gh-release@v2\n"})
    r = run(LIB21, t, ["dx"])
    assert outcome(r, "DX-05")["class"] == "finding"
    assert outcome(r, "DX-07")["applicability"]["state"] == "applies"
    assert outcome(r, "DX-10")["applicability"]["state"] == "unknown"   # a release is not public source


def test_internal_only_makes_distribution_criteria_not_applicable(repo):
    r = run(LIB21, repo(GOOD_REPO), ["dx", "security"], context={"internal_only": True})
    for cid in ("DX-05", "DX-07", "SE-09"):
        assert outcome(r, cid)["class"] == "not_applicable", cid


def test_private_package_alone_does_not_settle_distribution(repo):
    t = repo(GOOD_REPO | {"package.json": json.dumps({"name": "x", "private": True})})
    res = Resolver(t, {}, undetected_is_unknown=True)
    assert res.fact("published_package")["value"] is False
    assert res.fact("publicly_available")["value"] is None


def test_context_accepts_new_and_composite_predicates():
    assert parse_context(["public_source=true", "publicly_available=false", "delegates_work=no"]) == {
        "public_source": True, "publicly_available": False, "delegates_work": False}


# --- founder decision: provisional gates ------------------------------------------------

def test_provisional_gates_are_visible(repo, tmp_path, capsys):
    root = make_repo(tmp_path / "r", {k: v for k, v in GOOD_REPO.items() if k != "tests/test_app.py"})
    assert main(["run", "production-readiness,dx", str(root), "--store", str(tmp_path / "s"), "--no-save",
                 "--format", "json"]) in (2, 3)
    r = json.loads(capsys.readouterr().out)
    for cid in ("PR-01", "DX-01"):
        assert outcome(r, cid)["gate_status"] == "provisional"
    pr = next(d for d in r["disciplines"] if d["id"] == "production-readiness")
    assert any("PR-01 (provisional gate)" in x for x in pr["reasons"])
    assert any("provisional gate(s) affect this decision" in x for x in pr["reasons"])
    assert main(["run", "production-readiness", str(root), "--store", str(tmp_path / "s"), "--no-save"]) in (2, 3)
    assert "GATE, provisional" in capsys.readouterr().out
    # 2.0.0 reports keep their shape: no gate_status key.
    old = run(LIB20, repo(GOOD_REPO), ["production-readiness"])
    assert "gate_status" not in outcome(old, "PR-01")


def test_test_suite_gate_does_not_apply_without_source_code(repo):
    t = repo({"README.md": "# Notes\n", "docs/plan.md": "plan\n"})
    r = run(LIB21, t, ["production-readiness", "dx"])
    assert outcome(r, "PR-01")["class"] == "not_applicable"
    assert outcome(r, "DX-01")["class"] == "not_applicable"


# --- external scope -------------------------------------------------------------------

def test_encryption_at_rest_is_external_and_in_transit_is_not(repo, write_assessment):
    t = repo(DB_REPO)
    a = write_assessment([ans("SE-14", "missing", SRC_EV), ans("SE-13", "missing", SRC_EV)])
    r = run(LIB21, t, ["security"], a)
    assert outcome(r, "SE-14")["gap_reason"] == "outside_target_scope"
    assert outcome(r, "SE-13")["class"] == "finding"


# --- compound review --------------------------------------------------------------------

def test_no_unreviewed_compound_criteria_and_splits_keep_lineage():
    kinds = {(x["kind"], tuple(x["criteria"])) for x in lint(LIB21)}
    assert not any(k == "possible_compound" for k, _ in kinds)
    assert {c[0] for k, c in kinds if k == "compound_reviewed"} == {"AI-07", "AI-09", "OP-05", "OP-08", "PR-08"}
    lineage = {"AI-01": ["AI-20", "AI-21"], "AI-06": ["AI-17"], "AI-12": ["AI-18", "AI-19"],
               "AR-02": ["AR-10", "AR-11"], "SE-11": ["SE-13", "SE-14"], "PR-16": ["PR-18", "PR-19", "PR-20"]}
    for old, new in lineage.items():
        assert LIB21.retired(old)["replaced_by"] == new, old
        assert LIB20.criterion(old) is not None  # still defined, unchanged, in 2.0.0


def test_compare_across_versions_maps_retired_criteria(repo):
    t = repo(GOOD_REPO)
    old = run(LIB20, t, ["architecture"])
    new = run(LIB21, t, ["architecture"])
    c = compare(old, new)
    r = next(x for x in c["retired"] if x["id"] == "architecture/AR-02")
    assert [x["id"] for x in r["replaced_by"]] == ["architecture/AR-10", "architecture/AR-11"]
    assert any("2.0.0 -> 2.1.0" in w for w in c["warnings"])


# --- replay of 2.1.0 runs -----------------------------------------------------------------

def test_2_1_0_runs_replay_with_context_and_assessments(tmp_path, capsys):
    root = make_repo(tmp_path / "r", GOOD_REPO | {"src/agent.py": TOOLS_SRC, "requirements.txt": "flask==3.0.0\n"})
    a = tmp_path / "a.json"
    a.write_text(json.dumps({"schema": "boundry-review/assessment@1",
                             "assessor": {"id": "t", "kind": "agent", "family": "test"}, "target": {"fingerprint": None},
                             "outcomes": [{"criterion": "AI-17", "status": "not_applicable", "confidence": "high",
                                           "summary": "no work is delegated", "scope": "complete",
                                           "evidence": [{"kind": "source", "locator": "src/agent.py:4"}]},
                                          {"criterion": "SE-04", "status": "implemented", "confidence": "high",
                                           "summary": "pinned", "scope": "complete",
                                           "evidence": [{"kind": "config", "locator": "requirements.txt:1"}]}]}))
    store = str(tmp_path / "s")
    main(["run", "all", str(root), "--store", store, "--assessment", str(a), "--context", "public_source=true",
          "--library", V21, "--format", "json"])
    r = json.loads(capsys.readouterr().out)
    assert r["standard"]["version"] == "2.1.0" and r["engine"]["version"] == __version__
    assert outcome(r, "AI-17")["class"] == "not_applicable"
    assert main(["replay", r["run_id"], "--store", store, "--format", "json"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["reproduced"] and not rep["unexpected_differences"]
