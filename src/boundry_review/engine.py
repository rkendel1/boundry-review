"""The review engine: criteria + target + assessments -> a standardized report.

Order of work for each criterion:
  1. Not applicable to this target kind?  -> listed under not_applicable.
  2. Run deterministic checks in order; the first definitive result wins.
  3. Normalize every assessor outcome for the criterion (see assessment.py).
  4. Merge (rules in `_merge`), then classify as pass / finding / gap / not_applicable.
Then per discipline: coverage, per-dimension satisfaction, gates, decision.
The decision rules come from the standard; scores never override gates.
"""

from __future__ import annotations

import datetime as _dt
import secrets
from dataclasses import dataclass

from . import __version__
from . import assessment as asmt
from .checks import CheckContext, run_check

REPORT_SCHEMA = "boundry-review/report@1"


@dataclass
class Inputs:
    assessments: list[dict]
    allow_exec: bool = False


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def new_run_id() -> str:
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")  # sortable: history order = id order
    return f"{ts}-{secrets.token_hex(3)}"


def deterministic(criterion, target, ctx: CheckContext, std) -> dict:
    """Run a criterion's checks. First definitive (non-unverified) result wins."""
    tried = []
    for chk in criterion.checks:
        res = run_check(target, chk, ctx)
        doc_subject = chk.get("document_is_subject", criterion.document_is_subject)
        status, capnote = asmt.cap_status(res.status, res.evidence, std, doc_subject)
        tried.append(f"{chk['type']}: {res.summary}")
        if status != "unverified":
            notes = [capnote] if capnote else []
            if len(tried) > 1:
                notes.append("earlier checks inconclusive: " + "; ".join(tried[:-1]))
            return {"status": status, "confidence": res.confidence, "summary": res.summary,
                    "evidence": [e | {"provenance": "engine"} for e in res.evidence],
                    "notes": notes, "source": f"check:{chk['type']}", "recommendation": None}
    return {"status": "unverified", "confidence": "low",
            "summary": "; ".join(tried) if tried else "no deterministic check; requires assessment",
            "evidence": [], "notes": [], "source": "check:none" if not tried else "check:inconclusive",
            "recommendation": None}


def _merge(det: dict, cands: list[dict], std) -> dict:
    """Combine the deterministic result with assessor candidates.

    * A deterministic 'contradicted' stands: positive evidence of a problem is
      not overridden by judgment.
    * Otherwise definitive assessor outcomes take precedence over the check
      (they can see what a path-based check cannot), and among several
      assessors the most conservative status wins.
    * Disagreements are recorded, never hidden.
    """
    rank = std.status_rank
    definitive = [c for c in cands if c["status"] != "unverified"]
    notes, evidence = [], list(det["evidence"])
    for c in cands:
        evidence += c["evidence"]
        notes += [f"{c['source']}: {n}" for n in c["notes"]]
    if det["status"] == "contradicted" or not definitive:
        chosen = det
        if definitive and det["status"] == "contradicted":
            notes.append("assessor outcome(s) overridden: deterministic check found contradicting evidence")
    else:
        on_ladder = [c for c in definitive if c["status"] in rank]
        chosen = min(on_ladder, key=lambda c: rank[c["status"]]) if on_ladder else definitive[0]
        if len({c["status"] for c in definitive}) > 1:
            notes.append("assessors disagree: " + ", ".join(f"{c['source']}={c['status']}" for c in definitive)
                         + f"; most conservative kept ({chosen['status']})")
    if det["status"] != "unverified" and chosen is not det and det["status"] != chosen["status"]:
        notes.append(f"deterministic check said '{det['status']}' ({det['summary']}); assessment said '{chosen['status']}'")
    recommendation = next((c["recommendation"] for c in [chosen, *cands] if c.get("recommendation")), None)
    return {
        "status": chosen["status"],
        "confidence": chosen["confidence"],
        "summary": chosen["summary"],
        "source": chosen["source"],
        "evidence": evidence,
        "notes": det["notes"] + notes if chosen is det else notes + (det["notes"] if det["status"] != "unverified" else []),
        "recommendation": recommendation,
    }


def classify(status: str, pass_at: str, std) -> str:
    rank = std.status_rank
    if status == "not_applicable":
        return "not_applicable"
    if status == "unverified":
        return "gap"
    if rank[status] >= rank[pass_at]:
        return "pass"
    if status == "implemented" and pass_at == "verified":
        return "gap"  # exists but not demonstrated: a verification gap, not a defect
    return "finding"


def _decision(outcomes: list[dict], coverage: float | None, std) -> tuple[str, list[str]]:
    why = []
    gate_findings = [o["criterion"] for o in outcomes if o["gate"] and o["class"] == "finding"]
    criticals = [o["criterion"] for o in outcomes if o["class"] == "finding" and o["severity"] == "critical"]
    gate_gaps = [o["criterion"] for o in outcomes if o["gate"] and o["class"] == "gap"]
    highs = [o["criterion"] for o in outcomes if o["class"] == "finding" and o["severity"] == "high"]
    if gate_findings or criticals:
        if gate_findings:
            why.append("gate(s) failed: " + ", ".join(gate_findings))
        if criticals:
            why.append("critical finding(s): " + ", ".join(criticals))
        return "blocked", why
    if gate_gaps:
        why.append("gate(s) not demonstrated: " + ", ".join(gate_gaps))
    if coverage is None or coverage < std.minimum_coverage:
        why.append(f"evidence coverage {_pct(coverage)} below the standard's minimum {_pct(std.minimum_coverage)}")
    if why:
        return "undetermined", why
    if highs:
        return "conditional", ["open high finding(s): " + ", ".join(highs)]
    return "ready", ["all gates passed, no critical or high findings, coverage meets minimum"]


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{round(x * 100)}%"


def _ratio(n: int, d: int) -> float | None:
    return round(n / d, 4) if d else None


def evaluate(library, disciplines, target, inputs: Inputs) -> dict:
    std = library.standard
    ctx = CheckContext(allow_exec=inputs.allow_exec)
    selected_ids = {c.id: c for d in disciplines for c in d.criteria}

    # Normalize assessments up front; reject outcomes for unknown/unselected criteria.
    by_criterion: dict[str, list[dict]] = {}
    rejected, providers = [], []
    for a in inputs.assessments:
        aid = a["assessor"]["id"]
        stale = asmt.is_stale(a, target)
        providers.append({"id": aid, "kind": a["assessor"].get("kind"), "model": a["assessor"].get("model"),
                          "file": a["_source"]["path"], "sha256": a["_source"]["sha256"],
                          "standard_version": a.get("standard_version"), "stale": stale})
        for raw in a["outcomes"]:
            cid = raw.get("criterion") if isinstance(raw, dict) else None
            crit = selected_ids.get(cid)
            if crit is None:
                rejected.append({"assessor": aid, "criterion": cid, "reason": "criterion not in the reviewed disciplines"})
                continue
            if target.kind not in crit.targets:
                rejected.append({"assessor": aid, "criterion": cid, "reason": f"criterion does not apply to target kind '{target.kind}'"})
                continue
            by_criterion.setdefault(cid, []).append(asmt.normalize(raw, crit, target, std, aid, stale))

    report_disciplines, all_outcomes, not_applicable = [], [], []
    for d in disciplines:
        outcomes = []
        if target.kind not in d.targets:
            not_applicable.append({"discipline": d.id, "criterion": None,
                                   "reason": f"discipline does not evaluate target kind '{target.kind}' (supports {', '.join(d.targets)})"})
            report_disciplines.append({"id": d.id, "version": d.version, "sha256": d.sha256, "title": d.title,
                                       "question": d.question, "evaluable": False, "decision": None, "label": None,
                                       "reasons": [f"target kind '{target.kind}' not supported"]})
            continue
        for c in d.criteria:
            if target.kind not in c.targets:
                not_applicable.append({"discipline": d.id, "criterion": c.id,
                                       "reason": f"criterion does not evaluate target kind '{target.kind}'"})
                continue
            det = deterministic(c, target, ctx, std)
            merged = _merge(det, by_criterion.get(c.id, []), std)
            cls = classify(merged["status"], c.pass_at, std)
            outcomes.append({
                "id": f"{d.id}/{c.id}",
                "discipline": d.id,
                "criterion": c.id,
                "title": c.title,
                "question": c.question,
                "dimension": c.dimension,
                "gate": c.gate,
                "severity": c.severity,
                "pass_at": c.pass_at,
                "status": merged["status"],
                "class": cls,
                "confidence": merged["confidence"],
                "summary": merged["summary"],
                "source": merged["source"],
                "evidence": merged["evidence"],
                "notes": merged["notes"],
                "recommendation": merged["recommendation"] or (c.recommendation if cls in ("finding", "gap") else None),
                "required_evidence": c.evidence,
            })
        applicable = [o for o in outcomes if o["class"] != "not_applicable"]
        evaluated = [o for o in applicable if o["class"] in ("pass", "finding")]
        coverage = _ratio(len(evaluated), len(applicable))
        dims = []
        for dim in d.dimensions:
            ds = [o for o in applicable if o["dimension"] == dim]
            if not ds:
                continue
            ev = [o for o in ds if o["class"] in ("pass", "finding")]
            dims.append({"id": dim, "criteria": len(ds), "evaluated": len(ev),
                         "coverage": _ratio(len(ev), len(ds)),
                         "satisfaction": _ratio(sum(o["class"] == "pass" for o in ev), len(ev))})
        decision, reasons = _decision(applicable, coverage, std)
        counts = {s: sum(o["class"] == "finding" and o["severity"] == s for o in outcomes) for s in std.severity_rank}
        report_disciplines.append({
            "id": d.id, "version": d.version, "sha256": d.sha256, "title": d.title, "question": d.question,
            "evaluable": True, "decision": decision, "label": d.labels.get(decision, decision),
            "reasons": reasons, "coverage": coverage,
            "satisfaction": _ratio(sum(o["class"] == "pass" for o in evaluated), len(evaluated)),
            "dimensions": dims,
            "findings_by_severity": counts,
            "gates": {k: [o["criterion"] for o in outcomes if o["gate"] and o["class"] == k]
                      for k in ("pass", "finding", "gap", "not_applicable")},
            "totals": {k: sum(o["class"] == k for o in outcomes) for k in ("pass", "finding", "gap", "not_applicable")},
        })
        all_outcomes += outcomes

    evaluable = [d for d in report_disciplines if d["evaluable"]]
    order = std.decision_order
    overall = min((d["decision"] for d in evaluable), key=order.index) if evaluable else "undetermined"
    sev_rank = std.severity_rank
    findings = sorted((o for o in all_outcomes if o["class"] == "finding"),
                      key=lambda o: (-sev_rank[o["severity"]], not o["gate"], o["id"]))
    return {
        "schema": REPORT_SCHEMA,
        "run_id": new_run_id(),
        "created_at": _now(),
        "engine": {"name": "boundry-review", "version": __version__},
        "standard": {"id": std.id, "version": std.version, "sha256": std.sha256},
        "target": target.describe(),
        "options": {"allow_exec": inputs.allow_exec},
        "providers": providers,
        "previous_run": None,
        "overall": {
            "decision": overall,
            "evaluable_disciplines": len(evaluable),
            "not_evaluable_disciplines": [d["id"] for d in report_disciplines if not d["evaluable"]],
        },
        "disciplines": report_disciplines,
        "findings": [o["id"] for o in findings],
        "gaps": [o["id"] for o in all_outcomes if o["class"] == "gap"],
        "outcomes": all_outcomes,
        "not_applicable": not_applicable,
        "rejected_assessment_outcomes": rejected,
    }
