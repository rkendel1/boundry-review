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
  label_status = "adjudicated"              # draft (default) | disputed | adjudicated
  adjudicated_by = "..."                    # who settled it; required for adjudicated
  dispute = "..."                           # for disputed: what is contested and why

Adjudicated labels normally come from independent human adjudication records
(calibration.ground_truth), checked against the calibration ledger.

Assessor independence: an assessment may name `assessor.family` (e.g.
"anthropic", "openai", "human"). Agreement between assessors of one family is
reported as such; it is not independent validation.

Accuracy is computed only against adjudicated labels. Draft labels are scored
separately and reported as provisional; disputed labels are not scored. A label
written by the engine's author is a draft, whatever it says.
"""

from __future__ import annotations

import itertools
import tomllib
from pathlib import Path

from .engine import Inputs, evaluate

CLASSES = ("pass", "finding", "gap", "not_applicable")


LABEL_STATUSES = ("draft", "disputed", "adjudicated")


def load_expectations(path: Path) -> dict:
    data = tomllib.loads(Path(path).read_text())
    expect = {}
    for e in data.get("expect", []):
        e.setdefault("label_status", "draft")
        if e["label_status"] not in LABEL_STATUSES:
            raise ValueError(f"{path}: {e['criterion']}: label_status must be one of {', '.join(LABEL_STATUSES)}")
        if e["label_status"] == "adjudicated" and not e.get("adjudicated_by"):
            raise ValueError(f"{path}: {e['criterion']}: an adjudicated label must name adjudicated_by")
        if e["label_status"] == "disputed" and not e.get("dispute"):
            raise ValueError(f"{path}: {e['criterion']}: a disputed label must say what is disputed (dispute)")
        expect[e["criterion"]] = e
    return {"meta": data.get("meta", {}), "expect": expect}


def _kappa(a: list[str], b: list[str]) -> float | None:
    n = len(a)
    if n == 0:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in CLASSES)
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


def family(a: dict) -> str:
    return str(a["assessor"].get("family") or "unspecified")


def agreement(library, disciplines, target, assessments: list[dict], expectations: dict | None = None,
              context: dict | None = None, provenance: list[dict] | None = None) -> dict:
    context = context or {}
    families = {a["assessor"]["id"]: family(a) for a in assessments}
    baseline = evaluate(library, disciplines, target, Inputs(assessments=[], context=context))
    # One row per capability: a lens shares its owner's evaluation, so scoring it again would double count.
    ids, crit_of = [], {}
    for o in baseline["outcomes"]:
        key = o.get("owner") or o["criterion"]
        if key not in crit_of.values():
            ids.append(o["id"])
            crit_of[o["id"]] = key
    per = {}
    for a in assessments:
        aid = a["assessor"]["id"]
        if aid in per:
            raise ValueError(f"two assessments share assessor id '{aid}'; give each a distinct id")
        rep = evaluate(library, disciplines, target, Inputs(assessments=[a], context=context))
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
            sev = next((x["severity"] for x in per[name]["by_id"][oid].get("severity_opinions", [])), None)
            cells[name]["severity_opinion"] = sev
        classes = {c["class"] for c in cells.values()}
        statuses = {c["status"] for c in cells.values()}
        label = (expectations or {}).get("expect", {}).get(cid)
        row = {"id": oid, "criterion": cid, "baseline": baseline_class(baseline, oid),
               "severity": per[names[0]]["by_id"][oid]["severity"] if names else None,
               "class_agree": len(classes) == 1, "status_agree": len(statuses) == 1,
               "label": None if not label else {"class": label["class"], "label_status": label["label_status"]},
               "assessors": cells}
        rows.append(row)
        if len(classes) > 1:
            disagreements.append(row)

    pairwise = []
    for x, y in itertools.combinations(names, 2):
        cx = [per[x]["by_id"][i]["class"] for i in ids]
        cy = [per[y]["by_id"][i]["class"] for i in ids]
        fx = {i for i in ids if per[x]["by_id"][i]["class"] == "finding"}
        fy = {i for i in ids if per[y]["by_id"][i]["class"] == "finding"}
        pairwise.append({"a": x, "b": y, "same_family": families[x] == families[y] != "unspecified",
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
             "evidence_rejection_rate": round(discarded / submitted, 3) if submitted else None,
             "challenges": per[n]["report"].get("challenges", []),
             "over_claims_capped": capped,
             "rejected_outcomes": len(per[n]["rejected"]),
             "classes": {c: sum(by[i]["class"] == c for i in ids) for c in CLASSES},
             "unique_findings": sorted(findings_of[n] - others),
             "decision": per[n]["report"]["overall"]["decision"], "family": families[n]}
        if expectations:
            s["accuracy"] = _accuracy(by, crit_of, expectations["expect"], "adjudicated")
            s["accuracy_unadjudicated"] = _accuracy(by, crit_of, expectations["expect"], "draft")
        assessors[n] = s

    # Disagreements an adjudicated label settles are resolved (someone was wrong);
    # the rest stay open until a person decides. Nothing here picks a winner.
    exp = (expectations or {}).get("expect", {})
    unresolved = [r["criterion"] for r in disagreements
                  if not exp.get(r["criterion"]) or exp[r["criterion"]]["label_status"] != "adjudicated"]
    status_only = [{"criterion": r["criterion"], "class": next(iter(r["assessors"].values()))["class"],
                    "statuses": {n: c["status"] for n, c in r["assessors"].items()}}
                   for r in rows if r["class_agree"] and not r["status_agree"]]
    severity = []
    for r in rows:
        ops = {n: c["severity_opinion"] for n, c in r["assessors"].items() if c["severity_opinion"]}
        if ops and (len(set(ops.values())) > 1 or set(ops.values()) != {r["severity"]}):
            severity.append({"criterion": r["criterion"], "criterion_severity": r["severity"], "opinions": ops})

    warnings = ["Agreement measures consistency between assessors, not correctness. Accuracy is reported only "
                "against adjudicated labels."]
    known = {f for f in families.values() if f != "unspecified"}
    unspecified = sorted(n for n, f in families.items() if f == "unspecified")
    if unspecified:
        warnings.append(f"assessor family not recorded for {', '.join(unspecified)}: whether they are independent "
                        "of each other cannot be judged")
    if len(known) == 1 and len(families) > 1 and not unspecified:
        warnings.append(f"every assessor is from one family ({next(iter(known))}): their agreement is not "
                        "independent validation")
    for pr in pairwise:
        if pr["same_family"]:
            warnings.append(f"{pr['a']} and {pr['b']} are from the same family ({families[pr['a']]}); their "
                            "agreement may reflect shared training, not independent judgment")
    if not exp or not any(e["label_status"] == "adjudicated" for e in exp.values()):
        warnings.append("no adjudicated labels: no accuracy figure exists for this target")
    for pv in provenance or []:
        if pv.get("problem"):
            warnings.append(f"labels {pv['path']}: {pv['problem']}")
        elif pv.get("post_observation"):
            warnings.append(f"labels {pv['path']} were revised after results were seen (ledger entry "
                            f"{pv['last_entry']}); scores against them are not blind")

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
        "unresolved_disagreements": unresolved,
        "status_disagreements": status_only,
        "severity_disagreements": severity,
        "labels": None if not expectations else {
            k: sum(e["label_status"] == k for c, e in exp.items() if c in crit_of.values()) for k in LABEL_STATUSES},
        "disputed_labels": [{"criterion": c, "dispute": e["dispute"]} for c, e in exp.items()
                            if e["label_status"] == "disputed" and c in crit_of.values()],
        "context": context,
        "warnings": warnings,
        "label_provenance": provenance or [],
        "rows": rows,
        "expectations": expectations["meta"] if expectations else None,
        "baseline": {"description": "engine with deterministic checks only, no assessor",
                     "classes": {c: sum(o["class"] == c for o in baseline["outcomes"]) for c in CLASSES},
                     "accuracy": _accuracy({o["id"]: o for o in baseline["outcomes"]}, crit_of, expectations["expect"],
                                           "adjudicated") if expectations else None,
                     "accuracy_unadjudicated": _accuracy({o["id"]: o for o in baseline["outcomes"]}, crit_of,
                                                         expectations["expect"], "draft") if expectations else None},
    }


def baseline_class(baseline: dict, oid: str) -> str:
    return next(o["class"] for o in baseline["outcomes"] if o["id"] == oid)


def _material_agreement(rows) -> float | None:
    """Of criteria any assessor found to be a finding, the share all assessors found."""
    any_f = [r for r in rows if any(c["class"] == "finding" for c in r["assessors"].values())]
    if not any_f:
        return None
    return round(sum(all(c["class"] == "finding" for c in r["assessors"].values()) for r in any_f) / len(any_f), 3)


def _accuracy(by_id, crit_of, expect, label_status: str) -> dict:
    """Score against labels of one status. False positive: a finding the label does not allow.
    False negative: no finding where the label requires one. False pass: a pass the label does not allow."""
    scored, correct, missed, false_f, false_p, status_ok, status_n = 0, 0, [], [], [], 0, 0
    fp, fn = [], []
    for oid, cid in crit_of.items():
        e = expect.get(cid)
        if not e or e.get("label_status", "draft") != label_status:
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
        if o["class"] == "finding" and "finding" not in ok:
            fp.append(cid)
        if ok == ["finding"] and o["class"] != "finding":
            fn.append(cid)
        if e.get("statuses"):
            status_n += 1
            status_ok += o["status"] in e["statuses"]
    return {"labels": label_status, "scored": scored,
            "class_accuracy": round(correct / scored, 3) if scored else None,
            "status_accuracy": round(status_ok / status_n, 3) if status_n else None,
            "missed_material_findings": missed, "false_findings": false_f, "false_passes": false_p,
            "false_positives": fp, "false_negatives": fn}
