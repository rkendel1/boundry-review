"""Human-readable renderings. The JSON documents are authoritative; these are views."""

from __future__ import annotations

DECISION_MARK = {"ready": "READY", "conditional": "CONDITIONAL", "blocked": "BLOCKED", "undetermined": "UNDETERMINED"}
GAP_TITLES = {
    "inaccessible": "Could not access the evidence",
    "outside_target_scope": "Cannot be established from this kind of target",
    "verification_required": "Exists, but not demonstrated",
    "insufficient_evidence": "Examined, evidence insufficient",
    "not_examined": "Not examined",
    "unrecorded": "Reason not recorded (legacy run)",
}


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
    s = f"`{e['locator']}` ({e['kind']}, {e.get('provenance', '?')}"
    if e.get("sha256"):
        s += f", sha256 {e['sha256'][:10]}"
    s += ")"
    if e.get("note"):
        s += f" — {e['note']}"
    if e.get("excerpt"):
        ex = e["excerpt"].strip().replace("\n", " ⏎ ")
        s += f" — “{ex[:160]}{'…' if len(ex) > 160 else ''}”"
    return s


def report_md(r: dict) -> str:
    t = r["target"]
    lib = r.get("library") or {}
    L = [f"# Review: {t['ref']}", ""]
    mark = DECISION_MARK[r["overall"]["decision"]]
    if r["overall"].get("provisional"):
        L += [f"**Overall decision: {mark} (provisional)**", "",
              f"> Criteria calibration: **{lib.get('calibration', 'unrecorded')}**. "
              f"{lib.get('calibration_note') or ''} Decisions are provisional until the standard is calibrated.", ""]
    else:
        L += [f"**Overall decision: {mark}**", ""]
    if r.get("legacy"):
        L += [f"> Legacy run ({r['legacy']['schema']}): {r['legacy']['note']}.", ""]
    snap = t.get("snapshot") or {}
    L += [
        f"- Target: {t['kind']} · {_fp(t['fingerprint'])} · content digest `{(t['fingerprint'].get('content_digest') or 'n/a')[:16]}`",
        f"- Reproducible: {'yes' if snap.get('recoverable') else 'no'} — {snap.get('how', 'not recorded')}",
        f"- Run: `{r['run_id']}` · {r['created_at']}",
        f"- Standard: {r['standard']['id']} v{r['standard']['version']} · library `{(lib.get('digest') or 'n/a')[:16]}` · engine {r['engine']['version']}",
        f"- Test execution: {'permitted' if r['options']['allow_exec'] else 'not permitted'}",
        f"- Assessors: {', '.join(p['id'] + (' v' + p['version'] if p.get('version') else '') + (' (stale)' if p['stale'] else '') for p in r['providers']) or 'none (deterministic checks only)'}",
    ]
    if r.get("environment"):
        e = r["environment"]
        L.append(f"- Environment: Python {e.get('python')} · {e.get('platform')} · {e.get('git')}")
    if r.get("previous_run"):
        L.append(f"- Previous run: `{r['previous_run']}`")
    sc = t.get("scope")
    if sc:
        L += ["", "## Scope examined", "",
              f"- {sc['files_visible']} files visible ({sc['file_listing']}); {sc['files_unreadable']} could not be read as text "
              f"(binary or over {sc['read_limit_bytes']:,} bytes)" + (f", e.g. {', '.join(sc['unreadable_examples'][:5])}" if sc['unreadable_examples'] else ""),
              f"- Git history: {sc['history'] or 'not a git repository'}"]
        ex = sc.get("excluded_by_reviewer") or {}
        if ex.get("patterns"):
            L.append(f"- Excluded by the reviewer: {ex['files']} file(s) matching {', '.join(ex['patterns'])}")
        if sc["uninitialised_submodules"]:
            L.append(f"- Not examined: uninitialised submodules {', '.join(sc['uninitialised_submodules'])}")
        if sc["links_leaving_target"]:
            L.append(f"- Not followed: links leaving the target {', '.join(sc['links_leaving_target'])}")
        L.append(f"- Only the {t['kind']} was examined. Anything that lives outside it (deployed systems, accounts, "
                 "customers, operations) is not covered unless an assessor supplied outside evidence.")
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
        if d.get("gaps_by_reason"):
            L += ["Gaps by reason: " + ", ".join(f"{k} {v}" for k, v in d["gaps_by_reason"].items()), ""]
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
        interp = o.get("interpretation") or {"by": o.get("source"), "text": o.get("summary", "")}
        L += [f"### [{o['severity'].upper()}{' · GATE' if o['gate'] else ''}] {fid} — {o['title']}",
              "",
              f"- Status: **{o['status']}** (needs {o['pass_at']}) · confidence {o['confidence']}",
              f"- Interpretation ({interp['by']}): {interp['text'] or '(none given)'}"]
        for e in o["evidence"]:
            L.append(f"- Observed: {_ev(e)}")
        for x in o.get("dissent") or []:
            L.append(f"- Dissent: {x['by']} concluded '{x['status']}'")
        for n in o["notes"]:
            L.append(f"- Note: {n}")
        if o.get("recommendation"):
            L.append(f"- Remediation: {o['recommendation']}")
        L.append("")

    L += ["## Gaps — not evaluated or not demonstrated", "",
          "These are neither passes nor failures. Each needs the evidence listed to be settled.", ""]
    if not r["gaps"]:
        L += ["None.", ""]
    groups: dict[str, list] = {}
    for gid in r["gaps"]:
        groups.setdefault(by_id[gid].get("gap_reason") or "unrecorded", []).append(by_id[gid])
    for reason in ("inaccessible", "outside_target_scope", "verification_required", "insufficient_evidence", "not_examined", "unrecorded"):
        if reason not in groups:
            continue
        L += [f"### {GAP_TITLES[reason]} ({len(groups[reason])})", ""]
        for o in groups[reason]:
            interp = (o.get("interpretation") or {}).get("text") or o.get("summary") or ""
            L.append(f"- **{o['id']}** {o['title']}{' (GATE)' if o['gate'] else ''} — status {o['status']}, needs {o['pass_at']}. "
                     f"{interp + '. ' if interp else ''}Needs: {o['required_evidence']}")
        L.append("")

    passes = [o for o in r["outcomes"] if o["class"] == "pass"]
    L += ["## Passing criteria", ""]
    L += [f"- {o['id']} {o['title']} — {o['status']} ({o['source']}; {(o.get('interpretation') or {}).get('text') or o.get('summary', '')})"
          for o in passes] or ["None."]
    L.append("")

    if r["not_applicable"] or any(o["class"] == "not_applicable" for o in r["outcomes"]):
        L += ["## Not applicable", ""]
        for na in r["not_applicable"]:
            L.append(f"- {na['discipline']}{'/' + na['criterion'] if na['criterion'] else ''}: {na['reason']}")
        for o in r["outcomes"]:
            if o["class"] == "not_applicable":
                L.append(f"- {o['id']}: {(o.get('interpretation') or {}).get('text', '')} ({o['source']})")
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
                ("lost_evidence", "Lost evidence (now a gap)"), ("status_changed", "Status or class changed")]
    for key, title in sections:
        rows = c[key]
        L.append(f"## {title} ({len(rows)})")
        L += [f"- {x['id']} {x['title']} [{x['severity']}{', gate' if x['gate'] else ''}]: {x['old']} → {x['new']}"
              + (f" (gap: {x['new_gap_reason']})" if x.get("new_gap_reason") else "") for x in rows]
        L.append("")
    if c["only_in_old"] or c["only_in_new"]:
        L += ["## Criteria present in only one run", "",
              f"- Only in old: {', '.join(c['only_in_old']) or 'none'}",
              f"- Only in new: {', '.join(c['only_in_new']) or 'none'}", ""]
    return "\n".join(L)


def replay_md(r: dict) -> str:
    L = [f"# Replay of `{r['run_id']}`", "",
         f"**{'REPRODUCED' if r['reproduced'] else 'NOT REPRODUCED'}**", "",
         f"- Target recovered from: {r['target_recovered_from']}",
         f"- Target state: {r['target_state']} (recorded `{(r['recorded_content_digest'] or 'n/a')[:16]}`, "
         f"replayed `{r['replayed_content_digest'][:16]}`)",
         f"- Library: `{r['library_digest'][:16]}` (stored copy)",
         f"- Decision: {r['decision']['recorded']} → {r['decision']['replayed']}", ""]
    L.append(f"## Unexpected differences ({len(r['unexpected_differences'])})")
    L += [f"- {x['id']}: {x['difference']}" for x in r["unexpected_differences"]]
    L += ["", f"## Expected differences ({len(r['expected_differences'])})"]
    L += [f"- {x['id']}: {x['difference']} — {x['reason']}" for x in r["expected_differences"]]
    L.append("")
    return "\n".join(L)


def agreement_md(a: dict) -> str:
    names = list(a["assessors"])
    L = [f"# Assessor agreement — {a['target']['ref']}", "",
         f"{len(names)} assessors · {a['criteria']} criteria · standard v{a['standard']['version']} "
         f"(calibration: {a['library']['calibration']})", "",
         f"- Same class (pass/finding/gap/n.a.) from all assessors: {_pct(a['overall']['class_agreement_all'])}",
         f"- Same status from all assessors: {_pct(a['overall']['status_agreement_all'])}",
         f"- Material findings found by all, of those found by any: {_pct(a['overall']['material_finding_agreement'])}", ""]
    if a.get("expectations"):
        L += [f"Expectations labelled by: {a['expectations'].get('labelled_by', 'unstated')}", ""]
    L += ["## Assessors", "",
          "| Assessor | Addressed | Evidence kept | Over-claims capped | Pass | Finding | Gap | N/A | Decision |"
          + (" Class acc. | Missed material | False findings | False passes |" if a.get("expectations") else ""),
          "|---|---|---|---|---|---|---|---|---|" + ("---|---|---|---|" if a.get("expectations") else "")]
    b = a.get("baseline")
    if b and b.get("accuracy"):
        acc, c = b["accuracy"], b["classes"]
        L.append(f"| *checks only (baseline)* | — | — | — | {c['pass']} | {c['finding']} | {c['gap']} | {c['not_applicable']} | — "
                 f"| {_pct(acc['class_accuracy'])} | {', '.join(acc['missed_material_findings']) or '—'} "
                 f"| {', '.join(acc['false_findings']) or '—'} | {', '.join(acc['false_passes']) or '—'} |")
    for n, s in a["assessors"].items():
        c = s["classes"]
        row = (f"| {n} | {s['addressed']} | {_pct(s['evidence_survival'])} of {s['evidence_submitted']} | {s['over_claims_capped']} "
               f"| {c['pass']} | {c['finding']} | {c['gap']} | {c['not_applicable']} | {s['decision']} |")
        if "accuracy" in s:
            acc = s["accuracy"]
            row += (f" {_pct(acc['class_accuracy'])} | {', '.join(acc['missed_material_findings']) or '—'} "
                    f"| {', '.join(acc['false_findings']) or '—'} | {', '.join(acc['false_passes']) or '—'} |")
        L.append(row)
    L += ["", "## Pairwise", "", "| A | B | Class agreement | Cohen's κ | Finding overlap (Jaccard) |", "|---|---|---|---|---|"]
    for p in a["pairwise"]:
        L.append(f"| {p['a']} | {p['b']} | {_pct(p['class_agreement'])} | {p['cohens_kappa_class']} | {p['finding_jaccard']} |")
    L += ["", f"## Disagreements ({len(a['disagreements'])})", "", "Preserved as found; not resolved.", ""]
    for d in a["disagreements"]:
        L.append(f"### {d['id']}")
        for n, c in d["assessors"].items():
            claim = f" (claimed {c['claimed']})" if c["claimed"] and c["claimed"] != c["status"] else ""
            gap = f" [{c['gap_reason']}]" if c["gap_reason"] else ""
            L.append(f"- {n}: **{c['class']}** / {c['status']}{claim}{gap} — {c['interpretation'] or ('not addressed' if not c['addressed'] else '')}")
        L.append("")
    uniq = {n: s["unique_findings"] for n, s in a["assessors"].items() if s["unique_findings"]}
    if uniq:
        L += ["## Findings only one assessor reached", ""]
        L += [f"- {n}: {', '.join(v)}" for n, v in uniq.items()]
        L.append("")
    return "\n".join(L)
