"""Agreement: do different assessors, given the same criteria and target, reach
consistent conclusions? And, if expectations exist, are they right?

Each assessment is evaluated on its own through the full engine (the same
verification, caps and scope rules), so what is compared is the conclusion the
engine would reach with that assessor, not the assessor's raw claims. Raw
claims are kept alongside to show over-claiming.

Disagreement is reported, never resolved here.

Expectations file (TOML), optional:
  [meta]
  labelled_by = "who decided these, and whether confirmed"
  [[expect]]
  criterion = "PR-08"
  class = "finding"                         # pass | finding | gap | not_applicable, or a list of acceptable classes
  statuses = ["missing", "contradicted"]    # optional: acceptable statuses
  material = true                           # a finding that must not be missed
  why = "..."
"""

from __future__ import annotations

import itertools
import tomllib
from pathlib import Path

from .engine import Inputs, evaluate

CLASSES = ("pass", "finding", "gap", "not_applicable")


def load_expectations(path: Path) -> dict:
    data = tomllib.loads(Path(path).read_text())
    return {"meta": data.get("meta", {}), "expect": {e["criterion"]: e for e in data.get("expect", [])}}


def _kappa(a: list[str], b: list[str]) -> float | None:
    n = len(a)
    if n == 0:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in CLASSES)
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


def agreement(library, disciplines, target, assessments: list[dict], expectations: dict | None = None) -> dict:
    baseline = evaluate(library, disciplines, target, Inputs(assessments=[]))
    ids = [o["id"] for o in baseline["outcomes"]]
    crit_of = {o["id"]: o["criterion"] for o in baseline["outcomes"]}
    per = {}
    for a in assessments:
        aid = a["assessor"]["id"]
        if aid in per:
            raise ValueError(f"two assessments share assessor id '{aid}'; give each a distinct id")
        rep = evaluate(library, disciplines, target, Inputs(assessments=[a]))
        raw = {o.get("criterion"): o for o in a["outcomes"] if isinstance(o, dict)}
        per[aid] = {"report": rep, "by_id": {o["id"]: o for o in rep["outcomes"]}, "raw": raw,
                    "rejected": rep["rejected_assessment_outcomes"]}

    names = list(per)
    rows, disagreements = [], []
    for oid in ids:
        cid = crit_of[oid]
        cells = {}
        for name in names:
            o = per[name]["by_id"][oid]
            r = per[name]["raw"].get(cid)
            cells[name] = {"addressed": r is not None, "claimed": r.get("status") if r else None,
                           "status": o["status"], "class": o["class"], "gap_reason": o["gap_reason"],
                           "interpretation": o["interpretation"]["text"] if o["source"].startswith("assessment:") else None}
        classes = {c["class"] for c in cells.values()}
        statuses = {c["status"] for c in cells.values()}
        row = {"id": oid, "criterion": cid, "baseline": baseline_class(baseline, oid),
               "class_agree": len(classes) == 1, "status_agree": len(statuses) == 1, "assessors": cells}
        rows.append(row)
        if len(classes) > 1:
            disagreements.append(row)

    pairwise = []
    for x, y in itertools.combinations(names, 2):
        cx = [per[x]["by_id"][i]["class"] for i in ids]
        cy = [per[y]["by_id"][i]["class"] for i in ids]
        fx = {i for i in ids if per[x]["by_id"][i]["class"] == "finding"}
        fy = {i for i in ids if per[y]["by_id"][i]["class"] == "finding"}
        pairwise.append({"a": x, "b": y,
                         "class_agreement": round(sum(p == q for p, q in zip(cx, cy)) / len(ids), 3) if ids else None,
                         "cohens_kappa_class": _kappa(cx, cy),
                         "finding_jaccard": round(len(fx & fy) / len(fx | fy), 3) if fx | fy else None})

    findings_of = {n: {i for i in ids if per[n]["by_id"][i]["class"] == "finding"} for n in names}
    assessors = {}
    for n in names:
        raw, by = per[n]["raw"], per[n]["by_id"]
        submitted = sum(len(o.get("evidence") or []) for o in raw.values())
        discarded = sum(sum("evidence discarded" in note for note in by[i]["notes"] if note.startswith(f"assessment:{n}:"))
                        for i in ids)
        capped = sum(any(note.startswith(f"assessment:{n}:") and "capped" in note for note in by[i]["notes"]) for i in ids)
        others = set().union(*(findings_of[m] for m in names if m != n)) if len(names) > 1 else set()
        s = {"addressed": sum(c in raw for c in crit_of.values()),
             "evidence_submitted": submitted, "evidence_discarded": discarded,
             "evidence_survival": round(1 - discarded / submitted, 3) if submitted else None,
             "over_claims_capped": capped,
             "rejected_outcomes": len(per[n]["rejected"]),
             "classes": {c: sum(by[i]["class"] == c for i in ids) for c in CLASSES},
             "unique_findings": sorted(findings_of[n] - others),
             "decision": per[n]["report"]["overall"]["decision"]}
        if expectations:
            s["accuracy"] = _accuracy(by, crit_of, expectations["expect"])
        assessors[n] = s

    return {
        "schema": "boundry-review/agreement@1",
        "target": baseline["target"],
        "standard": baseline["standard"],
        "library": baseline["library"],
        "criteria": len(ids),
        "assessors": assessors,
        "overall": {
            "class_agreement_all": round(sum(r["class_agree"] for r in rows) / len(rows), 3) if rows else None,
            "status_agreement_all": round(sum(r["status_agree"] for r in rows) / len(rows), 3) if rows else None,
            "material_finding_agreement": _material_agreement(rows),
        },
        "pairwise": pairwise,
        "disagreements": disagreements,
        "rows": rows,
        "expectations": expectations["meta"] if expectations else None,
        "baseline": {"description": "engine with deterministic checks only, no assessor",
                     "classes": {c: sum(o["class"] == c for o in baseline["outcomes"]) for c in CLASSES},
                     "accuracy": _accuracy({o["id"]: o for o in baseline["outcomes"]}, crit_of, expectations["expect"])
                     if expectations else None},
    }


def baseline_class(baseline: dict, oid: str) -> str:
    return next(o["class"] for o in baseline["outcomes"] if o["id"] == oid)


def _material_agreement(rows) -> float | None:
    """Of criteria any assessor found to be a finding, the share all assessors found."""
    any_f = [r for r in rows if any(c["class"] == "finding" for c in r["assessors"].values())]
    if not any_f:
        return None
    return round(sum(all(c["class"] == "finding" for c in r["assessors"].values()) for r in any_f) / len(any_f), 3)


def _accuracy(by_id, crit_of, expect) -> dict:
    scored, correct, missed, false_f, false_p, status_ok, status_n = 0, 0, [], [], [], 0, 0
    for oid, cid in crit_of.items():
        e = expect.get(cid)
        if not e:
            continue
        o = by_id[oid]
        scored += 1
        ok = e["class"] if isinstance(e["class"], list) else [e["class"]]
        correct += o["class"] in ok
        if e.get("material") and ok == ["finding"] and o["class"] != "finding":
            missed.append(cid)
        if ok == ["pass"] and o["class"] == "finding":
            false_f.append(cid)
        if "pass" not in ok and o["class"] == "pass":
            false_p.append(cid)
        if e.get("statuses"):
            status_n += 1
            status_ok += o["status"] in e["statuses"]
    return {"scored": scored, "class_accuracy": round(correct / scored, 3) if scored else None,
            "status_accuracy": round(status_ok / status_n, 3) if status_n else None,
            "missed_material_findings": missed, "false_findings": false_f, "false_passes": false_p}
