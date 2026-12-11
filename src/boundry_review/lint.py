"""Library lint: structural warnings about the criteria themselves.

`validate` says whether the library can run. `lint` says where it is likely to
judge badly: criteria that count the same evidence twice, gates that are not
severe, criteria that no target in this release can settle, and the share of
judgment-only criteria. These are prompts for calibration, not verdicts; the
owner of the standard decides.
"""

from __future__ import annotations

import json
import re
from itertools import combinations

STOP = {"the", "a", "an", "and", "or", "of", "to", "is", "are", "in", "on", "for", "with", "be", "it", "its",
        "does", "do", "can", "this", "that", "by", "as", "at", "from", "every", "each", "not", "no"}


def _tokens(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", s.lower()) if w not in STOP and len(w) > 2}


def lint(library) -> list[dict]:
    out = []
    crits = [c for d in library.disciplines.values() for c in d.criteria]

    # Same deterministic check (type + parameters) on several criteria: one fact counted more than once.
    by_check = {}
    for c in crits:
        for chk in c.checks:
            sig = json.dumps(chk, sort_keys=True)
            by_check.setdefault(sig, []).append(c.id)
    for sig, ids in by_check.items():
        if len(set(ids)) > 1:
            out.append({"kind": "duplicate_check", "criteria": sorted(set(ids)),
                        "detail": f"identical check {json.loads(sig)['type']} drives several criteria; "
                                  "one defect will be counted more than once in a combined review"})

    # Wording overlap across disciplines.
    for a, b in combinations(crits, 2):
        if a.discipline == b.discipline:
            continue
        ta, tb = _tokens(a.title + " " + a.question), _tokens(b.title + " " + b.question)
        j = len(ta & tb) / len(ta | tb) if ta | tb else 0
        if j >= 0.3:
            out.append({"kind": "possible_overlap", "criteria": [a.id, b.id],
                        "detail": f"similar wording (jaccard {j:.2f}): '{a.title}' / '{b.title}'"})

    for d in library.disciplines.values():
        for c in d.criteria:
            if c.gate and c.severity not in ("high", "critical"):
                out.append({"kind": "weak_gate", "criteria": [c.id],
                            "detail": f"gate with severity '{c.severity}': a gate blocks the decision, so its severity should say so"})
            unsettleable = [k for k in c.targets if c.scope_for(k) == "partial" and c.pass_at == "verified"]
            if unsettleable:
                out.append({"kind": "needs_outside_evidence", "criteria": [c.id],
                            "detail": f"from {', '.join(unsettleable)} this can only pass with observation or external evidence"})
        judgment = [c.id for c in d.criteria if not c.checks]
        out.append({"kind": "judgment_share", "criteria": [d.id],
                    "detail": f"{len(judgment)}/{len(d.criteria)} criteria have no deterministic check and depend on assessors"})
    if library.calibration != "calibrated":
        out.append({"kind": "uncalibrated", "criteria": [],
                    "detail": "library calibration is 'draft': reports are marked provisional until the owner calibrates it"})
    return out
