"""Human-readable renderings. The JSON report is authoritative; these are views."""

from __future__ import annotations

DECISION_MARK = {"ready": "READY", "conditional": "CONDITIONAL", "blocked": "BLOCKED", "undetermined": "UNDETERMINED"}


def _pct(x) -> str:
    return "n/a" if x is None else f"{round(x * 100)}%"


def _fp(fp: dict) -> str:
    if fp.get("type") == "git":
        c = (fp.get("commit") or "?")[:12]
        return f"git {c}{' (uncommitted changes)' if fp.get('dirty') else ''}"
    if fp.get("type") == "sha256":
        return f"sha256 {fp['sha256'][:12]}"
    return fp.get("type", "?")


def _ev(e: dict) -> str:
    s = f"`{e['locator']}` ({e['kind']}, {e.get('provenance', '?')})"
    if e.get("note"):
        s += f" — {e['note']}"
    if e.get("excerpt"):
        ex = e["excerpt"].strip().replace("\n", " ⏎ ")
        s += f" — “{ex[:160]}{'…' if len(ex) > 160 else ''}”"
    return s


def report_md(r: dict) -> str:
    t = r["target"]
    L = [
        f"# Review: {t['ref']}",
        "",
        f"**Overall decision: {DECISION_MARK[r['overall']['decision']]}**",
        "",
        f"- Target: {t['kind']} · {_fp(t['fingerprint'])}",
        f"- Run: `{r['run_id']}` · {r['created_at']}",
        f"- Standard: {r['standard']['id']} v{r['standard']['version']} · engine {r['engine']['version']}",
        f"- Test execution: {'permitted' if r['options']['allow_exec'] else 'not permitted'}",
        f"- Assessors: {', '.join(p['id'] + (' (stale)' if p['stale'] else '') for p in r['providers']) or 'none (deterministic checks only)'}",
    ]
    if r.get("previous_run"):
        L.append(f"- Previous run: `{r['previous_run']}`")
    L += ["", "## Disciplines", "",
          "| Discipline | Decision | Coverage | Satisfaction | Crit | High | Med | Low | Gaps |",
          "|---|---|---|---|---|---|---|---|---|"]
    for d in r["disciplines"]:
        if not d["evaluable"]:
            L.append(f"| {d['title']} v{d['version']} | not evaluable | — | — | — | — | — | — | — |")
            continue
        c = d["findings_by_severity"]
        L.append(f"| {d['title']} v{d['version']} | **{DECISION_MARK[d['decision']]}** — {d['label']} | {_pct(d['coverage'])} "
                 f"| {_pct(d['satisfaction'])} | {c.get('critical', 0)} | {c.get('high', 0)} | {c.get('medium', 0)} "
                 f"| {c.get('low', 0)} | {d['totals']['gap']} |")
    L += ["", "Coverage = share of criteria with evidence-backed outcomes. Satisfaction = share of evaluated criteria that pass. "
          "Neither is a readiness score; the decision comes from gates and severities.", ""]
    for d in r["disciplines"]:
        L.append(f"### {d['title']} — {d['question']}")
        if not d["evaluable"]:
            L += ["", f"Not evaluated: {'; '.join(d['reasons'])}.", ""]
            continue
        L += ["", f"Decision: **{DECISION_MARK[d['decision']]}** ({d['label']}). " + " ".join(f"{x}." for x in d["reasons"]), ""]
        L.append("| Dimension | Evaluated | Coverage | Satisfaction |")
        L.append("|---|---|---|---|")
        for dim in d["dimensions"]:
            L.append(f"| {dim['id']} | {dim['evaluated']}/{dim['criteria']} | {_pct(dim['coverage'])} | {_pct(dim['satisfaction'])} |")
        L.append("")

    by_id = {o["id"]: o for o in r["outcomes"]}
    L += ["## Material findings", ""]
    if not r["findings"]:
        L += ["None with evidence. (Gaps below are not passes.)", ""]
    for fid in r["findings"]:
        o = by_id[fid]
        L += [f"### [{o['severity'].upper()}{' · GATE' if o['gate'] else ''}] {fid} — {o['title']}",
              "",
              f"- Status: **{o['status']}** (needs {o['pass_at']}) · confidence {o['confidence']} · source {o['source']}",
              f"- {o['summary']}" if o["summary"] else "- (no summary)"]
        for e in o["evidence"]:
            L.append(f"- Evidence: {_ev(e)}")
        for n in o["notes"]:
            L.append(f"- Note: {n}")
        if o.get("recommendation"):
            L.append(f"- Remediation: {o['recommendation']}")
        L.append("")

    L += ["## Gaps — not evaluated or not demonstrated", "",
          "These are neither passes nor failures. Each needs the evidence listed to be settled.", ""]
    if not r["gaps"]:
        L += ["None.", ""]
    for gid in r["gaps"]:
        o = by_id[gid]
        why = o["summary"] or "no evidence"
        L.append(f"- **{gid}** {o['title']}{' (GATE)' if o['gate'] else ''} — status {o['status']}, needs {o['pass_at']}. "
                 f"{why}. Needs: {o['required_evidence']}")
    L.append("")

    passes = [o for o in r["outcomes"] if o["class"] == "pass"]
    L += ["## Passing criteria", ""]
    L += [f"- {o['id']} {o['title']} — {o['status']} ({o['source']}; {o['summary']})" for o in passes] or ["None."]
    L.append("")

    if r["not_applicable"] or any(o["class"] == "not_applicable" for o in r["outcomes"]):
        L += ["## Not applicable", ""]
        for na in r["not_applicable"]:
            L.append(f"- {na['discipline']}{'/' + na['criterion'] if na['criterion'] else ''}: {na['reason']}")
        for o in r["outcomes"]:
            if o["class"] == "not_applicable":
                L.append(f"- {o['id']}: {o['summary']} ({o['source']})")
        L.append("")
    if r["rejected_assessment_outcomes"]:
        L += ["## Rejected assessment outcomes", ""]
        L += [f"- {x['assessor']}: {x['criterion']} — {x['reason']}" for x in r["rejected_assessment_outcomes"]]
        L.append("")
    return "\n".join(L)


def compare_md(c: dict) -> str:
    L = [f"# Comparison: `{c['old']['run_id']}` → `{c['new']['run_id']}`", "",
         f"Overall: {DECISION_MARK.get(c['overall']['old'], c['overall']['old'])} → "
         f"{DECISION_MARK.get(c['overall']['new'], c['overall']['new'])}", ""]
    for w in c["warnings"]:
        L.append(f"> Warning: {w}")
    if c["warnings"]:
        L.append("")
    L += ["| Discipline | Decision | Coverage |", "|---|---|---|"]
    for d in c["decisions"]:
        L.append(f"| {d['discipline']} | {d['old']} → {d['new']} | {_pct(d['old_coverage'])} → {_pct(d['new_coverage'])} |")
    L.append("")
    sections = [("resolved", "Resolved"), ("regressed", "Regressed (was passing)"), ("new_findings", "New findings"),
                ("persisting", "Still open"), ("newly_evaluated", "Newly evaluated (was a gap)"),
                ("lost_evidence", "Lost evidence (now a gap)"), ("status_changed", "Status changed")]
    for key, title in sections:
        rows = c[key]
        L.append(f"## {title} ({len(rows)})")
        L += [f"- {x['id']} {x['title']} [{x['severity']}{', gate' if x['gate'] else ''}]: {x['old']} → {x['new']}" for x in rows]
        L.append("")
    if c["only_in_old"] or c["only_in_new"]:
        L += ["## Criteria present in only one run", "",
              f"- Only in old: {', '.join(c['only_in_old']) or 'none'}",
              f"- Only in new: {', '.join(c['only_in_new']) or 'none'}", ""]
    return "\n".join(L)
