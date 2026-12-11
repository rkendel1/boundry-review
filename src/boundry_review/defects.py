"""Defect identity: one underlying defect, one count (library 2.2+, semantics `defect_identity`).

A *finding* is one criterion's view of the target. A *defect* is the underlying
fact. One defect can fail several criteria (an absent backup and a README that
claims it exists), and one criterion's finding can hold several independent
defects (PR-11 with three refuted claims). Counting findings counts views, not
problems.

Which findings share a defect is a judgment, so assessors declare it, per outcome:

    "defects": [{"id": "D1", "role": "primary", "statement": "...", "evidence": ["README.md:12"]}]
    "defects": [{"id": "D1", "role": "related", "consequence": "...", "evidence": ["README.md:12"]}]

The engine does not trust the declaration. It accepts a defect only when:

  * exactly one outcome declares it as primary, with a statement;
  * every outcome that declares it is a finding in this run;
  * every locator a membership cites is among the evidence that outcome kept
    after verification (same path; overlapping lines where both give lines);
  * every related membership cites at least one locator that the primary
    outcome also kept (a related impact rests on the same fact), and says
    what it adds (`consequence`).

A membership that fails is refused with its reason; a defect whose primary
fails is refused whole. Counting:

  * a finding in no accepted defect is a defect of its own;
  * a finding in at least one accepted defect is not counted again. If a
    declaration on it was refused, or some of its evidence is attributed to no
    accepted defect, it is listed as *partly attributed*: it may hold a defect
    nobody declared, so the count may be low by up to that many. Counting it
    again would count its declared defect twice (v0.5 exploratory run).

Lens criteria (`ref`) join their owner's defects. An assessor answers the
owner; where only the lens is in the run, the owner's declarations apply to the
lens outcome.

Nothing here changes a status, a class, a gate or a decision. Findings are
never merged because they share evidence; evidence shared across separate
defects is listed for review instead.
"""

from __future__ import annotations

from .assessment import _LOC
from .targets import normalize_path


def _loc(s: str) -> tuple[str, int | None, int | None]:
    s = s.strip()
    m = _LOC.match(s)
    if not m:
        return s, None, None
    path = normalize_path(m.group("path")) or m.group("path")
    a = int(m.group("a")) if m.group("a") else None
    b = int(m.group("b") or m.group("a")) if m.group("a") else None
    return path, a, b


def _overlap(x: tuple, y: tuple) -> bool:
    if x[0] != y[0]:
        return False
    if x[1] is None or y[1] is None:
        return True
    return x[1] <= y[2] and y[1] <= x[2]


def _memberships(assessor: str, cid: str, raw) -> tuple[list[dict], list[dict]]:
    """Shape-check one outcome's declarations. Returns (memberships, refusals)."""
    out, refused = [], []
    for i, d in enumerate(raw or []):
        def refuse(why):
            refused.append({"assessor": assessor, "criterion": cid, "defect": d.get("id") if isinstance(d, dict) else None,
                            "reason": why})
        if not isinstance(d, dict) or not isinstance(d.get("id"), str) or not d["id"].strip():
            refuse(f"declaration {i + 1} has no id")
            continue
        if d.get("role") not in ("primary", "related"):
            refuse("role must be 'primary' or 'related'")
            continue
        ev = d.get("evidence")
        if not isinstance(ev, list) or not ev or not all(isinstance(x, str) and x.strip() for x in ev):
            refuse("a declaration must cite at least one evidence locator")
            continue
        text_key = "statement" if d["role"] == "primary" else "consequence"
        if not isinstance(d.get(text_key), str) or not d[text_key].strip():
            refuse(f"a {d['role']} declaration needs a {text_key}"
                   + ("" if d["role"] == "primary" else ": say what this criterion adds"))
            continue
        out.append({"id": d["id"].strip(), "role": d["role"], "text": d[text_key].strip(), "criterion": cid,
                    "locators": [_loc(x) for x in ev], "cited": [x.strip() for x in ev]})
    return out, refused


def _per_assessor(assessor: str, cands: dict[str, list[dict]], outcome_of: dict[str, dict]):
    """Accepted defects, refusals, and the evidence each outcome kept, for one assessor."""
    members, refused, kept_by = [], [], {}
    for cid, cs in cands.items():
        for cd in cs:
            if cd["source"] != f"assessment:{assessor}":
                continue
            kept = [_loc(e["locator"]) for e in cd["evidence"]]
            kept_by[cid] = [(e["locator"], k) for e, k in zip(cd["evidence"], kept)]
            if not cd.get("defects"):
                continue
            ms, rf = _memberships(assessor, cid, cd["defects"])
            refused += rf
            o = outcome_of.get(cid)
            for m in ms:
                if o is None or o["class"] != "finding":
                    refused.append({"assessor": assessor, "criterion": cid, "defect": m["id"],
                                    "reason": f"{cid} is not a finding in this run "
                                              f"({'not reported' if o is None else o['class']}); only findings can "
                                              "be part of a defect"})
                    continue
                loose = [c for c, l in zip(m["cited"], m["locators"]) if not any(_overlap(l, k) for k in kept)]
                if loose:
                    refused.append({"assessor": assessor, "criterion": cid, "defect": m["id"],
                                    "reason": f"cites {', '.join(loose)}, which is not among the evidence this "
                                              "outcome kept after verification"})
                    continue
                members.append(m)
    defects, by_id = [], {}
    for m in members:
        by_id.setdefault(m["id"], []).append(m)
    for did, ms in by_id.items():
        primaries = [m for m in ms if m["role"] == "primary"]
        if len(primaries) != 1:
            for m in ms:
                refused.append({"assessor": assessor, "criterion": m["criterion"], "defect": did,
                                "reason": f"defect {did} has {len(primaries)} accepted primary declarations; it needs "
                                          "exactly one"})
            continue
        p = primaries[0]
        p_kept = [k for _, k in kept_by.get(p["criterion"], [])]
        related = []
        for m in ms:
            if m is p:
                continue
            if m["criterion"] == p["criterion"]:
                refused.append({"assessor": assessor, "criterion": m["criterion"], "defect": did,
                                "reason": "a criterion cannot be a related impact of itself"})
                continue
            if not any(_overlap(x, y) for x in m["locators"] for y in p_kept):
                refused.append({"assessor": assessor, "criterion": m["criterion"], "defect": did,
                                "reason": f"cites no evidence that the primary ({p['criterion']}) also rests on; a "
                                          "related impact must rest on the same fact"})
                continue
            related.append(m)
        defects.append({"id": did, "primary": p, "related": related})
    return defects, refused, kept_by


def _shape(defects: list[dict]) -> set:
    return {(d["primary"]["criterion"], frozenset(m["criterion"] for m in d["related"])) for d in defects}


def evaluate(outcomes: list[dict], cands: dict[str, list[dict]], assessors: list[str], std) -> dict:
    """Distinct defects for a report. `cands`: owner criterion id -> checked assessor candidates."""
    rank = std.severity_rank
    findings = [o for o in outcomes if o["class"] == "finding"]
    # Owner id -> the outcome that reports it: the owner's own outcome, or, when the owner's
    # discipline is not in the run, its first lens outcome.
    owner_out = {o["criterion"]: o for o in outcomes if not o.get("owner")}
    for o in outcomes:
        if o.get("owner") and o["owner"] not in owner_out:
            owner_out[o["owner"]] = o
    lenses: dict[str, list[dict]] = {}
    for o in findings:
        if o.get("owner") and owner_out.get(o["owner"]) is not o:
            lenses.setdefault(o["owner"], []).append(o)

    declaring = [a for a in assessors if any(cd["source"] == f"assessment:{a}" and cd.get("defects")
                                             for cs in cands.values() for cd in cs)]
    results = {a: _per_assessor(a, cands, owner_out) for a in declaring}
    grouping, used, refused, per_assessor = "undeclared", None, [], None
    if len(declaring) == 1 and len(assessors) == 1:
        used = declaring[0]
        grouping = f"declared by {used}"
    elif declaring:
        shapes = {a: _shape(results[a][0]) for a in assessors if a in results}
        if len(assessors) == len(declaring) and len({frozenset(s) for s in shapes.values()}) == 1:
            used = declaring[0]
            grouping = f"declared identically by {', '.join(declaring)}"
        else:
            grouping = ("disputed: assessors group findings into defects differently (or only some declare a "
                        "grouping); each finding is counted as its own defect until the grouping is adjudicated")
            per_assessor = {a: [{"id": d["id"], "primary": d["primary"]["criterion"],
                                 "related": [m["criterion"] for m in d["related"]]} for d in results[a][0]]
                            for a in declaring}
    for a in declaring:
        refused += results[a][1]

    accepted = results[used][0] if used else []
    kept_by = results[used][2] if used else {}
    attributed: dict[str, list] = {}
    for d in accepted:
        for m in [d["primary"], *d["related"]]:
            attributed.setdefault(m["criterion"], []).extend(m["locators"])
    refused_on = {r["criterion"] for r in refused if used and r["assessor"] == used}

    items = []

    def member(o, extra=None):
        return {"outcome": o["id"], "criterion": o["criterion"], "severity": o["severity"], "gate": o["gate"]} | (extra or {})

    def finish(item, outs):
        item["severity"] = max((o["severity"] for o in outs), key=lambda s: rank[s])
        item["gate"] = any(o["gate"] for o in outs)
        items.append(item)

    for d in accepted:
        p = owner_out[d["primary"]["criterion"]]
        rel = [(owner_out[m["criterion"]], m) for m in d["related"]]
        lens_outs = [x for c in [d["primary"]["criterion"], *(m["criterion"] for m in d["related"])]
                     for x in lenses.get(c, [])]
        item = {"id": d["id"], "origin": "declared", "declared_by": used, "statement": d["primary"]["text"],
                "primary": member(p, {"evidence": d["primary"]["cited"]}),
                "related": [member(o, {"consequence": m["text"], "evidence": m["cited"]}) for o, m in rel],
                "lenses": [x["id"] for x in lens_outs],
                "recommendation": p.get("recommendation")}
        finish(item, [p, *(o for o, _ in rel), *lens_outs])
        if rank[item["severity"]] > rank[p["severity"]]:
            item["note"] = (f"its highest severity ({item['severity']}) comes from a related criterion, not from the "
                            f"primary ({p['severity']}); check that the primary is the right owner")

    # Findings in no accepted defect are defects of their own, with their lenses.
    partly = []
    seen = set()
    for o in findings:
        key = o.get("owner") or o["criterion"]
        if key in seen:
            continue
        seen.add(key)
        head = owner_out.get(key)
        group = ([head] if head is not None and head["class"] == "finding" else []) + lenses.get(key, [])
        if not group:
            continue
        if key in attributed:
            loose = [loc for loc, k in kept_by.get(key, []) if not any(_overlap(k, a) for a in attributed[key])]
            if loose or key in refused_on:
                partly.append({"outcome": group[0]["id"], "criterion": key, "unattributed_evidence": loose,
                               "refused_declaration": key in refused_on})
            continue
        why = ("its defect declarations were refused" if key in refused_on else "no defect declared for this finding")
        item = {"id": f"U-{key}", "origin": "undeclared", "declared_by": None,
                "statement": (group[0].get("interpretation") or {}).get("text") or group[0]["title"],
                "primary": member(group[0]), "related": [], "lenses": [x["id"] for x in group[1:]],
                "recommendation": group[0].get("recommendation"), "note": why}
        finish(item, group)

    items.sort(key=lambda i: (-rank[i["severity"]], not i["gate"], i["origin"] != "declared", i["id"]))
    roles: dict[str, list[dict]] = {}
    cites: dict[tuple, list] = {}   # (outcome id, defect id) -> locators that membership cites
    for it in items:
        roles.setdefault(it["primary"]["outcome"], []).append({"defect": it["id"], "role": "primary"})
        cites[(it["primary"]["outcome"], it["id"])] = [_loc(x) for x in it["primary"].get("evidence", [])]
        for m in it["related"]:
            roles.setdefault(m["outcome"], []).append({"defect": it["id"], "role": "related",
                                                       "counted_under": it["primary"]["criterion"]})
            cites[(m["outcome"], it["id"])] = [_loc(x) for x in m["evidence"]]
        for lo in it["lenses"]:
            roles.setdefault(lo, []).append({"defect": it["id"], "role": "lens"})
    out = {"count": len(items), "declared": sum(i["origin"] == "declared" for i in items),
           "undeclared": sum(i["origin"] == "undeclared" for i in items),
           "criteria_with_findings": len(findings),
           "partly_attributed": partly,
           "by_severity": {s: sum(i["severity"] == s for i in items) for s in std.severity_rank},
           "grouping": grouping, "items": items, "refused": refused,
           "shared_evidence": _shared_evidence(findings, roles, cites)}
    if per_assessor is not None:
        out["per_assessor"] = per_assessor
    return out | {"_roles": roles}


def _shared_evidence(findings: list[dict], roles: dict[str, list[dict]], cites: dict[tuple, list]) -> list[dict]:
    """File evidence cited by findings that do not attribute it to one common defect: listed, never merged.

    For each finding citing the item, the defects it is attributed to are those whose membership
    cites that locator; an undeclared finding's own defect always counts."""
    cited: dict[str, set] = {}
    for o in findings:
        if o.get("owner"):
            continue  # a lens shows its owner's evidence; that is not reuse
        for e in o["evidence"]:
            if e.get("locator") and e["locator"] != "." and e.get("sha256"):
                cited.setdefault(e["locator"], set()).add(o["id"])
    out = []
    for loc, ids in sorted(cited.items()):
        if len(ids) < 2:
            continue
        here = _loc(loc)
        per = {}
        for i in sorted(ids):
            per[i] = sorted(r["defect"] for r in roles.get(i, [])
                            if r["defect"].startswith("U-") or any(_overlap(here, c) for c in cites.get((i, r["defect"]), [])))
        sets = [set(v) for v in per.values()]
        if all(sets) and set.intersection(*sets):
            continue  # every citing finding attributes it to one common defect
        out.append({"evidence": loc, "findings": sorted(ids),
                    "attributed_to": {i: (v or ["unattributed"]) for i, v in per.items()}})
    return out
