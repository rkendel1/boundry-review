"""The review engine: criteria + target + assessments -> a standardized report.

Order of work for each criterion:
  1. Not applicable to this target kind?  -> listed under not_applicable.
  2. Run deterministic checks in order; the first definitive result wins.
  3. Normalize every assessor outcome for the criterion (see assessment.py).
  4. Merge (rules in `_merge`), then classify as pass / finding / gap /
     not_applicable, taking the criterion's scope for this target kind into
     account. Every gap gets a reason.
Then per discipline: coverage, per-dimension satisfaction, gates, decision.
The decision rules come from the standard; scores never override gates.
"""

from __future__ import annotations

import datetime as _dt
import platform
import secrets
import subprocess
import sys
import time
from dataclasses import dataclass, field

from . import __version__
from . import assessment as asmt
from . import defects
from .applicability import Resolver
from .checks import CheckContext, run_check

REPORT_SCHEMA = "boundry-review/report@2"


@dataclass
class Inputs:
    assessments: list[dict]
    allow_exec: bool = False
    as_of: float = field(default_factory=time.time)  # reference time for time-dependent checks
    context: dict = field(default_factory=dict)       # reviewer-declared applicability facts (--context)


def _iso(ts: float) -> str:
    return _dt.datetime.fromtimestamp(ts, _dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def new_run_id() -> str:
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")  # sortable: history order = id order
    return f"{ts}-{secrets.token_hex(3)}"


def environment() -> dict:
    try:
        git = subprocess.run(["git", "--version"], capture_output=True, text=True, timeout=10).stdout.strip()
    except OSError:
        git = None
    return {"python": sys.version.split()[0], "implementation": platform.python_implementation(),
            "platform": platform.platform(), "git": git}


def deterministic(criterion, target, ctx: CheckContext, std) -> dict:
    """Run a criterion's checks. First definitive (non-unverified) result wins."""
    tried, reasons = [], []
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
                    "notes": notes, "source": f"check:{chk['type']}", "recommendation": None, "gap_reason": None}
        reasons.append(res.gap_reason or "insufficient_evidence")
    # Most informative reason: lack of access outranks lack of findings.
    order = ["inaccessible", "outside_target_scope", "insufficient_evidence", "not_examined"]
    reason = min(reasons, key=order.index) if reasons else "not_examined"
    return {"status": "unverified", "confidence": "low",
            "summary": "; ".join(tried) if tried else "no deterministic check; requires assessment",
            "evidence": [], "notes": [], "source": "check:none" if not tried else "check:inconclusive",
            "recommendation": None, "gap_reason": reason}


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
    gap_reason = chosen.get("gap_reason")
    if chosen is det and det["status"] == "unverified" and cands:
        # Assessors addressed it but could not settle it: use their reason, unless the check had a stronger one.
        a_reasons = [c["gap_reason"] for c in cands if c.get("gap_reason")]
        if a_reasons and det["gap_reason"] in ("not_examined", "insufficient_evidence"):
            gap_reason = "inaccessible" if "inaccessible" in a_reasons else a_reasons[0]
    recommendation = next((c["recommendation"] for c in [chosen, *cands] if c.get("recommendation")), None)
    return {
        "status": chosen["status"],
        "confidence": chosen["confidence"],
        "interpretation": {"by": chosen["source"], "text": chosen["summary"]},
        "source": chosen["source"],
        "evidence": evidence,
        "notes": det["notes"] + notes if chosen is det else notes + (det["notes"] if det["status"] != "unverified" else []),
        "recommendation": recommendation,
        "gap_reason": gap_reason,
        "dissent": [{"by": c["source"], "status": c["status"]} for c in definitive
                    if c is not chosen and c["status"] != chosen["status"]],
    }


def classify(status: str, pass_at: str, std, *, scope: str = "full", evidence: list | None = None) -> tuple[str, str | None]:
    """Return (class, gap_reason)."""
    rank = std.status_rank
    if status == "not_applicable":
        return "not_applicable", None
    if status == "unverified":
        return "gap", None  # reason supplied by the merge
    outside = any(e["kind"] in std.outside_target_kinds for e in evidence or [])
    if scope == "external" and not outside and rank.get(status, -1) < rank[pass_at]:
        # The capability may be provided outside the target (infrastructure, a provider's
        # settings). The target can show that it is present; it cannot show that it is
        # absent or broken, so nothing short of a pass is a conclusion. (Library 2.1+.)
        return "gap", "outside_target_scope"
    if scope == "partial" and not outside:
        # The target shows only part of the picture. A pass, an absence, or a claim
        # ('designed') is not conclusive; only positive evidence of a weakness
        # (contradicted, partial) is.
        if status not in ("contradicted", "partial"):
            return "gap", "outside_target_scope"
    if rank[status] >= rank[pass_at]:
        return "pass", None
    if status == "implemented" and pass_at == "verified":
        return "gap", "verification_required"  # exists but not demonstrated: not a defect
    return "finding", None


def _gate_name(o: dict) -> str:
    return o["criterion"] + (" (provisional gate)" if o.get("gate_status") == "provisional" else "")


def _decision(outcomes: list[dict], coverage: float | None, std) -> tuple[str, list[str]]:
    why = []
    gate_findings = [_gate_name(o) for o in outcomes if o["gate"] and o["class"] == "finding"]
    criticals = [o["criterion"] for o in outcomes if o["class"] == "finding" and o["severity"] == "critical"]
    gate_gaps = [_gate_name(o) for o in outcomes if o["gate"] and o["class"] == "gap"]
    highs = [o["criterion"] for o in outcomes if o["class"] == "finding" and o["severity"] == "high"]
    gate_na = [o["criterion"] for o in outcomes if o["gate"] and o["class"] == "not_applicable"
               and o["source"] != "applicability"]
    gate_rule = [o["criterion"] for o in outcomes if o["gate"] and o["source"] == "applicability"]
    note = [f"gate(s) marked not applicable by an assessor: {', '.join(gate_na)}"] if gate_na else []
    note += [f"gate(s) not applicable by deterministic rule: {', '.join(gate_rule)}"] if gate_rule else []
    provisional = [o["criterion"] for o in outcomes if o.get("gate_status") == "provisional"
                   and o["class"] in ("finding", "gap")]
    note += [f"provisional gate(s) affect this decision: {', '.join(provisional)}. They act as gates, "
             "but the standard's owner has not yet confirmed them as gates"] if provisional else []
    if gate_findings or criticals:
        if gate_findings:
            why.append("gate(s) failed: " + ", ".join(gate_findings))
        if criticals:
            why.append("critical finding(s): " + ", ".join(criticals))
        return "blocked", why + note
    if gate_gaps:
        why.append("gate(s) not demonstrated: " + ", ".join(gate_gaps))
    if coverage is None or coverage < std.minimum_coverage:
        why.append(f"evidence coverage {_pct(coverage)} below the standard's minimum {_pct(std.minimum_coverage)}")
    if why:
        return "undetermined", why + note
    if highs:
        return "conditional", ["open high finding(s): " + ", ".join(highs)] + note
    return "ready", ["all gates passed, no critical or high findings, coverage meets minimum"] + note


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{round(x * 100)}%"


def _ratio(n: int, d: int) -> float | None:
    return round(n / d, 4) if d else None


def _uses_applicability(library, disciplines) -> bool:
    return any(d.applies_when for d in disciplines) or any(
        library.owner(c).applies_when or library.owner(c).applies_unless or c.applies_when or c.applies_unless
        for d in disciplines for c in d.criteria)


CHALLENGE_KINDS = ("ambiguous", "compound", "unanswerable", "severity", "applicability", "missing_requirement",
                   "status_definition")


def evaluate(library, disciplines, target, inputs: Inputs) -> dict:
    std = library.standard
    ctx = CheckContext(allow_exec=inputs.allow_exec, as_of=inputs.as_of)
    selected = [c for d in disciplines for c in d.criteria]
    # Assessors answer the criterion that owns a capability. A lens (ref) is
    # evaluated through its owner, even when the owner's discipline is not selected.
    answerable = {}
    for c in selected:
        o = library.owner(c)
        answerable[o.id] = o
    lens_of = {c.id: c.ref for c in selected if c.ref}
    # File classification is library data from 2.1 on; older libraries set none and keep the
    # built-in classifier. Reset for every run: a target object may be reused across libraries.
    target.path_kinds = std.path_kinds
    resolver = (Resolver(target, inputs.context, undetected_is_unknown=std.rule("undetected_is_unknown"))
                if _uses_applicability(library, disciplines) else None)

    # Normalize assessments up front; reject outcomes for unknown/unselected or duplicated criteria.
    by_criterion: dict[str, list[dict]] = {}
    rejected, providers, challenges = [], [], []
    for a in inputs.assessments:
        aid = a["assessor"]["id"]
        stale = asmt.is_stale(a, target)
        dups = asmt.duplicate_criteria(a)
        providers.append({"id": aid, "kind": a["assessor"].get("kind"), "model": a["assessor"].get("model"),
                          "version": a["assessor"].get("version"), "produced_at": a.get("produced_at"),
                          "file": a["_source"]["path"], "sha256": a["_source"]["sha256"],
                          "standard_version": a.get("standard_version"), "stale": stale})
        for ch in a.get("challenges") or []:
            if not isinstance(ch, dict):
                continue
            challenges.append({"assessor": aid, "criterion": ch.get("criterion"),
                               "kind": ch.get("kind") if ch.get("kind") in CHALLENGE_KINDS else "other",
                               "rationale": str(ch.get("rationale") or "")[:2000],
                               "proposed": ch.get("proposed")})
        for raw in a["outcomes"]:
            cid = raw.get("criterion") if isinstance(raw, dict) else None
            crit = answerable.get(cid)
            if cid in dups:
                rejected.append({"assessor": aid, "criterion": cid,
                                 "reason": "assessor answered this criterion more than once; all its answers are void"})
                continue
            if crit is None:
                if cid in lens_of:
                    reason = f"{cid} is a lens on {lens_of[cid]}; answer {lens_of[cid]}, which owns the capability"
                elif (r := library.retired(cid)):
                    reason = (f"{cid} was retired ({r['reason']}); answer "
                              f"{', '.join(r['replaced_by']) or 'nothing: it has no replacement'}")
                else:
                    reason = "criterion not in the reviewed disciplines"
                rejected.append({"assessor": aid, "criterion": cid, "reason": reason})
                continue
            if target.kind not in crit.targets:
                rejected.append({"assessor": aid, "criterion": cid,
                                 "reason": f"criterion does not apply to target kind '{target.kind}'"})
                continue
            cand = asmt.normalize(raw, crit, target, std, aid, stale)
            if isinstance(raw.get("severity_opinion"), str):
                cand["severity_opinion"] = raw["severity_opinion"] if raw["severity_opinion"] in std.severity_rank else None
            by_criterion.setdefault(cid, []).append(cand)

    owner_cache: dict[tuple, dict] = {}   # owner + applicability -> result, shared by every lens
    applicability_challenges = []

    def owner_result(owner, when, unless):
        key = (owner.id, when, unless)
        if key in owner_cache:
            return owner_cache[key]
        state, reasons = ("applies", []) if resolver is None or not (when or unless) else resolver.evaluate(when, unless)
        cands = by_criterion.get(owner.id, [])
        if state == "not_applicable":
            for cd in cands:
                rejected.append({"assessor": cd["source"].split(":", 1)[1], "criterion": owner.id,
                                 "reason": "not applicable by deterministic rule (" + "; ".join(reasons)
                                 + "); an assessor can challenge this, not override it"})
            res = {"applicability": (state, reasons), "merged": None}
        else:
            if state == "applies" and (when or unless):
                for cd in [cd for cd in cands if cd["status"] == "not_applicable"]:
                    applicability_challenges.append({"assessor": cd["source"].split(":", 1)[1], "criterion": owner.id,
                                                     "assessor_reason": cd["summary"],
                                                     "rule": "the applicability rules hold for this target"})
                    rejected.append({"assessor": cd["source"].split(":", 1)[1], "criterion": owner.id,
                                     "reason": "assessor marked not_applicable, but the deterministic applicability "
                                               "rules hold; recorded as a challenge"})
                cands = [cd for cd in cands if cd["status"] != "not_applicable"]
            det = deterministic(owner, target, ctx, std)
            res = {"applicability": (state, reasons), "merged": _merge(det, cands, std), "cands": cands}
        owner_cache[key] = res
        return res

    report_disciplines, all_outcomes, not_applicable = [], [], []
    for d in disciplines:
        outcomes = []
        d_state, d_reasons = ("applies", [])
        if target.kind in d.targets and d.applies_when and resolver is not None:
            d_state, d_reasons = resolver.evaluate(d.applies_when, ())
        if target.kind not in d.targets or d_state == "not_applicable":
            why = (f"discipline does not evaluate target kind '{target.kind}' (supports {', '.join(d.targets)})"
                   if target.kind not in d.targets else "discipline not applicable: " + "; ".join(d_reasons))
            not_applicable.append({"discipline": d.id, "criterion": None, "reason": why})
            report_disciplines.append({"id": d.id, "version": d.version, "sha256": d.sha256, "title": d.title,
                                       "question": d.question, "calibration": d.calibration, "evaluable": False,
                                       "decision": None, "label": None,
                                       "reasons": [f"target kind '{target.kind}' not supported"
                                                   if target.kind not in d.targets else why]})
            continue
        for c in d.criteria:
            if target.kind not in c.targets:
                not_applicable.append({"discipline": d.id, "criterion": c.id,
                                       "reason": f"criterion does not evaluate target kind '{target.kind}'"})
                continue
            owner = library.owner(c)
            owner_d = library.disciplines.get(owner.discipline)
            inherited = owner_d.applies_when if c.ref and owner_d else ()
            when = tuple(dict.fromkeys((*d.applies_when, *inherited, *owner.applies_when, *c.applies_when)))
            unless = tuple(dict.fromkeys((*owner.applies_unless, *c.applies_unless)))
            res = owner_result(owner, when, unless)
            state, reasons = res["applicability"]
            scope = owner.scope_for(target.kind)
            extra = {}
            if c.ref:
                extra |= {"owner": owner.id, "owner_discipline": owner.discipline, "lens": c.lens}
            if owner.capability:
                extra["capability"] = owner.capability
            if owner.kind == "outcome":
                extra |= {"kind": "outcome", "outcome_of": list(owner.outcome_of)}
            if c.builds_on or owner.builds_on:
                extra["builds_on"] = list(dict.fromkeys((*owner.builds_on, *c.builds_on)))
            if owner.status_labels:
                extra["status_labels"] = dict(owner.status_labels)
            if c.gate and c.gate_status != "established":
                extra["gate_status"] = c.gate_status
            if when or unless:
                extra["applicability"] = {"state": state, "reasons": reasons, "applies_when": list(when),
                                          "applies_unless": list(unless)}
            base = {"id": f"{d.id}/{c.id}", "discipline": d.id, "criterion": c.id,
                    "title": c.title or owner.title, "question": c.question or owner.question,
                    "dimension": c.dimension, "gate": c.gate, "severity": c.severity, "pass_at": owner.pass_at,
                    "scope": scope}
            if state == "not_applicable":
                not_applicable.append({"discipline": d.id, "criterion": c.id, "reason": "; ".join(reasons)})
                outcomes.append(base | {
                    "status": "not_applicable", "class": "not_applicable", "gap_reason": None, "confidence": "high",
                    "interpretation": {"by": "applicability", "text": "; ".join(reasons)}, "source": "applicability",
                    "evidence": [e | {"provenance": "engine"} for p in (*when, *unless)
                                 for e in resolver.fact(p)["evidence"]],
                    "dissent": [], "notes": [], "recommendation": None, "required_evidence": owner.evidence} | extra)
                continue
            merged = res["merged"]
            notes = list(merged["notes"])
            cls, scope_reason = classify(merged["status"], owner.pass_at, std, scope=scope, evidence=merged["evidence"])
            gap_reason = (scope_reason or merged["gap_reason"] or "insufficient_evidence") if cls == "gap" else None
            if scope_reason == "outside_target_scope":
                notes.append(f"from a {target.kind}, this criterion can only be partly established; "
                             "a conclusion needs observation or external evidence")
            settled_by_assessor = (state == "unknown" and cls == "not_applicable"
                                   and std.rule("assessed_not_applicable_settles_unknown")
                                   and merged["source"].startswith("assessment:")
                                   and any(cd["status"] == "not_applicable" and cd.get("scope_declared") == "complete"
                                           for cd in res.get("cands", [])))
            if settled_by_assessor:
                notes.append("applicability could not be settled by the rules (" + "; ".join(reasons) + "); "
                             f"settled as not applicable by {merged['source']} after complete inspection, "
                             "with cited evidence. A reviewer declaration (--context) would settle it for every run.")
            elif state == "unknown" and cls != "pass":
                notes.append("applicability unknown (" + "; ".join(reasons) + "); not counted as a finding. "
                             "Declare the fact with --context to settle it.")
                cls, gap_reason = "gap", "applicability_unknown"
            opinions = [{"by": cd["source"], "severity": cd["severity_opinion"]}
                        for cd in res.get("cands", []) if cd.get("severity_opinion")]
            if opinions:
                extra["severity_opinions"] = opinions
            outcomes.append(base | {
                "status": merged["status"],
                "class": cls,
                "gap_reason": gap_reason,
                "confidence": merged["confidence"],
                "interpretation": merged["interpretation"],
                "source": merged["source"],
                "evidence": merged["evidence"],
                "dissent": merged["dissent"],
                "notes": notes,
                "recommendation": merged["recommendation"] or (owner.recommendation if cls in ("finding", "gap") else None),
                "required_evidence": owner.evidence,
            } | extra)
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
        decision, reasons = _decision(outcomes, coverage, std)  # all outcomes: N/A gates must be visible
        if d_state == "unknown" and std.rule("undetected_is_unknown"):
            reasons.append("whether this discipline applies is unknown (" + "; ".join(d_reasons) + "). Its criteria "
                           "are gaps, not findings, until the fact is established; declare it with --context.")
        counts = {s: sum(o["class"] == "finding" and o["severity"] == s for o in outcomes) for s in std.severity_rank}
        report_disciplines.append({
            "id": d.id, "version": d.version, "sha256": d.sha256, "title": d.title, "question": d.question,
            "calibration": d.calibration,
            "evaluable": True, "decision": decision, "label": d.labels.get(decision, decision),
            "reasons": reasons, "coverage": coverage,
            "satisfaction": _ratio(sum(o["class"] == "pass" for o in evaluated), len(evaluated)),
            "dimensions": dims,
            "findings_by_severity": counts,
            "gaps_by_reason": {r: sum(o["gap_reason"] == r for o in outcomes) for r in std.gap_reasons
                               if any(o["gap_reason"] == r for o in outcomes)},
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
    calibration = library.calibration
    now = time.time()
    report = {
        "schema": REPORT_SCHEMA,
        "run_id": new_run_id(),
        "created_at": _iso(now),
        "as_of": _iso(inputs.as_of),
        "engine": {"name": "boundry-review", "version": __version__},
        "standard": {"id": std.id, "version": std.version, "sha256": std.sha256},
        "library": {"digest": library.digest, "calibration": calibration,
                    "calibration_note": std.calibration_note},
        "environment": environment(),
        "target": target.describe(),
        "options": {"allow_exec": inputs.allow_exec, "exclude": list(target.exclude)}
                   | ({"context": dict(inputs.context)} if inputs.context else {}),
        "providers": providers,
        "previous_run": None,
        "overall": {
            "decision": overall,
            "provisional": calibration != "calibrated",
            "evaluable_disciplines": len(evaluable),
            "not_evaluable_disciplines": [d["id"] for d in report_disciplines if not d["evaluable"]],
        },
        "disciplines": report_disciplines,
        "findings": [o["id"] for o in findings],
        "gaps": [o["id"] for o in all_outcomes if o["class"] == "gap"],
        "outcomes": all_outcomes,
        "not_applicable": not_applicable,
        "rejected_assessment_outcomes": rejected,
    } | _v2_sections(library, disciplines, all_outcomes, findings, resolver, inputs, challenges,
                     applicability_challenges)
    if std.rule("defect_identity"):
        # Distinct defects (library 2.2+): assessor declarations, verified; changes no status, class or decision.
        cands_by_owner: dict[str, list[dict]] = {}
        for (oid, _w, _u), res in owner_cache.items():
            cands_by_owner.setdefault(oid, res.get("cands", []))
        found = defects.evaluate(all_outcomes, cands_by_owner, [p["id"] for p in providers], std)
        for o in all_outcomes:
            if o["id"] in found["_roles"]:
                o["defect_roles"] = found["_roles"][o["id"]]
        del found["_roles"]
        report["defects"] = found
        report["overall"]["distinct_defects"] = found["count"]
    return report


def _v2_sections(library, disciplines, outcomes, findings, resolver, inputs, challenges,
                 applicability_challenges) -> dict:
    """Report sections that exist only when a library or an assessment uses them.

    Reports from 1.x libraries keep exactly their earlier shape."""
    out = {}
    if any(o.get("owner") for o in outcomes):
        groups: dict[str, dict] = {}
        rank = library.standard.severity_rank
        for o in findings:
            key = o.get("owner") or o["criterion"]
            g = groups.setdefault(key, {"owner": key, "title": o["title"], "severity": o["severity"],
                                        "gate": False, "outcomes": []})
            g["outcomes"].append(o["id"])
            g["gate"] = g["gate"] or o["gate"]
            if rank[o["severity"]] > rank[g["severity"]]:
                g["severity"] = o["severity"]
        out["distinct_findings"] = list(groups.values())
    if resolver is not None:
        out["applicability"] = resolver.facts
        out["context"] = dict(inputs.context)
    by_crit = {o["criterion"]: o for o in outcomes}
    inconsistencies = []
    for o in outcomes:
        if o.get("kind") != "outcome" or o["class"] != "pass":
            continue
        for cap in o.get("outcome_of", []):
            other = by_crit.get(cap)
            if other and other["status"] in ("missing", "designed", "contradicted"):
                inconsistencies.append({"outcome": o["id"], "capability": other["id"],
                                        "problem": f"outcome demonstrated while the capability it depends on is "
                                                   f"'{other['status']}'; one of the two is wrong"})
    if inconsistencies:
        out["inconsistencies"] = inconsistencies
    retired = [r | {"discipline": d.id} for d in disciplines for r in d.retired]
    if retired:
        out["retired_criteria"] = retired  # lets `compare` map old ids without the library at hand
    if challenges:
        out["challenges"] = challenges
    if applicability_challenges:
        out["applicability_challenges"] = applicability_challenges
    return out
