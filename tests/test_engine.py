from boundry_review import assessment as asmt
from boundry_review.engine import Inputs, evaluate
from boundry_review.targets import classify

from conftest import GOOD_REPO


def outcome(report, oid):
    return next(o for o in report["outcomes"] if o["id"] == oid)


def run(lib, target, names, assessments=(), allow_exec=False):
    return evaluate(lib, lib.select(names), target, Inputs(assessments=[asmt.load(a) for a in assessments], allow_exec=allow_exec))


def test_classification_is_path_based():
    assert classify("README.md") == "document"
    assert classify("docs/design.txt") == "document"
    assert classify("src/app.py") == "source"
    assert classify("tests/test_app.py") == "test"
    assert classify("web/app.test.ts") == "test"
    assert classify("pkg/x_test.go") == "test"
    assert classify(".github/workflows/ci.yml") == "ci"
    assert classify("pyproject.toml") == "config"
    assert classify("Dockerfile") == "config"


def test_deterministic_checks_on_reasonable_repo(lib, repo):
    t = repo(GOOD_REPO)
    r = run(lib, t, ["production-readiness"])
    assert outcome(r, "production-readiness/PR-02")["status"] == "implemented"   # CI
    assert outcome(r, "production-readiness/PR-03")["status"] == "implemented"   # no deps to lock
    assert outcome(r, "production-readiness/PR-04")["class"] == "pass"           # no secrets
    assert outcome(r, "production-readiness/PR-05")["status"] == "implemented"   # env config
    assert outcome(r, "production-readiness/PR-06")["status"] == "implemented"   # healthz in source
    # Tests exist but were not run: a verification gap, not a pass and not a defect.
    pr01 = outcome(r, "production-readiness/PR-01")
    assert (pr01["status"], pr01["class"]) == ("implemented", "gap")
    assert r["disciplines"][0]["decision"] == "undetermined"


def test_tests_run_verified_when_exec_allowed(lib, repo):
    t = repo(GOOD_REPO)
    r = run(lib, t, ["production-readiness"], allow_exec=True)
    pr01 = outcome(r, "production-readiness/PR-01")
    assert pr01["status"] == "verified" and pr01["class"] == "pass"
    assert pr01["evidence"][0]["kind"] == "execution"


def test_failing_tests_are_partial(lib, repo):
    files = dict(GOOD_REPO, **{"tests/test_app.py": "def test_bad():\n    assert False\n"})
    r = run(lib, repo(files), ["production-readiness"], allow_exec=True)
    pr01 = outcome(r, "production-readiness/PR-01")
    assert pr01["status"] == "partial" and pr01["class"] == "finding"
    assert r["disciplines"][0]["decision"] == "blocked"


FAKE_KEY = "AKIA" + "ABCDEFGHIJKLMNOP"  # assembled at runtime so this file does not trip the scanner


def test_secret_blocks_regardless_of_score(lib, repo):
    files = dict(GOOD_REPO, **{"src/settings.py": f"KEY = '{FAKE_KEY}'\n", ".env": "X=1\n"})
    r = run(lib, repo(files), ["security"])
    se01 = outcome(r, "security/SE-01")
    assert se01["status"] == "contradicted"
    assert {e["locator"] for e in se01["evidence"]} >= {".env", "src/settings.py:1"}
    assert FAKE_KEY not in str(se01)  # redacted
    assert r["disciplines"][0]["decision"] == "blocked"


def test_env_example_is_not_a_secret(lib, repo):
    r = run(lib, repo(dict(GOOD_REPO, **{".env.example": "X=\n"})), ["security"])
    assert outcome(r, "security/SE-01")["class"] == "pass"


def test_unlocked_dependencies(lib, repo):
    files = dict(GOOD_REPO, **{"web/package.json": '{"dependencies": {"left-pad": "1"}}'})
    r = run(lib, repo(files), ["production-readiness"])
    pr03 = outcome(r, "production-readiness/PR-03")
    assert pr03["status"] == "missing" and pr03["evidence"][0]["locator"] == "web/package.json"


def test_assessment_without_evidence_is_unverified(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment([{"criterion": "AR-01", "status": "verified", "confidence": "high", "summary": "trust me"}])
    o = outcome(run(lib, t, ["architecture"], [a]), "architecture/AR-01")
    assert o["status"] == "unverified" and o["class"] == "gap"
    assert any("no evidence survived" in n for n in o["notes"])


def test_readme_cannot_prove_implementation(lib, repo, write_assessment):
    """An impressive README must not become an impressive audit result."""
    t = repo(GOOD_REPO)
    a = write_assessment([{
        "criterion": "PR-08", "status": "implemented", "confidence": "high", "summary": "README says so",
        "evidence": [{"kind": "source", "locator": "README.md:5", "excerpt": "The service exposes /healthz."}],
    }])
    o = outcome(run(lib, t, ["production-readiness"], [a]), "production-readiness/PR-08")
    assert o["evidence"][0]["kind"] == "document"          # relabelled by path
    assert o["status"] == "designed" and o["class"] == "finding"
    assert any("capped" in n for n in o["notes"])


def test_fabricated_evidence_is_discarded(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment([
        {"criterion": "AR-01", "status": "implemented", "confidence": "high", "summary": "x",
         "evidence": [{"kind": "source", "locator": "src/app.py", "excerpt": "class StateStore:"}]},
        {"criterion": "AR-02", "status": "implemented", "confidence": "high", "summary": "x",
         "evidence": [{"kind": "source", "locator": "src/missing.py:1"}]},
        {"criterion": "AR-03", "status": "implemented", "confidence": "high", "summary": "x",
         "evidence": [{"kind": "source", "locator": "src/app.py:400-410"}]},
    ])
    r = run(lib, t, ["architecture"], [a])
    for cid, why in [("AR-01", "excerpt not found"), ("AR-02", "not a file"), ("AR-03", "outside")]:
        o = outcome(r, f"architecture/{cid}")
        assert o["status"] == "unverified", cid
        assert any(why in n for n in o["notes"]), (cid, o["notes"])


def test_confirmed_source_evidence_is_accepted(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment([{"criterion": "AR-01", "status": "implemented", "confidence": "high", "summary": "env is the only config home",
                           "evidence": [{"kind": "source", "locator": "src/app.py:2", "excerpt": "PORT = os.environ.get('PORT')"}]}])
    o = outcome(run(lib, t, ["architecture"], [a]), "architecture/AR-01")
    assert (o["status"], o["class"], o["confidence"]) == ("implemented", "pass", "high")
    assert o["evidence"][0]["provenance"] == "confirmed"


def test_attested_evidence_limits_confidence_and_can_verify(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment([{"criterion": "CX-02", "status": "verified", "confidence": "high", "summary": "first run in 3 steps",
                           "evidence": [{"kind": "observation", "locator": "session 2026-12-01", "note": "3 steps, 90s, no help"}]}])
    o = outcome(run(lib, t, ["cx"], [a]), "cx/CX-02")
    assert (o["status"], o["class"], o["confidence"]) == ("verified", "pass", "medium")


def test_check_contradiction_beats_assessor(lib, repo, write_assessment):
    t = repo(dict(GOOD_REPO, **{".env": "X=1\n"}))
    a = write_assessment([{"criterion": "SE-01", "status": "implemented", "confidence": "high", "summary": "looks fine",
                           "evidence": [{"kind": "config", "locator": "pyproject.toml"}]}])
    o = outcome(run(lib, t, ["security"], [a]), "security/SE-01")
    assert o["status"] == "contradicted"
    assert any("overridden" in n for n in o["notes"])


def test_assessor_overrides_path_check_with_evidence(lib, repo, write_assessment):
    files = {k: v for k, v in GOOD_REPO.items() if k != ".github/workflows/ci.yml"}
    files["ops/pipeline.groovy"] = "stage('test') { sh 'pytest' }\n"
    t = repo(files)
    a = write_assessment([{"criterion": "PR-02", "status": "implemented", "confidence": "medium", "summary": "Jenkins pipeline runs pytest",
                           "evidence": [{"kind": "config", "locator": "ops/pipeline.groovy:1", "excerpt": "sh 'pytest'"}]}])
    o = outcome(run(lib, t, ["production-readiness"], [a]), "production-readiness/PR-02")
    assert o["status"] == "implemented" and o["class"] == "pass"
    assert any("deterministic check said 'missing'" in n for n in o["notes"])


def test_assessors_disagree_most_conservative_wins(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    ev = [{"kind": "source", "locator": "src/app.py:2"}]
    a = write_assessment([{"criterion": "AR-02", "status": "implemented", "confidence": "high", "summary": "a", "evidence": ev}], name="a.json", assessor="a")
    b = write_assessment([{"criterion": "AR-02", "status": "partial", "confidence": "high", "summary": "b", "evidence": ev}], name="b.json", assessor="b")
    o = outcome(run(lib, t, ["architecture"], [a, b]), "architecture/AR-02")
    assert o["status"] == "partial" and any("disagree" in n for n in o["notes"])


def test_stale_assessment_gets_low_confidence(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment([{"criterion": "AR-01", "status": "implemented", "confidence": "high", "summary": "x",
                           "evidence": [{"kind": "source", "locator": "src/app.py"}]}], fingerprint="0" * 40)
    r = run(lib, t, ["architecture"], [a])
    assert outcome(r, "architecture/AR-01")["confidence"] == "low"
    assert r["providers"][0]["stale"] is True


def test_not_applicable_needs_reason_and_evidence(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment([
        {"criterion": "SE-07", "status": "not_applicable", "summary": "no model output drives actions",
         "evidence": [{"kind": "source", "locator": "src/app.py"}]},
        {"criterion": "SE-02", "status": "not_applicable", "evidence": [{"kind": "source", "locator": "src/app.py"}]},
    ])
    r = run(lib, t, ["security"], [a])
    assert outcome(r, "security/SE-07")["class"] == "not_applicable"
    assert outcome(r, "security/SE-02")["status"] == "unverified"


def test_unknown_criterion_rejected(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    a = write_assessment([{"criterion": "PR-01", "status": "verified", "evidence": []}])
    r = run(lib, t, ["architecture"], [a])
    assert r["rejected_assessment_outcomes"][0]["criterion"] == "PR-01"


def test_low_coverage_is_undetermined_even_without_findings(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    ev = [{"kind": "source", "locator": "src/app.py"}]
    # Gate AR-01 passes, nothing else evaluated: not 'ready'.
    a = write_assessment([{"criterion": "AR-01", "status": "implemented", "summary": "x", "evidence": ev}])
    d = run(lib, t, ["architecture"], [a])["disciplines"][0]
    assert d["decision"] == "undetermined"
    assert any("coverage" in x for x in d["reasons"])


def test_ready_requires_gates_coverage_and_no_high(lib, repo, write_assessment):
    t = repo(GOOD_REPO)
    ev = [{"kind": "source", "locator": "src/app.py"}]
    outs = [{"criterion": f"AR-0{i}", "status": "implemented", "summary": "ok", "evidence": ev} for i in range(1, 10)]
    d = run(lib, t, ["architecture"], [write_assessment(outs)])["disciplines"][0]
    assert d["decision"] == "ready" and d["coverage"] == 1.0
    outs[1]["status"] = "partial"  # AR-02 is high severity, not a gate
    d = run(lib, t, ["architecture"], [write_assessment(outs, name="b.json")])["disciplines"][0]
    assert d["decision"] == "conditional"


def test_document_target(lib, tmp_path, write_assessment):
    from boundry_review.targets import resolve
    doc = tmp_path / "proposal.md"
    doc.write_text("# Proposal\n\nCustomer: independent dental clinics losing 6 hours a week to insurance calls.\n\nWe have strong demand from 40 clinics.\n")
    t = resolve(str(doc), tmp_path / "cache")
    a = write_assessment([
        {"criterion": "FR-01", "status": "implemented", "summary": "names customer and cost",
         "evidence": [{"kind": "document", "locator": "proposal.md:3", "excerpt": "independent dental clinics losing 6 hours a week"}]},
        {"criterion": "FR-02", "status": "verified", "summary": "40 clinics",
         "evidence": [{"kind": "document", "locator": "proposal.md:5", "excerpt": "strong demand from 40 clinics"}]},
    ])
    r = run(lib, t, ["founder", "dx"], [a])
    assert outcome(r, "founder/FR-01")["class"] == "pass"          # the document is the subject
    fr02 = outcome(r, "founder/FR-02")
    assert fr02["status"] == "designed" and fr02["class"] == "finding"  # claimed, not demonstrated
    dx = next(d for d in r["disciplines"] if d["id"] == "dx")
    assert dx["evaluable"] is False
    assert r["disciplines"][0]["decision"] == "blocked"            # FR-02 is a gate
