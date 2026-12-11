"""Calibration governance: blinded packets, adjudication records, ground truth, ledger.

These guard against: fixture authors validating their own assumptions (ground
truth only from an attested, independent human), assessors or adjudicators
seeing expected answers (packets built only from target + library), labels
changed after results (ledger ordering, post-observation flag, hash chain),
agreement read as accuracy, and one model family read as independent
validation.
"""

import json
import subprocess
import tomllib
from pathlib import Path

import pytest

from boundry_review import assessment as asmt
from boundry_review import calibration as cal
from boundry_review.agreement import agreement
from boundry_review.cli import main
from boundry_review.library import library_path, load_library
from boundry_review.targets import resolve

from conftest import make_repo
from detrepo import deterministic_repo

ROOT = Path(__file__).resolve().parent.parent
LIB = load_library(library_path("durable-representation@2.1.0"))


@pytest.fixture
def claims_gap(tmp_path):
    deterministic_repo(tmp_path / "claims-gap", ROOT / "calibration" / "targets" / "claims-gap")
    return resolve(str(tmp_path / "claims-gap"), tmp_path / "cache")


def _packet(target, out, name="target-1", ds=("production-readiness", "security")):
    return cal.build_packet(LIB, LIB.select(list(ds)), target, out, name)


# --- packets ----------------------------------------------------------------------------

def test_packet_is_deterministic_and_verifiable(claims_gap, tmp_path):
    a = _packet(claims_gap, tmp_path / "a")
    b = _packet(claims_gap, tmp_path / "b")
    assert a["packet_digest"] == b["packet_digest"]
    assert a["target"]["content_digest"] == claims_gap.content_digest() and a["target"]["commit"]
    assert cal.verify_packet(tmp_path / "a") == []
    (tmp_path / "a" / "criteria.md").write_text("tampered")
    (tmp_path / "a" / "hint.txt").write_text("PR-11 is a finding")
    probs = cal.verify_packet(tmp_path / "a")
    assert "changed: criteria.md" in probs and "added: hint.txt" in probs


def test_packet_contains_no_labels_assessments_or_internal_names(claims_gap, tmp_path):
    _packet(claims_gap, tmp_path / "p")
    blob = "\n".join(f.read_text(errors="replace") for f in (tmp_path / "p").rglob("*") if f.is_file())
    assert "claims-gap" not in blob and "agent-overreach" not in blob
    for fx in ("claims-gap.v2", "agent-overreach.v2"):
        data = tomllib.loads((ROOT / "calibration" / "expectations" / f"{fx}.toml").read_text())
        for e in data["expect"]:
            for k in ("why", "dispute"):
                if len(e.get(k, "")) > 40:
                    assert e[k][:60] not in blob, (fx, e["criterion"])
        assert data["meta"].get("seeded", "x" * 60)[:60] not in blob
    for a in (ROOT / "calibration" / "experiments" / "2026-12-v2" / "assessments").glob("*.json"):
        for o in json.loads(a.read_text())["outcomes"]:
            if len(o.get("summary") or "") > 40:
                assert o["summary"][:60] not in blob
    form = json.loads((tmp_path / "p" / "adjudication-form.json").read_text())
    assert all(c["status"] == "" and c["applies"] == "" for c in form["criteria"])
    # Exactly these files: the target's, the definitions, the instructions, the form. No engine output.
    top = {str(f.relative_to(tmp_path / "p")) for f in (tmp_path / "p").rglob("*") if f.is_file()
           and not str(f.relative_to(tmp_path / "p")).startswith("target/")}
    assert top == {"MANIFEST.json", "TARGET.json", "criteria.md", "criteria.json", "INSTRUCTIONS.md",
                   "adjudication-form.json"}
    crits = json.loads((tmp_path / "p" / "criteria.json").read_text())
    assert not any(k in c for c in crits for k in ("deterministic", "status", "class", "applicability"))


def test_packet_lists_one_row_per_capability_with_lenses_described(claims_gap, tmp_path):
    m = _packet(claims_gap, tmp_path / "p")
    assert len(m["criteria"]) == len(set(m["criteria"]))
    assert "PR-04" not in m["criteria"] and "SE-01" in m["criteria"]  # PR-04 is a lens on SE-01
    assert "Also read by production-readiness (PR-04)" in (tmp_path / "p" / "criteria.md").read_text()


# --- adjudication records -------------------------------------------------------------

def _complete(form_path: Path, **over) -> Path:
    rec = json.loads(form_path.read_text())
    rec["adjudicator"] |= {"name": "A. Reviewer", "kind": "human", "affiliation": "independent"}
    rec["adjudicator"]["independence"] = {k: True for k in cal.INDEPENDENCE}
    rec["adjudicator"]["conflicts_of_interest"] = "none"
    rec["completed_at"] = "2026-12-20"
    for c in rec["criteria"]:
        c |= {"applies": "yes", "determinable": True, "status": "missing", "acceptable_statuses": [],
              "rationale": "looked everywhere", "evidence": [{"locator": "ledgerline/app.py:1", "excerpt": "x"}]}
    for k, v in over.items():
        if k == "criteria":
            for c in rec["criteria"]:
                if c["criterion"] in v:
                    c |= v[c["criterion"]]
        else:
            rec[k] = v
    out = form_path.parent / "completed.json"
    out.write_text(json.dumps(rec))
    return out


def test_only_an_attested_human_adjudication_is_ground_truth(claims_gap, tmp_path):
    m = _packet(claims_gap, tmp_path / "p")
    good = _complete(tmp_path / "p" / "adjudication-form.json")
    assert cal.load_adjudication(good, LIB, m)["adjudicator"]["kind"] == "human"
    rec = json.loads(good.read_text())
    for mutate, msg in [
        (lambda r: r["adjudicator"].update(kind="agent"), "must be 'human'"),
        (lambda r: r["adjudicator"]["independence"].update(has_not_seen_labels=False), "has_not_seen_labels"),
        (lambda r: r.update(packet="0" * 64), "different packet"),
        (lambda r: r["criteria"][0].update(rationale=""), "rationale"),
        (lambda r: r["criteria"].pop(), "not answered"),
        # v0.5: authors of the criteria cannot adjudicate them; conflicts are stated; every label is reasoned.
        (lambda r: r["adjudicator"]["independence"].pop("not_standards_author"), "not_standards_author"),
        (lambda r: r["adjudicator"].update(conflicts_of_interest=""), "conflicts_of_interest"),
        (lambda r: r["criteria"][0].update(applies="undeterminable", rationale=""), "rationale is required for every"),
        (lambda r: r["criteria"][0].update(applies="no", evidence=[]), "needs evidence of what makes it inapplicable"),
        (lambda r: r["criteria"][0].update(same_defect_as=["XX-99"]), "not in this packet"),
    ]:
        bad = json.loads(json.dumps(rec))
        mutate(bad)
        p = tmp_path / "bad.json"
        p.write_text(json.dumps(bad))
        with pytest.raises(ValueError, match=msg):
            cal.load_adjudication(p, LIB, m)


def test_ground_truth_reflects_what_a_repository_can_show(claims_gap, tmp_path):
    _packet(claims_gap, tmp_path / "p")
    rec = cal.load_adjudication(_complete(tmp_path / "p" / "adjudication-form.json", criteria={
        "PR-19": {"status": "missing"},                       # external scope: truth 'missing', engine can only gap
        "PR-11": {"status": "contradicted", "material": True},
        "SE-09": {"applies": "undeterminable"},
        "PR-06": {"applies": "no", "status": ""},
        "SE-03": {"determinable": False, "status": ""},
    }), LIB)
    gt = cal.ground_truth([rec], LIB, "repository")["expect"]
    assert gt["PR-19"]["class"] == "gap" and gt["PR-19"]["adjudicated_status"] == "missing"
    assert gt["PR-11"]["class"] == "finding" and gt["PR-11"]["material"] is True
    assert gt["SE-09"]["class"] == "gap" and gt["PR-06"]["class"] == "not_applicable"
    assert gt["SE-03"]["class"] == "gap"
    assert all(e["label_status"] == "adjudicated" for e in gt.values())


def test_adjudicators_who_disagree_produce_a_disputed_label(claims_gap, tmp_path):
    _packet(claims_gap, tmp_path / "p")
    form = tmp_path / "p" / "adjudication-form.json"
    r1 = cal.load_adjudication(_complete(form), LIB)
    p2 = _complete(form, criteria={"PR-11": {"status": "implemented"}})
    r2 = json.loads(p2.read_text())
    r2["adjudicator"]["name"] = "B. Reviewer"
    p2.write_text(json.dumps(r2))
    gt = cal.ground_truth([r1, cal.load_adjudication(p2, LIB)], LIB, "repository")["expect"]
    assert gt["PR-11"]["label_status"] == "disputed" and "disagree" in gt["PR-11"]["dispute"]
    assert gt["PR-02"]["label_status"] == "adjudicated"


# --- ledger ------------------------------------------------------------------------------

AGENT = {"kind": "agent", "id": "claude"}
HUMAN = {"kind": "human", "id": "adjudicator-1"}


def _f(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text)
    return p


def test_ledger_enforces_order_and_marks_post_observation_revisions(tmp_path):
    led = cal.Ledger(tmp_path / "ledger.jsonl")
    labels = _f(tmp_path, "labels.toml", "v1")
    assess = _f(tmp_path, "a.json", "{}")
    with pytest.raises(cal.LedgerError, match="before its labels were frozen or an adjudication packet"):
        led.append("assessment_recorded", "fx", {"a.json": assess}, AGENT)
    led.append("labels_frozen", "fx", {"labels.toml": labels}, AGENT)
    with pytest.raises(cal.LedgerError, match="already frozen"):
        led.append("labels_frozen", "fx", {"labels.toml": labels}, AGENT)
    pre = led.append("labels_revised", "fx", {"labels.toml": _f(tmp_path, "labels.toml", "v2")}, AGENT, "typo")
    assert pre["post_observation"] is False
    led.append("assessment_recorded", "fx", {"a.json": assess}, AGENT)
    post = led.append("labels_revised", "fx", {"labels.toml": _f(tmp_path, "labels.toml", "v3")}, AGENT, "fit")
    assert post["post_observation"] is True
    with pytest.raises(cal.LedgerError, match="needs a reason"):
        led.append("labels_revised", "fx", {"labels.toml": labels}, AGENT, "")
    assert led.verify()["problems"] == []
    pv = led.provenance("labels.toml", labels)
    assert pv["post_observation"] is True
    _f(tmp_path, "labels.toml", "v4 changed silently")
    assert "unrecorded change" in led.provenance("labels.toml", labels)["problem"]


def test_adjudication_must_be_human_and_name_an_issued_packet(tmp_path):
    led = cal.Ledger(tmp_path / "ledger.jsonl")
    rec = _f(tmp_path, "adj.json", "{}")
    with pytest.raises(cal.LedgerError, match="not issued"):
        led.append("adjudication_recorded", "fx", {"adj.json": rec}, HUMAN, packet="a" * 64)
    led.append("packet_issued", "fx", {"MANIFEST.json": _f(tmp_path, "MANIFEST.json", "{}")}, AGENT, packet="a" * 64)
    with pytest.raises(cal.LedgerError, match="human"):
        led.append("adjudication_recorded", "fx", {"adj.json": rec}, AGENT, packet="a" * 64)
    led.append("adjudication_recorded", "fx", {"adj.json": rec}, HUMAN, packet="a" * 64)
    assert led.verify()["problems"] == []


def test_ledger_detects_edits_and_reordering(tmp_path):
    led = cal.Ledger(tmp_path / "ledger.jsonl")
    led.append("labels_frozen", "fx", {"l.toml": _f(tmp_path, "l.toml", "x")}, AGENT)
    led.append("assessment_recorded", "fx", {"a.json": _f(tmp_path, "a.json", "{}")}, AGENT)
    lines = led.path.read_text().splitlines()
    e = json.loads(lines[0])
    e["note"] = "edited later"
    led.path.write_text(json.dumps(e) + "\n" + lines[1] + "\n")
    assert any("edited after it was written" in p for p in led.verify()["problems"])
    led.path.write_text(lines[1] + "\n" + lines[0] + "\n")
    probs = led.verify()["problems"]
    assert any("out of order" in p for p in probs) and any("before its labels were frozen" in p for p in probs)


def test_an_issued_packet_also_fixes_ground_truth_before_assessments(tmp_path):
    led = cal.Ledger(tmp_path / "ledger.jsonl")
    led.append("packet_issued", "fx", {"M.json": _f(tmp_path, "M.json", "{}")}, AGENT, packet="b" * 64)
    led.append("assessment_recorded", "fx", {"a.json": _f(tmp_path, "a.json", "{}")}, AGENT)
    assert led.verify()["problems"] == []


def test_ledger_entries_citing_a_commit_are_checked_against_git(tmp_path):
    repo = make_repo(tmp_path / "r", {"labels.toml": "v1\n"})
    commit = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    led = cal.Ledger(tmp_path / "ledger.jsonl")
    led.append("labels_frozen", "fx", {"labels.toml": repo / "labels.toml"}, AGENT, git_commit=commit)
    assert led.verify(repo)["problems"] == []
    led2 = cal.Ledger(tmp_path / "ledger2.jsonl")
    led2.append("labels_frozen", "fx", {"labels.toml": _f(tmp_path, "other.toml", "v2\n")}, AGENT, git_commit=commit)
    assert any("does not match" in p for p in led2.verify(repo)["problems"])


# --- agreement: families, ground truth -----------------------------------------------------

def _assess(tmp_path, name, family, status):
    p = tmp_path / f"{name}.json"
    p.write_text(json.dumps({"schema": "boundry-review/assessment@1",
                             "assessor": {"id": name, "kind": "agent", "family": family},
                             "target": {"fingerprint": None},
                             "outcomes": [{"criterion": "PR-11", "status": status, "confidence": "high", "summary": "x",
                                           "scope": "complete",
                                           "evidence": [{"kind": "source", "locator": "ledgerline/app.py:1"}]}]}))
    return asmt.load(p)


def test_same_family_agreement_is_flagged_and_no_accuracy_without_adjudication(claims_gap, tmp_path):
    a = agreement(LIB, LIB.select(["production-readiness"]), claims_gap,
                  [_assess(tmp_path, "c1", "anthropic", "missing"), _assess(tmp_path, "c2", "anthropic", "missing")])
    w = " ".join(a["warnings"])
    assert "not independent validation" in w and "no accuracy figure" in w and "not correctness" in w
    assert a["pairwise"][0]["same_family"] is True


def test_agreement_uses_ground_truth_only_through_the_ledger(claims_gap, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    m = _packet(claims_gap, Path("p"), ds=("production-readiness",))
    rec = _complete(Path("p") / "adjudication-form.json", criteria={"PR-11": {"status": "contradicted"}})
    for n, fam in (("c1", "anthropic"), ("o1", "openai")):
        Path(f"{n}.json").write_text(json.dumps({
            "schema": "boundry-review/assessment@1", "assessor": {"id": n, "kind": "agent", "family": fam},
            "target": {"fingerprint": None},
            "outcomes": [{"criterion": "PR-11", "status": "contradicted", "confidence": "high", "summary": "x",
                          "scope": "complete", "evidence": [{"kind": "source", "locator": "ledgerline/app.py:1"}]}]}))
    args = ["agreement", "production-readiness", str(claims_gap.root), "--assessment", "c1.json",
            "--assessment", "o1.json", "--ground-truth", str(rec), "--format", "json", "--store", "st",
            "--library", "durable-representation@2.1.0"]
    assert main(args) == 64                                        # no ledger
    assert main(args + ["--ledger", "ledger.jsonl"]) == 64         # not recorded
    led = cal.Ledger(Path("ledger.jsonl"))
    led.append("packet_issued", "claims-gap", {"p/MANIFEST.json": Path("p/MANIFEST.json")}, AGENT,
               packet=m["packet_digest"])
    led.append("adjudication_recorded", "claims-gap", {str(rec): rec}, HUMAN, packet=m["packet_digest"])
    capsys.readouterr()
    assert main(args + ["--ledger", "ledger.jsonl"]) == 0
    out = json.loads(capsys.readouterr().out)
    acc = out["assessors"]["c1"]["accuracy"]
    assert acc["scored"] > 0 and acc["labels"] == "adjudicated"
    assert out["label_provenance"][0]["last_kind"] == "adjudication_recorded"
    assert not any("not independent" in w for w in out["warnings"])  # two families


def test_adjudicated_defect_grouping_is_kept_with_the_label(claims_gap, tmp_path):
    m = _packet(claims_gap, tmp_path / "p")
    rec = cal.load_adjudication(_complete(tmp_path / "p" / "adjudication-form.json", criteria={
        "PR-11": {"status": "contradicted", "same_defect_as": ["PR-18"]}}), LIB, m)
    gt = cal.ground_truth([rec], LIB, "repository")["expect"]
    assert gt["PR-11"]["same_defect_as"] == ["PR-18"] and "same_defect_as" not in gt["PR-18"]
    form = json.loads((tmp_path / "p" / "adjudication-form.json").read_text())
    assert "not_standards_author" in form["adjudicator"]["independence"]
    assert all(c["same_defect_as"] == [] for c in form["criteria"])
