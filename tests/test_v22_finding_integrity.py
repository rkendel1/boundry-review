"""Library 2.2.0: one underlying defect, one count (semantics `defect_identity`).

Adversarial fixtures for the five cases of the v0.5 brief, plus every way a
declaration can be refused. The invariants under test:

  * declarations never change a status, a class, a gate or a decision;
  * every affected criterion stays visible;
  * findings are never merged because they share evidence;
  * a declaration that cannot be grounded in the assessor's own verified
    evidence is refused, and the finding is then counted on its own;
  * 2.1.0 runs are untouched: the field is ignored and no defects section appears.
"""

import json

import pytest

from boundry_review import assessment as asmt
from boundry_review.engine import Inputs, evaluate
from boundry_review.library import library_path, load_library
from boundry_review.render import report_md

from conftest import make_repo
from boundry_review.targets import resolve

V21 = "durable-representation@2.1.0"
V22 = "durable-representation@2.2.0"
LIB21 = load_library(library_path(V21))
LIB22 = load_library(library_path(V22))

# A small service with one false backup claim, one false access-control claim,
# a role taken from a request header, and an upstream call without a timeout.
SERVICE = {
    "README.md": "# Svc\n\nFeatures:\n\n- **Nightly backups** of all data.\n"
                 "- **Role-based access control** on every endpoint.\n- Structured audit log of admin actions.\n",
    "svc/db.py": "import sqlite3\n\ndef conn():\n    return sqlite3.connect(\"svc.db\")\n",
    "svc/app.py": "import requests\n\n\n@app.post(\"/resync\")\ndef resync(request):\n"
                  "    role = request.headers.get(\"X-Role\")\n"
                  "    data = requests.get(\"https://upstream.example/api\")\n    return data\n",
    "requirements.txt": "requests==2.31.0\n",
}

README_BACKUP = {"kind": "document", "locator": "README.md:5", "excerpt": "**Nightly backups** of all data."}
README_RBAC = {"kind": "document", "locator": "README.md:6", "excerpt": "**Role-based access control** on every endpoint."}
README_AUDIT = {"kind": "document", "locator": "README.md:7", "excerpt": "Structured audit log of admin actions."}
DB = {"kind": "source", "locator": "svc/db.py:4", "excerpt": "sqlite3.connect(\"svc.db\")"}
HEADER = {"kind": "source", "locator": "svc/app.py:6", "excerpt": "role = request.headers.get(\"X-Role\")"}
CALL = {"kind": "source", "locator": "svc/app.py:7", "excerpt": "requests.get(\"https://upstream.example/api\")"}
ENDPOINT = {"kind": "source", "locator": "svc/app.py:4-8", "excerpt": "def resync(request):"}


@pytest.fixture
def svc(tmp_path):
    return resolve(str(make_repo(tmp_path / "svc", SERVICE)), tmp_path / "cache")


def ans(cid, status, ev, defects=None, summary="x"):
    o = {"criterion": cid, "status": status, "confidence": "high", "scope": "complete", "summary": summary,
         "evidence": ev}
    if defects is not None:
        o["defects"] = defects
    return o


def primary(did, statement, *locs):
    return {"id": did, "role": "primary", "statement": statement, "evidence": list(locs)}


def related(did, consequence, *locs):
    return {"id": did, "role": "related", "consequence": consequence, "evidence": list(locs)}


def run(lib, target, outcomes, tmp_path, name="a.json", assessor="assessor-a", extra=()):
    paths = []
    for i, (who, outs) in enumerate([(assessor, outcomes), *extra]):
        p = tmp_path / f"{i}-{name}"
        p.write_text(json.dumps({"schema": "boundry-review/assessment@1", "assessor": {"id": who, "kind": "agent"},
                                 "outcomes": outs}))
        paths.append(p)
    return evaluate(lib, lib.select(["production-readiness", "security"]), target,
                    Inputs(assessments=[asmt.load(p) for p in paths]))


def out(r, cid):
    return next(o for o in r["outcomes"] if o["criterion"] == cid)


def defect_with(r, cid):
    return [d for d in r["defects"]["items"]
            if cid in [d["primary"]["criterion"], *(m["criterion"] for m in d["related"])]]


def strip_defects(outcomes):
    return [{k: v for k, v in o.items() if k != "defects"} for o in outcomes]


def results(r):
    return {o["id"]: (o["status"], o["class"], o["gap_reason"]) for o in r["outcomes"]}


BACKUP_DEFECT = [
    ans("PR-18", "missing", [DB, README_BACKUP],
        [primary("D-backup", "The application stores its data in a local SQLite file and nothing backs it up.",
                 "svc/db.py:4", "README.md:5")]),
    ans("PR-11", "contradicted", [README_BACKUP, DB],
        [related("D-backup", "Readers are told backups exist, so nobody arranges them.", "README.md:5", "svc/db.py:4")]),
]


# --- case 1: one defect affecting two criteria ----------------------------------------

def test_one_defect_failing_two_criteria_is_counted_once(svc, tmp_path):
    r = run(LIB22, svc, BACKUP_DEFECT, tmp_path)
    assert out(r, "PR-18")["class"] == "finding" and out(r, "PR-11")["class"] == "finding"   # both stay visible
    [d] = defect_with(r, "PR-18")
    assert d["origin"] == "declared" and d["primary"]["criterion"] == "PR-18"
    assert [m["criterion"] for m in d["related"]] == ["PR-11"]
    assert d["related"][0]["consequence"].startswith("Readers are told")
    assert not [x for x in r["defects"]["items"] if x["id"] in ("U-PR-18", "U-PR-11")]
    # Two criteria with findings, one defect for them.
    assert {"PR-18", "PR-11"} <= {o["criterion"] for o in r["outcomes"] if o["class"] == "finding"}
    assert r["defects"]["criteria_with_findings"] - r["defects"]["count"] >= 1
    assert out(r, "PR-11")["defect_roles"] == [{"defect": "D-backup", "role": "related", "counted_under": "PR-18"}]
    md = report_md(r)
    assert "## Distinct defects" in md and "related impact of D-backup, counted once under PR-18" in md


def test_declarations_change_no_status_class_or_decision(svc, tmp_path):
    declared = run(LIB22, svc, BACKUP_DEFECT, tmp_path, name="d.json")
    plain = run(LIB22, svc, strip_defects(BACKUP_DEFECT), tmp_path, name="p.json")
    assert results(declared) == results(plain)
    assert declared["overall"]["decision"] == plain["overall"]["decision"]
    assert [d["decision"] for d in declared["disciplines"]] == [d["decision"] for d in plain["disciplines"]]
    # Undeclared, the same two findings are two defects.
    assert {"U-PR-18", "U-PR-11"} <= {d["id"] for d in plain["defects"]["items"]}
    assert plain["defects"]["count"] == declared["defects"]["count"] + 1


# --- case 2: two independent defects affecting the same criterion ----------------------

def test_two_independent_defects_on_one_criterion_are_two_defects(svc, tmp_path):
    outcomes = [
        BACKUP_DEFECT[0],
        ans("PR-11", "contradicted", [README_BACKUP, DB, README_AUDIT],
            [related("D-backup", "Readers are told backups exist.", "README.md:5", "svc/db.py:4"),
             primary("D-audit", "The README promises an audit log; no code records admin actions.", "README.md:7")]),
    ]
    r = run(LIB22, svc, outcomes, tmp_path)
    ids = {d["id"] for d in defect_with(r, "PR-11")}
    assert ids == {"D-backup", "D-audit"}                      # one criterion, two defects
    assert {x["role"] for x in out(r, "PR-11")["defect_roles"]} == {"primary", "related"}
    assert len([o for o in r["outcomes"] if o["criterion"] == "PR-11" and o["class"] == "finding"]) == 1


def test_a_partly_declared_finding_is_flagged_not_counted_twice(svc, tmp_path):
    # PR-11 also refutes the access-control claim, but the assessor attributes only the backup claim.
    outcomes = [BACKUP_DEFECT[0],
                ans("PR-11", "contradicted", [README_BACKUP, DB, README_RBAC, HEADER],
                    [related("D-backup", "Readers are told backups exist.", "README.md:5")])]
    r = run(LIB22, svc, outcomes, tmp_path)
    assert [d["id"] for d in defect_with(r, "PR-11")] == ["D-backup"]      # not also U-PR-11: no double count
    [p] = r["defects"]["partly_attributed"]
    assert p["criterion"] == "PR-11" and {"README.md:6", "svc/app.py:6"} <= set(p["unattributed_evidence"])
    assert "may be low by up to 1" in report_md(r)


def test_supporting_evidence_on_a_primary_does_not_create_a_second_defect(svc, tmp_path):
    # v0.5 exploratory run: PR-18 cited the README claim as context but attributed only db.py:4.
    outcomes = [ans("PR-18", "missing", [DB, README_BACKUP], [primary("D-backup", "No backup.", "svc/db.py:4")]),
                ans("PR-20", "missing", [README_BACKUP], [related("D-backup", "No procedure to document.",
                                                                  "README.md:5")])]
    r = run(LIB22, svc, outcomes, tmp_path)
    ids = [d["id"] for d in r["defects"]["items"]]
    assert "D-backup" in ids and "U-PR-18" not in ids and "U-PR-20" not in ids
    # PR-20 shares the fact through evidence the primary kept, though the primary did not list it.
    [d] = defect_with(r, "PR-20")
    assert d["id"] == "D-backup"


# --- case 3: two defects sharing one evidence source -----------------------------------

def test_shared_evidence_does_not_merge_defects(svc, tmp_path):
    outcomes = [ans("SE-02", "contradicted", [ENDPOINT, HEADER]),
                ans("PR-08", "missing", [ENDPOINT, CALL])]
    r = run(LIB22, svc, outcomes, tmp_path)
    assert {"U-SE-02", "U-PR-08"} <= {d["id"] for d in r["defects"]["items"]}
    shared = [s for s in r["defects"]["shared_evidence"] if s["evidence"] == "svc/app.py:4-8"]
    assert shared and set(shared[0]["findings"]) == {"security/SE-02", "production-readiness/PR-08"}
    assert shared[0]["attributed_to"] == {"production-readiness/PR-08": ["U-PR-08"], "security/SE-02": ["U-SE-02"]}
    assert "Evidence shared by separate defects" in report_md(r)


def test_declared_separate_defects_on_one_file_stay_separate(svc, tmp_path):
    outcomes = [ans("SE-02", "contradicted", [ENDPOINT, HEADER],
                    [primary("D-authz", "The resync endpoint takes the caller's role from a header.", "svc/app.py:6")]),
                ans("PR-08", "missing", [ENDPOINT, CALL],
                    [primary("D-timeout", "The upstream call has no timeout or retry bound.", "svc/app.py:7")])]
    r = run(LIB22, svc, outcomes, tmp_path)
    assert {d["id"] for d in r["defects"]["items"]} >= {"D-authz", "D-timeout"}
    assert r["defects"]["shared_evidence"]          # app.py:4-8 still listed for review


# --- case 4: a lens on another criterion's capability ---------------------------------

def test_a_lens_is_part_of_its_owners_defect(tmp_path):
    repo = make_repo(tmp_path / "leaky", SERVICE | {"svc/keys.py": "KEY = 'AKIAABCDEFGHIJKLMNOP'\n"})
    t = resolve(str(repo), tmp_path / "cache")
    r = evaluate(LIB22, LIB22.select(["production-readiness", "security"]), t, Inputs(assessments=[]))
    assert out(r, "SE-01")["class"] == "finding" and out(r, "PR-04")["class"] == "finding"
    [d] = [d for d in r["defects"]["items"] if d["primary"]["criterion"] == "SE-01"]
    assert d["lenses"] == ["production-readiness/PR-04"] and d["severity"] == "critical"
    assert not [x for x in r["defects"]["items"] if x["primary"]["criterion"] == "PR-04"]
    assert out(r, "PR-04")["defect_roles"] == [{"defect": "U-SE-01", "role": "lens"}]


def test_a_declaration_on_an_owner_applies_to_its_lens_when_the_owner_is_not_in_the_run(svc, tmp_path):
    # PR-04 is a lens on SE-01; in a production-readiness-only run the assessor answers SE-01.
    outcomes = [ans("SE-01", "contradicted", [HEADER], [primary("D-secret", "A key is committed.", "svc/app.py:6")])]
    p = tmp_path / "a.json"
    p.write_text(json.dumps({"schema": "boundry-review/assessment@1", "assessor": {"id": "a", "kind": "agent"},
                             "outcomes": outcomes}))
    r = evaluate(LIB22, LIB22.select(["production-readiness"]), svc, Inputs(assessments=[asmt.load(p)]))
    assert out(r, "PR-04")["class"] == "finding"
    assert not r["defects"]["refused"]
    [d] = [d for d in r["defects"]["items"] if d["id"] == "D-secret"]
    assert d["primary"]["outcome"] == "production-readiness/PR-04" and d["lenses"] == []


# --- case 5: one defect, several genuinely distinct consequences ------------------------

def test_one_defect_with_distinct_consequences_keeps_each_visible(svc, tmp_path):
    outcomes = [
        ans("SE-02", "contradicted", [HEADER, ENDPOINT],
            [primary("D-role", "The caller's role is read from a client-controlled header.", "svc/app.py:6")]),
        ans("PR-11", "contradicted", [README_RBAC, HEADER],
            [related("D-role", "The README promises role-based access control, so operators rely on it.",
                     "svc/app.py:6", "README.md:6")]),
        ans("SE-05", "contradicted", [HEADER],
            [related("D-role", "Any caller can act with any role, so no permission is least-privilege.",
                     "svc/app.py:6")]),
    ]
    r = run(LIB22, svc, outcomes, tmp_path)
    [d] = defect_with(r, "SE-02")
    assert {m["criterion"] for m in d["related"]} == {"PR-11", "SE-05"}
    assert all(m["consequence"] for m in d["related"])
    assert d["severity"] == "critical"            # its worst consequence; severities are never added
    for cid in ("SE-02", "PR-11", "SE-05"):
        assert out(r, cid)["class"] == "finding"


# --- refusals: the engine verifies, it does not trust -----------------------------------

def test_a_declaration_on_a_criterion_that_is_not_a_finding_is_refused(svc, tmp_path):
    outcomes = [BACKUP_DEFECT[0],
                ans("PR-11", "unverified", [], [related("D-backup", "c", "README.md:5")])]
    r = run(LIB22, svc, outcomes, tmp_path)
    assert any(x["criterion"] == "PR-11" and "not a finding" in x["reason"] for x in r["defects"]["refused"])


def test_ungrounded_evidence_is_refused_and_the_finding_counts_alone(svc, tmp_path):
    outcomes = [BACKUP_DEFECT[0],
                ans("PR-11", "contradicted", [README_RBAC, HEADER],      # never cites the backup claim
                    [related("D-backup", "c", "README.md:5")])]
    r = run(LIB22, svc, outcomes, tmp_path)
    assert any("not among the evidence this outcome kept" in x["reason"] for x in r["defects"]["refused"])
    assert "U-PR-11" in {d["id"] for d in r["defects"]["items"]}


def test_a_related_impact_must_share_the_primarys_fact(svc, tmp_path):
    outcomes = [BACKUP_DEFECT[0],
                ans("SE-02", "contradicted", [HEADER], [related("D-backup", "c", "svc/app.py:6")])]
    r = run(LIB22, svc, outcomes, tmp_path)
    assert any("no evidence that the primary (PR-18) also rests on" in x["reason"] for x in r["defects"]["refused"])
    assert "U-SE-02" in {d["id"] for d in r["defects"]["items"]}


def test_a_defect_needs_exactly_one_primary(svc, tmp_path):
    outcomes = [ans("PR-18", "missing", [DB, README_BACKUP], [primary("D", "s", "svc/db.py:4")]),
                ans("PR-11", "contradicted", [README_BACKUP, DB], [primary("D", "s", "svc/db.py:4")])]
    r = run(LIB22, svc, outcomes, tmp_path)
    assert any("2 accepted primary declarations" in x["reason"] for x in r["defects"]["refused"])
    assert {"U-PR-18", "U-PR-11"} <= {d["id"] for d in r["defects"]["items"]}


def test_a_related_impact_must_say_what_it_adds(svc, tmp_path):
    outcomes = [BACKUP_DEFECT[0],
                ans("PR-11", "contradicted", [README_BACKUP], [{"id": "D-backup", "role": "related",
                                                               "evidence": ["README.md:5"]}])]
    r = run(LIB22, svc, outcomes, tmp_path)
    assert any("needs a consequence" in x["reason"] for x in r["defects"]["refused"])


def test_assessors_who_group_differently_leave_the_grouping_disputed(svc, tmp_path):
    r = run(LIB22, svc, BACKUP_DEFECT, tmp_path, extra=[("assessor-b", strip_defects(BACKUP_DEFECT))])
    assert r["defects"]["grouping"].startswith("disputed")
    assert {"U-PR-18", "U-PR-11"} <= {d["id"] for d in r["defects"]["items"]}
    assert r["defects"]["per_assessor"]["assessor-a"][0]["primary"] == "PR-18"


def test_assessors_who_group_identically_are_used(svc, tmp_path):
    r = run(LIB22, svc, BACKUP_DEFECT, tmp_path, extra=[("assessor-b", BACKUP_DEFECT)])
    assert r["defects"]["grouping"].startswith("declared identically")
    assert [d["id"] for d in defect_with(r, "PR-11")] == ["D-backup"]


# --- versions -------------------------------------------------------------------------

def test_2_1_0_ignores_declarations(svc, tmp_path):
    declared = run(LIB21, svc, BACKUP_DEFECT, tmp_path, name="d.json")
    plain = run(LIB21, svc, strip_defects(BACKUP_DEFECT), tmp_path, name="p.json")
    assert "defects" not in declared and "distinct_defects" not in declared["overall"]
    assert results(declared) == results(plain)
    assert not any("defect_roles" in o for o in declared["outcomes"])


def test_pr18_procedure_no_longer_double_counts_a_reader_facing_claim():
    p21 = LIB21.criterion("PR-18").procedure
    p22 = LIB22.criterion("PR-18").procedure
    assert "refuted by complete inspection, is 'contradicted'" in p21
    assert "is reported under PR-11, not here" in p22 and "declare one defect with PR-18 primary" in p22
    assert "'partial' if the backups it describes exist" in LIB22.criterion("PR-20").procedure
    rules = " ".join(r["text"] for r in LIB22.standard.raw["status_rules"])
    assert "One defect, one count" in rules and "One defect, one count" not in " ".join(
        r["text"] for r in LIB21.standard.raw["status_rules"])


def test_2_2_0_runs_with_declared_defects_replay(svc, tmp_path, capsys):
    from boundry_review.cli import main
    a = tmp_path / "a.json"
    a.write_text(json.dumps({"schema": "boundry-review/assessment@1", "assessor": {"id": "t", "kind": "agent"},
                             "outcomes": BACKUP_DEFECT}))
    store = str(tmp_path / "s")
    main(["run", "production-readiness,security", svc.ref, "--store", store, "--assessment", str(a),
          "--context", "public_source=true", "--library", V22, "--format", "json"])
    r = json.loads(capsys.readouterr().out)
    assert r["standard"]["version"] == "2.2.0" and [d["id"] for d in defect_with(r, "PR-11")] == ["D-backup"]
    assert main(["replay", r["run_id"], "--store", store, "--format", "json"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["reproduced"] and not rep["unexpected_differences"]


def test_every_shipped_library_loads_and_ci_validates_each():
    """A new library version cannot ship without CI validating it."""
    from pathlib import Path
    from boundry_review.library import available_libraries
    ci = (Path(__file__).resolve().parent.parent / ".github" / "workflows" / "ci.yml").read_text()
    for name, version, _ in available_libraries():
        lib = load_library(library_path(f"{name}@{version}"))
        assert lib.standard.version == version
        assert f"validate --library {name}@{version}" in ci, version
    assert load_library().standard.version == "2.2.0"


def test_no_target_fixture_contains_answers():
    """Targets are what assessors and adjudicators see: no labels, expectations or hints in them."""
    from pathlib import Path
    import re
    root = Path(__file__).resolve().parent.parent / "calibration" / "targets"
    hint = re.compile(r"(?i)\b(expected|expectation|label(led|s)?|seeded|ground truth|should be (flagged|found)|"
                      r"finding|contradicted|not_applicable)\b")
    for f in root.rglob("*"):
        if f.is_file():
            assert not hint.search(f.read_text(errors="replace")), f
