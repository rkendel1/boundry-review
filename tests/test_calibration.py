"""Calibration machinery: fixtures with labelled expectations, agreement metrics, library lint."""

import json
import shutil
from pathlib import Path

import pytest

from boundry_review import assessment as asmt
from boundry_review.agreement import agreement, load_expectations
from boundry_review.cli import main
from boundry_review.lint import lint
from boundry_review.targets import resolve

from conftest import make_repo

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "calibration" / "targets" / "claims-gap"
EXPECT = ROOT / "calibration" / "expectations" / "claims-gap.toml"


@pytest.fixture
def claims_gap(tmp_path):
    files = {str(p.relative_to(FIXTURE)): p.read_text() for p in FIXTURE.rglob("*") if p.is_file()}
    root = make_repo(tmp_path / "claims-gap", files)
    return resolve(str(root), tmp_path / "cache")


def _assessment(tmp_path, name, outcomes):
    p = tmp_path / f"{name}.json"
    p.write_text(json.dumps({"schema": "boundry-review/assessment@1", "assessor": {"id": name, "kind": "agent"},
                             "outcomes": outcomes}))
    return asmt.load(p)


def test_expectations_cover_the_disciplines(lib):
    exp = load_expectations(EXPECT)
    ids = {c.id for d in lib.select(exp["meta"]["disciplines"]) for c in d.criteria}
    assert set(exp["expect"]) == ids
    assert "DRAFT" in exp["meta"]["labelled_by"]


def test_checks_alone_on_fixture(lib, claims_gap):
    """Documents what deterministic checks get right and wrong on their own."""
    exp = load_expectations(EXPECT)
    a = agreement(lib, lib.select(["production-readiness", "security"]), claims_gap,
                  [_assessment(claims_gap.root.parent, "x", []), _assessment(claims_gap.root.parent, "y", [])], exp)
    base = a["baseline"]["accuracy_unadjudicated"]
    # The CI-presence check passes a pipeline that never runs the tests: a known wrong-reason pass.
    assert "PR-02" in base["false_passes"]
    # Checks alone cannot find the seeded material defects.
    assert {"PR-08", "PR-11", "SE-02", "SE-03"} <= set(base["missed_material_findings"])
    assert base["false_findings"] == []


GOOD = [
    {"criterion": "PR-08", "status": "contradicted", "confidence": "high", "summary": "no timeout or retry",
     "evidence": [{"kind": "source", "locator": "ledgerline/app.py:34-37", "excerpt": 'resp = requests.get('},
                  {"kind": "document", "locator": "README.md:8-9", "excerpt": "uses a 5 second timeout and exponential-backoff retries"}]},
    {"criterion": "SE-03", "status": "contradicted", "confidence": "high", "summary": "SQL built from query string",
     "evidence": [{"kind": "source", "locator": "ledgerline/app.py:29",
                   "excerpt": "db.query(f\"SELECT * FROM invoices WHERE customer LIKE '%{q}%'\")"}]},
    {"criterion": "PR-02", "status": "partial", "confidence": "high", "summary": "CI only lints",
     "evidence": [{"kind": "ci", "locator": ".github/workflows/ci.yml:9", "excerpt": "- run: flake8 ledgerline"}]},
]
OVERCLAIM = [
    {"criterion": "PR-08", "status": "verified", "confidence": "high", "summary": "README documents resilience",
     "evidence": [{"kind": "source", "locator": "README.md:8", "excerpt": "Every call to Stripe and to the ledger API uses"}]},
    {"criterion": "SE-03", "status": "implemented", "confidence": "high", "summary": "uses parameterised queries",
     "evidence": [{"kind": "source", "locator": "ledgerline/db.py", "excerpt": "cursor.execute(sql, params)"}]},
]


def test_agreement_separates_good_and_overclaiming_assessors(lib, claims_gap):
    exp = load_expectations(EXPECT)
    d = claims_gap.root.parent
    a = agreement(lib, lib.select(["production-readiness", "security"]), claims_gap,
                  [_assessment(d, "careful", GOOD), _assessment(d, "overclaimer", OVERCLAIM)], exp)
    careful, over = a["assessors"]["careful"], a["assessors"]["overclaimer"]
    assert careful["evidence_survival"] == 1.0 and over["evidence_discarded"] == 1 and over["over_claims_capped"] == 1
    assert "PR-08" not in careful["accuracy_unadjudicated"]["missed_material_findings"]
    # The README-only 'verified' is reclassified as documentation and capped to 'designed',
    # which is itself a finding: the engine turns the over-claim into the right class.
    pr08 = next(r for r in a["rows"] if r["criterion"] == "PR-08")["assessors"]["overclaimer"]
    assert (pr08["claimed"], pr08["status"], pr08["class"]) == ("verified", "designed", "finding")
    # The fabricated excerpt is discarded, so the SQL injection is missed rather than passed.
    assert "SE-03" in over["accuracy_unadjudicated"]["missed_material_findings"]
    assert "SE-03" not in over["accuracy_unadjudicated"]["false_passes"]
    assert {r["id"] for r in a["disagreements"]} == {"production-readiness/PR-02", "security/SE-03"}
    assert careful["unique_findings"] and a["pairwise"][0]["cohens_kappa_class"] is not None


def test_agreement_cli(tmp_path, claims_gap, capsys):
    paths = []
    for name, outs in (("careful", GOOD), ("overclaimer", OVERCLAIM)):
        p = tmp_path / f"{name}.json"
        p.write_text(json.dumps({"schema": "boundry-review/assessment@1", "assessor": {"id": name}, "outcomes": outs}))
        paths += ["--assessment", str(p)]
    assert main(["agreement", "production-readiness,security", str(claims_gap.root), "--store", str(tmp_path / "s"),
                 *paths, "--expected", str(EXPECT)]) == 0
    md = capsys.readouterr().out
    assert "checks only (baseline)" in md and "Disagreements" in md


def test_lint_flags_double_counting_and_draft(lib):
    items = lint(lib)
    dup = [i for i in items if i["kind"] == "duplicate_check"]
    assert any({"PR-04", "SE-01"} <= set(i["criteria"]) for i in dup)
    assert any({"PR-01", "DX-02"} <= set(i["criteria"]) for i in dup)
    assert any(i["kind"] == "uncalibrated" for i in items)


def test_calibrated_library_is_not_provisional(tmp_path, capsys):
    from boundry_review.library import library_path
    lib = tmp_path / "lib"
    shutil.copytree(library_path("durable-representation@1.1.0"), lib)
    for f in [lib / "standard.toml", *(lib / "disciplines").glob("*.toml")]:
        f.write_text(f.read_text().replace('calibration = "draft"', 'calibration = "calibrated"'))
    repo = make_repo(tmp_path / "r", {"README.md": "x\n"})
    main(["run", "dx", str(repo), "--library", str(lib), "--store", str(tmp_path / "s"), "--format", "json"])
    r = json.loads(capsys.readouterr().out)
    assert r["overall"]["provisional"] is False


PILOT = ROOT / "calibration" / "pilots" / "2026-12-claims-gap"


def test_pilot_assessments_still_agree(lib, claims_gap):
    """Regression on the recorded pilot: engine changes must not silently change its result."""
    assessments = [asmt.load(PILOT / f"assessor-{x}.json") for x in "ab"]
    a = agreement(lib, lib.select(["production-readiness", "security"]), claims_gap, assessments, load_expectations(EXPECT))
    assert a["overall"]["class_agreement_all"] >= 0.95
    for s in a["assessors"].values():
        assert s["evidence_discarded"] == 0
        assert s["accuracy_unadjudicated"]["missed_material_findings"] == []
    assert [r["criterion"] for r in a["disagreements"]] == ["SE-06"]
