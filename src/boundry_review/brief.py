"""Assessor briefs: the model-agnostic hand-off for judgment criteria.

The engine runs its deterministic checks, then writes a brief listing every
criterion they did not settle, the standard's evidence rules, and the exact
response contract. Any assessor (Claude, another model, a coding agent, a
person) can answer it. The answer comes back through `run --assessment`, where
the engine verifies it. The brief is the only interface between the review
standard and whoever executes it.
"""

from __future__ import annotations

from .applicability import Resolver
from .assessment import SCHEMA_ID
from .engine import CHALLENGE_KINDS, _uses_applicability, classify, deterministic
from .checks import CheckContext


def build(library, disciplines, target, allow_exec: bool, context: dict | None = None) -> dict:
    std = library.standard
    ctx = CheckContext(allow_exec=allow_exec)
    target.path_kinds = std.path_kinds
    resolver = (Resolver(target, context, undetected_is_unknown=std.rule("undetected_is_unknown"))
                if _uses_applicability(library, disciplines) else None)
    items, skipped, seen = [], [], {}
    for d in disciplines:
        if target.kind not in d.targets:
            skipped.append(f"{d.id}: does not evaluate target kind '{target.kind}'")
            continue
        if d.applies_when and resolver is not None:
            state, why = resolver.evaluate(d.applies_when, ())
            if state == "not_applicable":
                skipped.append(f"{d.id}: not applicable ({'; '.join(why)})")
                continue
        for c in d.criteria:
            if target.kind not in c.targets:
                continue
            owner = library.owner(c)
            if owner.id in seen:  # one question per capability, however many disciplines look at it
                if c.ref:
                    seen[owner.id]["lenses"].append({"criterion": c.id, "discipline": d.id, "lens": c.lens})
                continue
            applicability = None
            if resolver is not None and (owner.applies_when or owner.applies_unless or d.applies_when):
                state, why = resolver.evaluate((*d.applies_when, *owner.applies_when), owner.applies_unless)
                if state == "not_applicable":
                    skipped.append(f"{owner.id}: not applicable ({'; '.join(why)})")
                    continue
                applicability = {"state": state, "reasons": why}
            det = deterministic(owner, target, ctx, std)
            scope = owner.scope_for(target.kind)
            cls, _ = classify(det["status"], owner.pass_at, std, scope=scope, evidence=det["evidence"])
            if cls == "pass" and det["confidence"] == "high":
                continue  # settled with high confidence; nothing for an assessor to add
            item = {
                "criterion": owner.id, "discipline": owner.discipline, "title": owner.title, "question": owner.question,
                "gate": owner.gate, "severity": owner.severity, "pass_at": owner.pass_at,
                "document_is_subject": owner.document_is_subject,
                "scope": scope, "kind": owner.kind,
                "required_evidence": owner.evidence, "procedure": owner.procedure,
                "deterministic": {"status": det["status"], "summary": det["summary"],
                                  "evidence": [e["locator"] for e in det["evidence"]]},
                "lenses": [{"criterion": c.id, "discipline": d.id, "lens": c.lens}] if c.ref else [],
                "applicability": applicability,
            }
            if owner.gate and owner.gate_status != "established":
                item["gate_status"] = owner.gate_status
            seen[owner.id] = item
            items.append(item)
    fp = target.fingerprint
    declare = std.rule("defect_identity")  # library 2.2+: outcomes may declare defects
    outcome_form = {"status": "unverified", "gap_reason": "not_examined", "confidence": "low", "scope": "partial",
                    "limitations": "", "summary": "", "evidence": [], "recommendation": "", "severity_opinion": None}
    if declare:
        outcome_form["defects"] = []
    brief = {
        "schema": "boundry-review/brief@1",
        "standard": {"id": std.id, "version": std.version},
        "target": target.describe(),
        "principles": [{"id": p["id"], "statement": p["statement"]} for p in std.principles],
        "statuses": {s["id"]: s.get("definition") or s["meaning"] for s in std.raw.get("statuses", [])},
        "status_rules": [r["text"] for r in std.raw.get("status_rules", [])],
        "evidence_kinds": [{"id": e["id"], "max_status": e["max_status"], "locator": e["locator"], "meaning": e["meaning"]}
                           for e in std.raw.get("evidence_kinds", [])],
        "gap_reasons": {g["id"]: g["meaning"] for g in std.raw.get("gap_reasons", [])},
        "applicability": resolver.facts if resolver else None,
        "calibration": library.calibration,
        "criteria": items,
        "skipped": skipped,
        "response_skeleton": {
            "schema": SCHEMA_ID,
            "assessor": {"id": "REPLACE: who/what produced this", "kind": "agent|human|tool", "model": None,
                         "version": None,
                         "family": "REPLACE: model family (e.g. anthropic, openai) or 'human'; assessors of one "
                                   "family are not independent of each other"},
            "produced_at": None,
            "standard_version": std.version,
            "target": {"ref": target.ref, "fingerprint": fp.get("commit") or fp.get("sha256")},
            "outcomes": [{"criterion": i["criterion"]} | outcome_form for i in items],
            "challenges": [],
        },
    }
    if declare:
        brief["defect_identity"] = True
    return brief


def to_markdown(b: dict) -> str:
    t = b["target"]
    L = [
        f"# Assessor brief — {t['ref']}",
        "",
        f"Standard {b['standard']['id']} v{b['standard']['version']}. Target {t['kind']}, fingerprint "
        f"`{t['fingerprint'].get('commit') or t['fingerprint'].get('sha256') or 'none'}`.",
        "",
        "You are assessing criteria that deterministic checks could not settle. Your output is verified by the "
        "engine, not trusted. Read the rules before you start.",
        "",
        "## Rules",
        "",
    ]
    L += [f"- **{p['id']}**: {p['statement']}" for p in b["principles"]]
    L += ["", "## Statuses", ""]
    L += [f"- `{k}` — {v}" for k, v in b["statuses"].items()]
    if b.get("status_rules"):
        L += ["", "How the engine applies them:", ""] + [f"- {r}" for r in b["status_rules"]]
    if b.get("applicability"):
        L += ["", "## Applicability (decided by the engine, not by you)", "",
              "These facts were settled deterministically or declared by the reviewer. Criteria they rule out are not "
              "in this brief. If you think one is wrong, say so in `challenges` (kind `applicability`); an outcome of "
              "`not_applicable` will not override it.", ""]
        L += [f"- `{k}` = {str(v['value']).lower() if v['value'] is not None else 'unknown'} — {v['basis']}"
              + (f" (conflict: {v['conflict']})" if v.get("conflict") else "") for k, v in b["applicability"].items()]
    L += ["", "## Evidence", "",
          "Every status except `unverified` needs at least one evidence item `{kind, locator, excerpt?, note?}`.", ""]
    for e in b["evidence_kinds"]:
        loc = "a path in the target, optionally `path:line` or `path:start-end`" if e["locator"] == "file" else "free text (command, URL, record id); include an excerpt or note"
        L.append(f"- `{e['id']}` (supports at most `{e['max_status']}`; locator: {loc}) — {e['meaning']}")
    L += ["",
          "The engine will: discard file evidence whose path is not in the target or whose excerpt does not appear in "
          "the file; reclassify file evidence by its path (a README is `document` whatever you call it); cap your "
          "status at what the surviving evidence supports; downgrade anything left without evidence to `unverified`. "
          "When you cannot find evidence, answer `unverified` — that is a correct answer, not a failure.",
          "", "## Scope and gaps", "",
          "For each outcome, say how much you examined: `scope` is `complete` or `partial`, and `limitations` says what you "
          "could not see. If you answer `unverified`, give a `gap_reason`:", ""]
    L += [f"- `{k}` — {v}" for k, v in b["gap_reasons"].items()]
    L += ["",
          "Your `summary` is your interpretation; `evidence` is what you observed. Keep them separate: do not put "
          "conclusions in evidence notes, and do not cite evidence you did not look at.",
          "", "## Criteria to assess", ""]
    for i in b["criteria"]:
        L += [f"### {i['criterion']} — {i['title']} ({i['discipline']})",
              "",
              f"- Question: {i['question']}",
              f"- Passes at: `{i['pass_at']}` · severity {i['severity']}"
              + ((" · GATE (provisional)" if i.get("gate_status") == "provisional" else " · GATE") if i["gate"] else "")
              + (" · the document itself is the subject" if i["document_is_subject"] else "")
              + (f" · from a {t['kind']} this is only partly establishable: a conclusion needs observation or external evidence"
                 if i["scope"] == "partial" else "")
              + (f" · may be provided outside the {t['kind']}: report what is present; absence here is not a "
                 "conclusion and is recorded as a gap" if i["scope"] == "external" else ""),
              f"- Required evidence: {i['required_evidence']}",
              f"- Procedure: {i['procedure']}",
              f"- Deterministic result: `{i['deterministic']['status']}` — {i['deterministic']['summary']}"]
        if i.get("kind") == "outcome":
            L.append("- This is an **outcome** criterion: it asks whether the capability achieves its effect. "
                     "That the capability exists does not establish it.")
        for ln in i.get("lenses") or []:
            L.append(f"- Also read by {ln['discipline']} ({ln['criterion']}): {ln['lens']}")
        if i.get("applicability") and i["applicability"]["state"] == "unknown":
            L.append("- Applicability unknown: " + "; ".join(i["applicability"]["reasons"]))
        L.append("")
    if b["skipped"]:
        L += ["## Not evaluable for this target", ""] + [f"- {s}" for s in b["skipped"]] + [""]
    L += ["## Response", "",
          "Return one JSON document in this shape (schema/assessment.schema.json). Fill `assessor`, and for each "
          "criterion set status, confidence, a one-sentence summary, evidence and a recommendation.", "",
          "Optionally give `severity_opinion` per outcome if you think the criterion's fixed severity is wrong for "
          "this target (recorded, never applied), and list `challenges` to the criteria themselves: "
          "`{criterion, kind, rationale}` with kind one of " + ", ".join(f"`{k}`" for k in CHALLENGE_KINDS)
          + ". A criterion you cannot answer as written is worth a challenge, not a guess.", ""]
    if b.get("defect_identity"):
        L += ["**Defects.** For each outcome that is a failure, list under `defects` the underlying defects it "
              "shows: `{id, role, statement | consequence, evidence}`. Exactly one outcome per defect has role "
              "`primary` and a one-sentence `statement`; every other outcome the same defect fails has role `related` "
              "and a `consequence` (what that criterion adds). `evidence` lists locators from that outcome's own "
              "evidence. List every defect a finding holds, and cite in each declaration all the evidence that shows "
              "it: evidence you attribute to no declaration is reported as unattributed, and the defect count is "
              "then marked as possibly low. Never group findings only because they cite the same file. "
              "Declarations change no status and no decision; the engine refuses any it cannot ground.", ""]
    L += [
          "Pass it back with: `boundry-review run <disciplines> <target> --assessment <file>`", ""]
    return "\n".join(L)
