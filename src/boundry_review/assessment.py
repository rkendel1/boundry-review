"""Assessments: judgment outcomes produced outside the engine.

An assessment is a JSON file produced by any assessor (a coding agent, a model
behind any provider, a person, another tool) that answers criteria the
deterministic checks could not settle. The engine does not trust it. It:

  * rejects outcomes for criteria that are not in the reviewed disciplines,
  * downgrades outcomes without evidence to 'unverified',
  * verifies file evidence against the target: the path must exist, the line
    range must be in the file, a quoted excerpt must appear in it,
  * re-derives the kind of file evidence from the path, so prose cannot be
    relabelled as source code,
  * caps each status by the strongest evidence kind that survived,
  * marks evidence it could confirm vs evidence it can only record as attested.

Contract: schema/assessment.schema.json.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

SCHEMA_ID = "boundry-review/assessment@1"
CONFIDENCE = ("high", "medium", "low")


class AssessmentError(Exception):
    pass


def load(path: Path) -> dict:
    raw = Path(path).read_bytes()
    try:
        data = json.loads(raw)
    except ValueError as e:
        raise AssessmentError(f"{path}: not valid JSON: {e}") from e
    if not isinstance(data, dict) or data.get("schema") != SCHEMA_ID:
        raise AssessmentError(f"{path}: 'schema' must be \"{SCHEMA_ID}\"")
    assessor = data.get("assessor")
    if not isinstance(assessor, dict) or not assessor.get("id"):
        raise AssessmentError(f"{path}: 'assessor.id' is required (who or what produced these judgments)")
    if not isinstance(data.get("outcomes"), list):
        raise AssessmentError(f"{path}: 'outcomes' must be a list")
    data["_source"] = {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest()}
    return data


_WS = re.compile(r"\s+")
_LOC = re.compile(r"^(?P<path>.+?)(?::(?P<a>\d+)(?:-(?P<b>\d+))?)?$")


def _norm(s: str) -> str:
    return _WS.sub(" ", s).strip()


def verify_evidence(ev: dict, target, std, criterion_subject_doc: bool) -> tuple[dict | None, str | None]:
    """Return (evidence, None) if kept, or (None, reason) if discarded."""
    if not isinstance(ev, dict):
        return None, "evidence item is not an object"
    kind = ev.get("kind")
    if kind not in std.evidence_caps:
        return None, f"unknown evidence kind '{kind}'"
    locator = ev.get("locator")
    if not isinstance(locator, str) or not locator.strip():
        return None, "evidence has no locator"
    out = {k: ev[k] for k in ("kind", "locator", "excerpt", "note") if k in ev and ev[k]}

    if std.evidence_locators.get(kind) != "file":
        if not (ev.get("excerpt") or ev.get("note")):
            return None, f"{kind} evidence at '{locator}' records nothing observed (needs excerpt or note)"
        out["provenance"] = "attested"
        return out, None

    m = _LOC.match(locator.strip())
    path = m.group("path")
    if target.kind == "document" and path in (target.ref, Path(target.ref).name):
        path = target.fingerprint["path"]
    if not target.has_file(path):
        return None, f"'{path}' is not a file in the target"
    text = target.read(path)
    if text is None:
        return None, f"'{path}' could not be read as text"
    if m.group("a"):
        a, b = int(m.group("a")), int(m.group("b") or m.group("a"))
        n = len(text.splitlines())
        if a < 1 or b < a or b > n:
            return None, f"line range {a}-{b} is outside '{path}' ({n} lines)"
    excerpt = ev.get("excerpt")
    if excerpt and _norm(excerpt) not in _norm(text):
        return None, f"excerpt not found in '{path}'"
    actual = target.kind_of(path)
    if actual != kind:
        out["kind"] = actual
        out["note"] = (out.get("note", "") + f" [kind reclassified from '{kind}' to '{actual}' by path]").strip()
    out["provenance"] = "confirmed"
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
    status = outcome.get("status")
    if status not in std.statuses:
        return {"status": "unverified", "confidence": "low", "summary": outcome.get("summary", ""),
                "evidence": [], "notes": [f"invalid status '{status}' rejected"], "source": f"assessment:{assessor_id}",
                "recommendation": outcome.get("recommendation")}
    kept = []
    for ev in outcome.get("evidence") or []:
        good, why = verify_evidence(ev, target, std, criterion.document_is_subject)
        if good:
            kept.append(good)
        else:
            notes.append(f"evidence discarded: {why}")
    if status != "unverified" and not kept:
        notes.append(f"'{status}' downgraded to 'unverified': no evidence survived verification")
        status = "unverified"
    if status == "not_applicable" and not outcome.get("summary"):
        notes.append("'not_applicable' downgraded to 'unverified': a reason (summary) is required")
        status = "unverified"
    status, capnote = cap_status(status, kept, std, criterion.document_is_subject)
    if capnote:
        notes.append(capnote)
    confidence = outcome.get("confidence") if outcome.get("confidence") in CONFIDENCE else "low"
    if kept and all(e.get("provenance") == "attested" for e in kept) and confidence == "high":
        confidence = "medium"
        notes.append("confidence limited to 'medium': all evidence is attested, none could be confirmed against the target")
    if stale:
        confidence = "low"
        notes.append("assessment was made against a different target version; confidence set to 'low'")
    return {
        "status": status,
        "confidence": confidence,
        "summary": outcome.get("summary", ""),
        "evidence": kept,
        "notes": notes,
        "source": f"assessment:{assessor_id}",
        "recommendation": outcome.get("recommendation"),
    }


def is_stale(assessment: dict, target) -> bool:
    claimed = (assessment.get("target") or {}).get("fingerprint")
    if not claimed:
        return False
    fp = target.fingerprint
    actual = fp.get("commit") or fp.get("sha256")
    return bool(actual) and claimed != actual
