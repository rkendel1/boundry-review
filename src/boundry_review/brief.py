"""Assessor briefs: the model-agnostic hand-off for judgment criteria.

The engine runs its deterministic checks, then writes a brief listing every
criterion they did not settle, the standard's evidence rules, and the exact
response contract. Any assessor (Claude, another model, a coding agent, a
person) can answer it. The answer comes back through `run --assessment`, where
the engine verifies it. The brief is the only interface between the review
standard and whoever executes it.
"""

from __future__ import annotations

from .assessment import SCHEMA_ID
from .engine import classify, deterministic
from .checks import CheckContext


def build(library, disciplines, target, allow_exec: bool) -> dict:
    std = library.standard
    ctx = CheckContext(allow_exec=allow_exec)
    items, skipped = [], []
    for d in disciplines:
        if target.kind not in d.targets:
            skipped.append(f"{d.id}: does not evaluate target kind '{target.kind}'")
            continue
        for c in d.criteria:
            if target.kind not in c.targets:
                continue
            det = deterministic(c, target, ctx, std)
            scope = c.scope_for(target.kind)
            cls, _ = classify(det["status"], c.pass_at, std, scope=scope, evidence=det["evidence"])
            if cls == "pass" and det["confidence"] == "high":
                continue  # settled with high confidence; nothing for an assessor to add
            items.append({
                "criterion": c.id, "discipline": d.id, "title": c.title, "question": c.question,
                "gate": c.gate, "severity": c.severity, "pass_at": c.pass_at,
                "document_is_subject": c.document_is_subject,
                "scope": scope,
                "required_evidence": c.evidence, "procedure": c.procedure,
                "deterministic": {"status": det["status"], "summary": det["summary"],
                                  "evidence": [e["locator"] for e in det["evidence"]]},
            })
    fp = target.fingerprint
    return {
        "schema": "boundry-review/brief@1",
        "standard": {"id": std.id, "version": std.version},
        "target": target.describe(),
        "principles": [{"id": p["id"], "statement": p["statement"]} for p in std.principles],
        "statuses": {s["id"]: s["meaning"] for s in std.raw.get("statuses", [])},
        "evidence_kinds": [{"id": e["id"], "max_status": e["max_status"], "locator": e["locator"], "meaning": e["meaning"]}
                           for e in std.raw.get("evidence_kinds", [])],
        "gap_reasons": {g["id"]: g["meaning"] for g in std.raw.get("gap_reasons", [])},
        "calibration": library.calibration,
        "criteria": items,
        "skipped": skipped,
        "response_skeleton": {
            "schema": SCHEMA_ID,
            "assessor": {"id": "REPLACE: who/what produced this", "kind": "agent|human|tool", "model": None,
                         "version": None},
            "produced_at": None,
            "standard_version": std.version,
            "target": {"ref": target.ref, "fingerprint": fp.get("commit") or fp.get("sha256")},
            "outcomes": [{"criterion": i["criterion"], "status": "unverified", "gap_reason": "not_examined",
                          "confidence": "low", "scope": "partial", "limitations": "",
                          "summary": "", "evidence": [], "recommendation": ""} for i in items],
        },
    }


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
              f"- Passes at: `{i['pass_at']}` · severity {i['severity']}{' · GATE' if i['gate'] else ''}"
              + (" · the document itself is the subject" if i["document_is_subject"] else "")
              + (f" · from a {t['kind']} this is only partly establishable: a conclusion needs observation or external evidence"
                 if i["scope"] == "partial" else ""),
              f"- Required evidence: {i['required_evidence']}",
              f"- Procedure: {i['procedure']}",
              f"- Deterministic result: `{i['deterministic']['status']}` — {i['deterministic']['summary']}",
              ""]
    if b["skipped"]:
        L += ["## Not evaluable for this target", ""] + [f"- {s}" for s in b["skipped"]] + [""]
    L += ["## Response", "",
          "Return one JSON document in this shape (schema/assessment.schema.json). Fill `assessor`, and for each "
          "criterion set status, confidence, a one-sentence summary, evidence and a recommendation.", "",
          "Pass it back with: `boundry-review run <disciplines> <target> --assessment <file>`", ""]
    return "\n".join(L)
