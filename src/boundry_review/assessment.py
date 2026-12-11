"""Assessments: judgment outcomes produced outside the engine.

An assessment is a JSON file produced by any assessor (a coding agent, a model
behind any provider, a person, another tool) that answers criteria the
deterministic checks could not settle. The engine does not trust it. It:

  * rejects outcomes for criteria that are not in the reviewed disciplines, and
    every outcome for a criterion the same assessor answered more than once
    (an assessor that contradicts itself has not answered),
  * downgrades outcomes without surviving evidence to 'unverified',
  * verifies file evidence against the target: the path must be inside the
    target and listed in it, the line range must exist, a quoted excerpt must
    appear at the cited lines,
  * records the content hash of every cited file, so the evidence can be
    re-checked later even if the target moves on,
  * re-derives the kind of file evidence from the path, so prose cannot be
    relabelled as source code,
  * caps each status by the strongest evidence kind that survived,
  * labels provenance: 'confirmed' (excerpt found at the cited place),
    'located' (the cited file/lines exist; no substantive excerpt to check),
    'attested' (outside the target; recorded, cannot be checked).

Contract: schema/assessment.schema.json.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .targets import normalize_path

SCHEMA_ID = "boundry-review/assessment@1"
CONFIDENCE = ("high", "medium", "low")
MIN_EXCERPT = 12      # non-whitespace characters needed for an excerpt to confirm anything
LINE_TOLERANCE = 3    # excerpt may sit this many lines outside the cited range


class AssessmentError(Exception):
    pass


def load(path: Path) -> dict:
    raw = Path(path).read_bytes()
    try:
        data = json.loads(raw)
    except ValueError as e:
        raise AssessmentError(f"{path}: not valid JSON (truncated or corrupt?): {e}") from e
    if not isinstance(data, dict) or data.get("schema") != SCHEMA_ID:
        raise AssessmentError(f"{path}: 'schema' must be \"{SCHEMA_ID}\"")
    assessor = data.get("assessor")
    if not isinstance(assessor, dict) or not assessor.get("id"):
        raise AssessmentError(f"{path}: 'assessor.id' is required (who or what produced these judgments)")
    if not isinstance(data.get("outcomes"), list):
        raise AssessmentError(f"{path}: 'outcomes' must be a list")
    data["_source"] = {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest(), "bytes": raw}
    return data


_WS = re.compile(r"\s+")
_LOC = re.compile(r"^(?P<path>.+?)(?::(?P<a>\d+)(?:-(?P<b>\d+))?)?$")


def _norm(s: str) -> str:
    return _WS.sub(" ", s).strip()


def verify_evidence(ev: dict, target, std) -> tuple[dict | None, str | None]:
    """Return (evidence, None) if kept, or (None, reason) if discarded."""
    if not isinstance(ev, dict):
        return None, "evidence item is not an object"
    kind = ev.get("kind")
    if kind not in std.evidence_caps:
        return None, f"unknown evidence kind '{kind}'"
    locator = ev.get("locator")
    if not isinstance(locator, str) or not locator.strip():
        return None, "evidence has no locator"
    out = {k: ev[k] for k in ("kind", "locator", "excerpt", "note") if isinstance(ev.get(k), str) and ev[k]}

    if std.evidence_locators.get(kind) != "file":
        if not (out.get("excerpt") or out.get("note")):
            return None, f"{kind} evidence at '{locator}' records nothing observed (needs excerpt or note)"
        out["provenance"] = "attested"
        return out, None

    m = _LOC.match(locator.strip())
    raw_path = m.group("path")
    if target.kind == "document" and raw_path in (target.ref, Path(target.ref).name):
        raw_path = target.fingerprint["path"]
    path = normalize_path(raw_path)
    if path is None:
        return None, f"'{raw_path}' is absolute or leaves the target"
    if not target.has_file(path):
        return None, f"'{path}' is not a file in the target"
    text = target.read(path)
    if text is None:
        return None, f"'{path}' could not be read as text inside the target"
    lines = text.splitlines()
    a = b = None
    if m.group("a"):
        a, b = int(m.group("a")), int(m.group("b") or m.group("a"))
        if a < 1 or b < a or b > len(lines):
            return None, f"line range {a}-{b} is outside '{path}' ({len(lines)} lines)"
    excerpt = out.get("excerpt")
    provenance = "located"
    if excerpt:
        ne = _norm(excerpt)
        if len(ne.replace(" ", "")) < MIN_EXCERPT:
            out["note"] = (out.get("note", "") + " [excerpt too short to confirm content]").strip()
        else:
            region = text if a is None else "\n".join(lines[max(0, a - 1 - LINE_TOLERANCE): b + LINE_TOLERANCE])
            if ne not in _norm(region):
                where = "file" if a is None else f"cited lines {a}-{b}"
                return None, f"excerpt not found in '{path}' ({where})"
            provenance = "confirmed"
    actual = target.kind_of(path)
    if actual != kind:
        out["kind"] = actual
        out["note"] = (out.get("note", "") + f" [kind reclassified from '{kind}' to '{actual}' by path]").strip()
    out["locator"] = path + (f":{a}" + (f"-{b}" if b != a else "") if a else "")
    out["sha256"] = target.file_sha256(path)
    out["provenance"] = provenance
    return out, None


def cap_status(status: str, evidence: list[dict], std, document_is_subject: bool) -> tuple[str, str | None]:
    """Cap a ladder status by the strongest evidence kind present."""
    rank = std.status_rank
    if status not in rank:
        return status, None
    best = -1
    for ev in evidence:
        cap = std.evidence_caps.get(ev["kind"])
        if ev["kind"] == "document" and document_is_subject:
            # The document is what is being judged: it can show the thing exists,
            # but 'verified' still needs execution, observation or external evidence.
            cap = "implemented"
        best = max(best, rank.get(cap, -1))
    if best >= 0 and rank[status] > best:
        capped = next(s for s, r in rank.items() if r == best)
        kinds = sorted({ev["kind"] for ev in evidence})
        return capped, f"status capped from '{status}' to '{capped}': evidence kinds {kinds} cannot support more"
    return status, None


def normalize(outcome: dict, criterion, target, std, assessor_id: str, stale: bool) -> dict:
    """Turn one raw assessor outcome into a checked candidate."""
    notes = []
    source = f"assessment:{assessor_id}"
    summary = outcome.get("summary") if isinstance(outcome.get("summary"), str) else ""
    status = outcome.get("status")
    gap_reason = outcome.get("gap_reason")
    if gap_reason is not None and gap_reason not in std.gap_reasons:
        notes.append(f"unknown gap_reason '{gap_reason}' ignored")
        gap_reason = None
    base = {"summary": summary, "source": source, "recommendation": outcome.get("recommendation"),
            "scope_declared": outcome.get("scope"), "limitations": outcome.get("limitations"),
            # Defect declarations (library 2.2+): checked by the engine against the evidence kept below.
            "defects": outcome.get("defects") if isinstance(outcome.get("defects"), list) else None}
    if status not in std.statuses:
        return base | {"status": "unverified", "confidence": "low", "evidence": [], "gap_reason": "insufficient_evidence",
                       "notes": [f"invalid status '{status}' rejected"]}
    kept, discarded = [], 0
    for ev in outcome.get("evidence") or []:
        good, why = verify_evidence(ev, target, std)
        if good:
            kept.append(good)
        else:
            discarded += 1
            notes.append(f"evidence discarded: {why}")
    if status != "unverified" and not kept:
        notes.append(f"'{status}' downgraded to 'unverified': no evidence survived verification")
        status = "unverified"
        gap_reason = "insufficient_evidence"
    if status == "not_applicable" and not summary:
        notes.append("'not_applicable' downgraded to 'unverified': a reason (summary) is required")
        status, gap_reason = "unverified", "insufficient_evidence"
    # Status semantics (standard [semantics], library 2.0+). Each rule only
    # withholds a status the evidence does not support; none can raise one.
    if status == "missing" and std.rule("missing_requires_adequate_inspection") and outcome.get("scope") != "complete":
        notes.append("'missing' downgraded to 'unverified': absence is a conclusion only after adequate inspection; "
                     "the assessor did not declare scope 'complete' for this criterion")
        status, gap_reason = "unverified", "insufficient_evidence"
    if status == "designed" and std.rule("designed_requires_documented_intent") and not any(
            e["kind"] in ("document", "external") for e in kept):
        notes.append("'designed' downgraded to 'unverified': 'designed' means documented intent, and no document "
                     "or external evidence of that intent survived")
        status, gap_reason = "unverified", "insufficient_evidence"
    if status == "unverified" and gap_reason is None:
        gap_reason = "insufficient_evidence"
    status, capnote = cap_status(status, kept, std, criterion.document_is_subject)
    if capnote:
        notes.append(capnote)
    confidence = outcome.get("confidence") if outcome.get("confidence") in CONFIDENCE else "low"
    if kept and confidence == "high" and not any(e["provenance"] == "confirmed" for e in kept):
        confidence = "medium"
        notes.append("confidence limited to 'medium': no evidence item was confirmed against the target content")
    if outcome.get("scope") == "partial" and confidence == "high":
        confidence = "medium"
        notes.append("confidence limited to 'medium': assessor examined only part of the relevant system")
    if stale:
        confidence = "low"
        notes.append("assessment was made against a different target version; confidence set to 'low'")
    return base | {"status": status, "confidence": confidence, "evidence": kept, "notes": notes,
                   "gap_reason": gap_reason if status == "unverified" else None, "discarded_evidence": discarded,
                   "capped": bool(capnote)}


def duplicate_criteria(assessment: dict) -> set[str]:
    seen, dup = set(), set()
    for o in assessment["outcomes"]:
        cid = o.get("criterion") if isinstance(o, dict) else None
        if cid in seen:
            dup.add(cid)
        seen.add(cid)
    return dup


def is_stale(assessment: dict, target) -> bool:
    claimed = (assessment.get("target") or {}).get("fingerprint")
    if not claimed:
        return False
    fp = target.fingerprint
    if claimed in {fp.get("commit"), fp.get("sha256")} - {None}:
        return False
    return claimed != target.content_digest()
