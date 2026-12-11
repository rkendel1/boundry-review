"""Library 2.0.0: ownership, applicability, status semantics, outcomes, retired ids, new checks.

Every behavior here is switched on by library data. The 1.1.0 tests elsewhere
prove the same engine still reproduces 1.1.0 results.
"""

import json
import shutil
import subprocess

import pytest

from boundry_review import assessment as asmt
from boundry_review.applicability import parse_context
from boundry_review.cli import main
from boundry_review.engine import Inputs, evaluate
from boundry_review.library import LibraryError, available_libraries, library_path, load_library
from boundry_review.store import compare

from conftest import GOOD_REPO, V11, V2, make_repo

FAKE_KEY = "AKIA" + "ABCDEFGHIJKLMNOP"


def outcome(report, cid):
    return next(o for o in report["outcomes"] if o["criterion"] == cid)


def run(lib, target, names, *assessments, context=None):
    return evaluate(lib, lib.select(names), target,
                    Inputs(assessments=[asmt.load(a) for a in assessments], context=context or {}))


# --- versions ------------------------------------------------------------------

def test_both_versions_ship_and_default_is_latest():
    versions = [v for n, v, _ in available_libraries() if n == "durable-representation"]
    assert versions == ["1.1.0", "2.0.0", "2.1.0", "2.2.0"]
    assert load_library().standard.version == "2.2.0"
    assert load_library(library_path(V2)).standard.version == "2.0.0"
    assert load_library(library_path(V11)).standard.version == "1.1.0"
    with pytest.raises(LibraryError):
        library_path("durable-representation@9.9.9")


def test_v2_has_the_new_principle(lib2):
    statements = [p["statement"] for p in lib2.standard.principles]
    assert "An evaluation system must be capable of finding its own standards inadequate." in statements
    defs = {s["id"]: s["definition"] for s in lib2.standard.raw["statuses"]}
    assert defs["missing"] == "The required capability does not exist, based on adequate inspection."
    assert defs["not_applicable"] == "The requirement demonstrably does not apply."
    assert "applicability_unknown" in lib2.standard.gap_reasons


# --- ownership -----------------------------------------------------------------

def test_lens_is_evaluated_through_its_owner_even_when_owner_discipline_not_selected(lib2, repo):
    t = repo(dict(GOOD_REPO, **{"config.py": f"KEY = '{FAKE_KEY}'\n"}))
    r = run(lib2, t, ["production-readiness"])
    o = outcome(r, "PR-04")
    assert o["owner"] == "SE-01" and o["status"] == "contradicted" and o["class"] == "finding"
    assert o["gate"] and o["severity"] == "critical" and o["title"] == "No secrets in source control"
    assert r["overall"]["decision"] == "blocked"


def test_one_fact_is_one_distinct_finding(lib2, repo):
    t = repo(dict(GOOD_REPO, **{"config.py": f"KEY = '{FAKE_KEY}'\n"}))
    r = run(lib2, t, ["production-readiness", "security"])
    assert {"production-readiness/PR-04", "security/SE-01"} <= set(r["findings"])
    group = next(g for g in r["distinct_findings"] if g["owner"] == "SE-01")
    assert sorted(group["outcomes"]) == ["production-readiness/PR-04", "security/SE-01"]
    assert len(r["distinct_findings"]) == len(r["findings"]) - 1


def test_assessor_answers_the_owner_not_the_lens(lib2, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment([
        {"criterion": "PR-14", "status": "implemented", "confidence": "high", "summary": "x",
         "evidence": [{"kind": "source", "locator": "src/app.py:1"}]},
        {"criterion": "OP-06", "status": "partial", "confidence": "medium", "summary": "rollback documented only for db",
         "evidence": [{"kind": "source", "locator": "src/app.py:1"}]},
    ])
    r = run(lib2, t, ["production-readiness"], a, context={"is_deployed_service": True})
    rej = {x["criterion"]: x["reason"] for x in r["rejected_assessment_outcomes"]}
    assert "lens on OP-06" in rej["PR-14"]
    assert outcome(r, "PR-14")["status"] == "partial"  # the owner's answer, shown through the lens


@pytest.mark.parametrize("bad,message", [
    ('id = "PR-04"\nref = "XX-99"', "ref to unknown criterion"),
    ('id = "PR-04"\nref = "PR-14"', "itself a reference"),
])
def test_bad_references_are_rejected(tmp_path, bad, message):
    lib = tmp_path / "lib"
    shutil.copytree(library_path(V2), lib)
    f = lib / "disciplines" / "production-readiness.toml"
    text = f.read_text()
    f.write_text(text.replace('id = "PR-04"\nref = "SE-01"', bad))
    with pytest.raises(LibraryError) as e:
        load_library(lib)
    assert message in str(e.value)


def test_outcome_criteria_must_pass_only_at_verified(tmp_path):
    lib = tmp_path / "lib"
    shutil.copytree(library_path(V2), lib)
    f = lib / "disciplines" / "production-readiness.toml"
    f.write_text(f.read_text().replace('title = "A restore has been performed"\nquestion = "Has data actually been restored from backup, recently, and did it work?"\ndimension = "data"\nseverity = "high"\npass_at = "verified"',
                                       'title = "A restore has been performed"\nquestion = "Has data actually been restored from backup, recently, and did it work?"\ndimension = "data"\nseverity = "high"\npass_at = "implemented"'))
    with pytest.raises(LibraryError, match="must pass only at 'verified'"):
        load_library(lib)


def test_retired_ids_cannot_be_reused(tmp_path):
    lib = tmp_path / "lib"
    shutil.copytree(library_path(V2), lib)
    f = lib / "disciplines" / "production-readiness.toml"
    f.write_text(f.read_text().replace('id = "PR-16"', 'id = "PR-09"').replace('"PR-15", "PR-16", "PR-17"', '"PR-15", "PR-17"')
                 .replace('outcome_of = ["PR-16"]', 'outcome_of = ["PR-09"]'))
    with pytest.raises(LibraryError, match="still defined"):
        load_library(lib)


# --- applicability -----------------------------------------------------------------

def test_no_dependencies_makes_dependency_criteria_not_applicable(lib2, repo):
    r = run(lib2, repo(GOOD_REPO), ["security"])
    o = outcome(r, "SE-04")
    assert (o["class"], o["source"]) == ("not_applicable", "applicability")
    assert r["applicability"]["has_dependencies"]["value"] is False
    assert r["applicability"]["has_dependencies"]["evidence"][0]["locator"] == "pyproject.toml"


def test_unknown_applicability_is_never_a_finding_and_never_converts_to_pass(lib2, repo):
    files = {k: v for k, v in GOOD_REPO.items() if k != "LICENSE"}
    r = run(lib2, repo(files), ["dx"])
    o = outcome(r, "DX-05")
    assert (o["status"], o["class"], o["gap_reason"]) == ("missing", "gap", "applicability_unknown")
    assert r["applicability"]["publicly_distributed"]["value"] is None


def test_unknown_applicability_keeps_a_pass(lib2, repo):
    o = outcome(run(lib2, repo(GOOD_REPO), ["dx"]), "DX-05")
    assert (o["status"], o["class"]) == ("implemented", "pass")


def test_declared_context_settles_applicability(lib2, repo):
    files = {k: v for k, v in GOOD_REPO.items() if k != "LICENSE"}
    t = repo(files)
    private = outcome(run(lib2, t, ["dx"], context={"publicly_distributed": False}), "DX-05")
    public = outcome(run(lib2, t, ["dx"], context={"publicly_distributed": True}), "DX-05")
    assert private["class"] == "not_applicable"
    assert (public["status"], public["class"]) == ("missing", "finding")


def test_declaration_never_overrides_positive_evidence(lib2, repo):
    t = repo(dict(GOOD_REPO, **{".github/workflows/release.yml": "jobs:\n  p:\n    steps:\n      - uses: pypa/gh-action-pypi-publish@release/v1\n"}))
    r = run(lib2, t, ["dx"], context={"publicly_distributed": False})
    fact = r["applicability"]["publicly_distributed"]
    assert fact["value"] is True and fact["declared"] is False and "evidence is kept" in fact["conflict"]
    assert outcome(r, "DX-05")["class"] != "not_applicable"


def test_ai_discipline_does_not_penalize_products_without_ai(lib2, repo):
    t = repo(GOOD_REPO)
    r = run(lib2, t, ["dx", "ai-systems"])
    ai = next(d for d in r["disciplines"] if d["id"] == "ai-systems")
    assert ai["evaluable"] is False and "has_ai_components is false" in ai["reasons"][0]
    assert r["overall"]["not_evaluable_disciplines"] == ["ai-systems"]
    assert r["applicability"]["has_ai_components"]["strength"] == "absence"
    alone = run(lib2, t, ["dx"])
    assert r["overall"]["decision"] == alone["overall"]["decision"]


AGENT_REPO = dict(GOOD_REPO, **{
    "src/agent.py": "import anthropic\n\nclient = anthropic.Anthropic()\n\ndef act(msg):\n"
                    "    return client.messages.create(model=MODEL, tools=[SEND_EMAIL], messages=[msg])\n",
})


def test_ai_product_is_evaluated_and_security_lens_applies(lib2, repo):
    r = run(lib2, repo(AGENT_REPO), ["security", "ai-systems"])
    assert r["applicability"]["has_ai_components"]["value"] is True
    assert r["applicability"]["has_agent_tools"]["value"] is True
    ai = next(d for d in r["disciplines"] if d["id"] == "ai-systems")
    assert ai["evaluable"] and ai["decision"] == "undetermined"
    se07 = outcome(r, "SE-07")
    assert se07["owner"] == "AI-05" and se07["class"] == "gap"


def test_declared_ai_overrides_an_inference_from_absence(lib2, repo):
    r = run(lib2, repo(GOOD_REPO), ["ai-systems"], context={"has_ai_components": True})
    assert r["applicability"]["has_ai_components"]["strength"] == "declared"
    assert next(d for d in r["disciplines"] if d["id"] == "ai-systems")["evaluable"]


def test_document_mentioning_llm_is_ai_enabled(lib2, tmp_path):
    from boundry_review.targets import resolve
    doc = tmp_path / "plan.md"
    doc.write_text("# Plan\n\nWe route support tickets with an LLM and let an AI agent draft replies.\n")
    r = run(lib2, resolve(str(doc), tmp_path / "c"), ["ai-systems"])
    assert r["applicability"]["has_ai_components"]["value"] is True


def test_assessor_cannot_override_deterministic_applicability(lib2, repo, write_assessment):
    t = repo(dict(GOOD_REPO, **{"requirements.txt": "flask\n"}))
    a = write_assessment([{"criterion": "SE-04", "status": "not_applicable", "confidence": "high",
                           "summary": "internal tool, nobody updates it",
                           "evidence": [{"kind": "config", "locator": "requirements.txt:1"}]}])
    r = run(lib2, t, ["security"], a)
    o = outcome(r, "SE-04")
    assert (o["status"], o["class"]) == ("missing", "finding")
    assert r["applicability_challenges"][0]["criterion"] == "SE-04"
    assert any("recorded as a challenge" in x["reason"] for x in r["rejected_assessment_outcomes"])


def test_assessor_outcome_on_a_not_applicable_criterion_is_rejected(lib2, repo, write_assessment):
    a = write_assessment([{"criterion": "SE-04", "status": "missing", "confidence": "high", "summary": "no dependabot",
                           "scope": "complete", "evidence": [{"kind": "config", "locator": "pyproject.toml:1"}]}])
    r = run(lib2, repo(GOOD_REPO), ["security"], a)
    assert outcome(r, "SE-04")["class"] == "not_applicable"
    assert any("not applicable by deterministic rule" in x["reason"] for x in r["rejected_assessment_outcomes"])


def test_context_parsing():
    assert parse_context(["publicly_distributed=false", "has_ai_components=yes"]) == \
        {"publicly_distributed": False, "has_ai_components": True}
    for bad in (["nonsense=true"], ["publicly_distributed"], ["publicly_distributed=maybe"]):
        with pytest.raises(ValueError):
            parse_context(bad)


# --- status semantics, ambiguous and conflicting evidence ---------------------------

SRC_EV = [{"kind": "source", "locator": "src/app.py:2", "excerpt": "PORT = os.environ.get('PORT')"}]


def test_missing_needs_adequate_inspection(lib, lib2, repo, write_assessment):
    t = repo(GOOD_REPO)
    partial_look = write_assessment([{"criterion": "AR-07", "status": "missing", "confidence": "high", "scope": "partial",
                                      "summary": "no audit trail seen", "evidence": SRC_EV}], name="p.json")
    full_look = write_assessment([{"criterion": "AR-07", "status": "missing", "confidence": "high", "scope": "complete",
                                   "summary": "no audit trail anywhere", "evidence": SRC_EV}], name="f.json")
    o = outcome(run(lib2, t, ["architecture"], partial_look), "AR-07")
    assert (o["status"], o["class"], o["gap_reason"]) == ("unverified", "gap", "insufficient_evidence")
    assert any("adequate inspection" in n for n in o["notes"])
    assert outcome(run(lib2, t, ["architecture"], full_look), "AR-07")["status"] == "missing"
    # 1.1.0 has no such rule: its results are unchanged.
    assert outcome(run(lib, t, ["architecture"], partial_look), "AR-07")["status"] == "missing"


def test_designed_needs_documented_intent(lib2, repo, write_assessment):
    t = repo(GOOD_REPO)
    no_doc = write_assessment([{"criterion": "AR-07", "status": "designed", "confidence": "medium",
                                "summary": "planned", "evidence": SRC_EV}], name="a.json")
    doc = write_assessment([{"criterion": "AR-07", "status": "designed", "confidence": "medium", "summary": "planned",
                             "evidence": [{"kind": "document", "locator": "README.md:3",
                                           "excerpt": "Install: pip install thing"}]}], name="b.json")
    assert outcome(run(lib2, t, ["architecture"], no_doc), "AR-07")["status"] == "unverified"
    assert outcome(run(lib2, t, ["architecture"], doc), "AR-07")["status"] == "designed"


def test_conflicting_assessors_keep_the_lower_status_and_the_dissent(lib2, repo, write_assessment):
    t = repo(GOOD_REPO)
    hi = write_assessment([{"criterion": "AR-07", "status": "implemented", "confidence": "high", "summary": "history kept",
                            "evidence": SRC_EV}], name="hi.json", assessor="one")
    lo = write_assessment([{"criterion": "AR-07", "status": "partial", "confidence": "high", "summary": "only some",
                            "evidence": SRC_EV}], name="lo.json", assessor="two")
    o = outcome(run(lib2, t, ["architecture"], hi, lo), "AR-07")
    assert o["status"] == "partial" and o["dissent"] == [{"by": "assessment:one", "status": "implemented"}]


def test_ambiguous_evidence_that_supports_nothing_stays_unverified(lib2, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment([{"criterion": "AR-07", "status": "implemented", "confidence": "high", "summary": "x",
                           "evidence": [{"kind": "source", "locator": "src/app.py:2", "excerpt": "audit_log.append(event)"}]}])
    o = outcome(run(lib2, t, ["architecture"], a), "AR-07")
    assert (o["status"], o["class"]) == ("unverified", "gap")


def test_conflicting_evidence_cannot_override_a_deterministic_contradiction(lib2, repo, write_assessment):
    t = repo(dict(GOOD_REPO, **{"config.py": f"KEY = '{FAKE_KEY}'\n"}))
    a = write_assessment([{"criterion": "SE-01", "status": "verified", "confidence": "high", "summary": "scanner is clean",
                           "evidence": [{"kind": "external", "locator": "scanner report", "note": "0 findings"}]}])
    o = outcome(run(lib2, t, ["security"], a), "SE-01")
    assert o["status"] == "contradicted" and o["dissent"]


# --- capability vs outcome ------------------------------------------------------------

def test_outcome_demonstrated_while_capability_missing_is_an_inconsistency(lib2, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment([
        {"criterion": "PR-08", "status": "missing", "confidence": "high", "scope": "complete", "summary": "no timeouts",
         "evidence": SRC_EV},
        {"criterion": "OP-07", "status": "verified", "confidence": "high", "summary": "drill passed",
         "evidence": [{"kind": "observation", "locator": "chaos drill 2026-11", "note": "API down, app degraded"}]},
    ])
    r = run(lib2, t, ["production-readiness", "operations"], a)
    assert outcome(r, "OP-07")["kind"] == "outcome"
    assert r["inconsistencies"][0]["capability"] == "production-readiness/PR-08"


def test_capability_present_does_not_establish_outcome(lib2, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment([{"criterion": "OP-07", "status": "implemented", "confidence": "high", "summary": "timeouts exist",
                           "evidence": SRC_EV}])
    o = outcome(run(lib2, t, ["operations"], a), "OP-07")
    assert (o["class"], o["gap_reason"]) == ("gap", "verification_required")


# --- founder: FR-02 flags, does not block ---------------------------------------------

def test_unevidenced_demand_is_flagged_not_blocking(lib, lib2, tmp_path):
    from boundry_review.targets import resolve
    doc = tmp_path / "proposal.md"
    doc.write_text("# Clinic intake\n\nDental clinics lose six hours a week to intake. We have strong demand from 40 clinics.\n")
    t = resolve(str(doc), tmp_path / "c")
    claim = tmp_path / "a.json"
    claim.write_text(json.dumps({"schema": "boundry-review/assessment@1", "assessor": {"id": "x"}, "outcomes": [
        {"criterion": "FR-02", "status": "designed", "confidence": "high", "summary": "demand asserted, no record",
         "evidence": [{"kind": "document", "locator": "proposal.md:3", "excerpt": "We have strong demand from 40 clinics."}]}]}))
    v1 = run(lib, t, ["founder"], claim)
    v2 = run(lib2, t, ["founder"], claim)
    assert outcome(v1, "FR-02")["gate"] and "FR-02" in " ".join(v1["disciplines"][0]["reasons"])
    o = outcome(v2, "FR-02")
    assert not o["gate"] and o["class"] == "finding" and o["status_labels"]["designed"] == "hypothesized"
    assert "FR-02" not in " ".join(r for r in v2["disciplines"][0]["reasons"] if "gate" in r)


# --- retired ids -----------------------------------------------------------------------

def test_retired_criterion_answer_is_redirected(lib2, repo, write_assessment):
    a = write_assessment([{"criterion": "PR-09", "status": "missing", "confidence": "high", "summary": "x",
                           "evidence": SRC_EV}])
    r = run(lib2, repo(GOOD_REPO), ["production-readiness"], a)
    reason = next(x["reason"] for x in r["rejected_assessment_outcomes"] if x["criterion"] == "PR-09")
    assert "retired" in reason and "PR-15, PR-16, PR-17" in reason


def test_compare_maps_retired_criteria(lib, lib2, repo):
    t = repo(GOOD_REPO)
    old = run(lib, t, ["production-readiness"])
    new = run(lib2, t, ["production-readiness"])
    c = compare(old, new)
    pr09 = next(x for x in c["retired"] if x["id"] == "production-readiness/PR-09")
    assert [x["id"] for x in pr09["replaced_by"]] == ["production-readiness/PR-15", "production-readiness/PR-16",
                                                      "production-readiness/PR-17"]
    assert any("standard changed 1.1.0 -> 2.0.0" in w for w in c["warnings"])


# --- new check types ----------------------------------------------------------------------

@pytest.mark.parametrize("ci,status", [
    (None, "missing"),
    ("on: push\njobs:\n  l:\n    steps:\n      - run: flake8 .\n", "partial"),
    ("on: push\njobs:\n  t:\n    steps:\n      - run: python -m pytest -q\n", "implemented"),
    ("on: push\njobs:\n  t:\n    steps:\n      - run: ./scripts/ci.sh\n", "unverified"),
])
def test_ci_runs_tests(lib2, repo, ci, status):
    files = {k: v for k, v in GOOD_REPO.items() if not k.startswith(".github")}
    if ci:
        files[".github/workflows/ci.yml"] = ci
    assert outcome(run(lib2, repo(files), ["production-readiness"]), "PR-02")["status"] == status


@pytest.mark.parametrize("req,status", [
    ("flask\nrequests>=2\n", "missing"),
    ("flask==3.0.0\nrequests==2.32.3  # pinned\n", "implemented"),
    ("flask==3.0.0\nrequests\n", "missing"),
])
def test_dependency_pinning_reads_requirements(lib2, repo, req, status):
    files = {k: v for k, v in GOOD_REPO.items() if k != "pyproject.toml"}
    files["requirements.txt"] = req
    o = outcome(run(lib2, repo(files), ["production-readiness"], context={"is_deployed_service": True}), "PR-03")
    assert o["status"] == status
    if status == "missing":
        assert any(e["locator"].startswith("requirements.txt:") for e in o["evidence"])


# --- challenges and severity opinions ----------------------------------------------------------

def test_challenges_and_severity_opinions_are_recorded_never_applied(lib2, repo, tmp_path):
    t = repo(GOOD_REPO)
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"schema": "boundry-review/assessment@1", "assessor": {"id": "critic"},
                             "outcomes": [{"criterion": "AR-07", "status": "partial", "confidence": "high",
                                           "summary": "some history", "severity_opinion": "high", "evidence": SRC_EV}],
                             "challenges": [{"criterion": "AR-05", "kind": "unanswerable",
                                             "rationale": "'demonstrated need' has no test"}]}))
    r = run(lib2, t, ["architecture"], p)
    o = outcome(r, "AR-07")
    assert o["severity"] == "medium" and o["severity_opinions"] == [{"by": "assessment:critic", "severity": "high"}]
    assert r["challenges"] == [{"assessor": "critic", "criterion": "AR-05", "kind": "unanswerable",
                                "rationale": "'demonstrated need' has no test", "proposed": None}]


# --- CLI, map, replay ---------------------------------------------------------------------------

def test_map_command(capsys):
    assert main(["map", "--format", "json", "--library", V2]) == 0
    m = json.loads(capsys.readouterr().out)
    owners = {o["capability"]: o for o in m["owners"]}
    assert owners["secrets-excluded-from-source"]["lenses"] == ["PR-04"]
    assert {r["id"] for r in m["retired"]} == {"PR-09", "PR-10", "SE-06", "OP-03", "OP-09", "CX-04", "CX-09"}
    assert main(["map"]) == 0 and "## Lenses" in capsys.readouterr().out


def test_v2_run_with_context_replays(tmp_path, capsys):
    repo = make_repo(tmp_path / "r", {k: v for k, v in GOOD_REPO.items() if k != "LICENSE"})
    store = str(tmp_path / "s")
    assert main(["run", "dx,security", str(repo), "--store", store, "--context", "publicly_distributed=true",
                 "--library", V2, "--format", "json"]) == 3
    r = json.loads(capsys.readouterr().out)
    assert r["options"]["context"] == {"publicly_distributed": True}
    assert outcome(r, "DX-05")["class"] == "finding"
    assert main(["replay", r["run_id"], "--store", store, "--format", "json"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["reproduced"] and not rep["unexpected_differences"]


def test_bad_context_is_a_usage_error(tmp_path):
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    assert main(["run", "dx", str(repo), "--store", str(tmp_path / "s"), "--context", "bogus=true"]) == 64


def test_brief_asks_owner_once_and_lists_lenses(tmp_path, capsys):
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    assert main(["brief", "production-readiness,operations", str(repo), "--store", str(tmp_path / "s"),
                 "--format", "json", "--context", "is_deployed_service=true"]) == 0
    b = json.loads(capsys.readouterr().out)
    ids = [i["criterion"] for i in b["criteria"]]
    assert "PR-14" not in ids and ids.count("OP-06") == 1
    assert next(i for i in b["criteria"] if i["criterion"] == "OP-06")["lenses"][0]["criterion"] == "PR-14"
    assert b["status_rules"] and "challenges" in b["response_skeleton"]


def test_lint_reports_possible_compound_criteria(lib2):
    from boundry_review.lint import lint
    items = lint(lib2)
    assert any(i["kind"] == "possible_compound" and i["criteria"] == ["PR-08"] for i in items)
    assert not any(i["kind"] == "duplicate_check" and {"PR-04", "SE-01"} <= set(i["criteria"]) for i in items)


def test_naming_a_technology_is_not_using_it(lib2, repo):
    """Found by reviewing this repository: detection patterns matched the file that defines them."""
    t = repo(dict(GOOD_REPO, **{"src/patterns.py": 'KNOWN = ["actix_web", "axum::", "diesel::", "sqlx::", "bedrock-runtime",\n'
                                                     '         "/v1/chat/completions", "FastMCP", "@tool", "tool_choice",\n'
                                                     '         "@modelcontextprotocol/sdk", "api.openai.com"]\n'}))
    r = run(lib2, t, ["ai-systems", "production-readiness"])
    facts = {k: v["value"] for k, v in r["applicability"].items()}
    assert facts["has_ai_components"] is False and facts["is_deployed_service"] is None
    assert facts.get("has_persistent_data") is None


EXP = __import__("pathlib").Path(__file__).resolve().parent.parent / "calibration" / "experiments" / "2026-12-v2"


def test_experiment_2026_12_v2_is_reproduced(lib2, tmp_path):
    """Regression on the recorded round: later engine changes must not silently change its result."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent))
    from detrepo import deterministic_repo
    from boundry_review.targets import resolve
    root = Path(__file__).resolve().parent.parent / "calibration" / "targets"
    recorded = json.loads((EXP / "claude-results.json").read_text())
    for fx, discs in (("claims-gap", ["production-readiness", "security"]), ("agent-overreach", ["ai-systems"])):
        deterministic_repo(tmp_path / fx, root / fx)
        t = resolve(str(tmp_path / fx), tmp_path / "cache")
        r = evaluate(lib2, lib2.select(discs), t,
                     Inputs(assessments=[asmt.load(EXP / "assessments" / f"{fx}.claude.json")]))
        want = recorded[fx]
        assert not r["providers"][0]["stale"]
        assert {c: sum(o["class"] == c for o in r["outcomes"]) for c in want["classes"]} == want["classes"]
        assert r["overall"]["decision"] == want["decision"]
        assert r["rejected_assessment_outcomes"] == want["rejected_outcomes"]
        assert len(r.get("challenges", [])) == len(want["challenges"])
