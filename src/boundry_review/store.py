"""Review history.

Layout under the store root:
  runs/<run_id>.json       one report per run (the only record of a run)
  blobs/<aa>/<sha256>      content-addressed copies of everything a run relied on:
                           cited target files, assessment files, the review
                           library, and reviewed documents
  cache/                   clones of remote targets (disposable)

A run file carries an integrity hash over its own content and the hashes of
every blob it relied on, so a review can be re-checked and replayed after the
target, the library or the assessments have changed or disappeared. Listings
and comparisons are derived from run files; nothing else is a source of truth.

Store location: --store, else $BOUNDRY_REVIEW_STORE, else ~/.boundry-review
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from .assessment import _LOC
from .targets import normalize_path

SUPPORTED = ("boundry-review/report@1", "boundry-review/report@2")
CURRENT = "boundry-review/report@2"


def store_path(explicit: str | None = None) -> Path:
    p = explicit or os.environ.get("BOUNDRY_REVIEW_STORE") or "~/.boundry-review"
    return Path(p).expanduser()


def canonical_hash(report: dict) -> str:
    body = {k: v for k, v in report.items() if k != "integrity"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def migrate(report: dict) -> dict:
    """Bring an older report into the current shape, in memory. Never rewrites the file."""
    schema = report.get("schema")
    if schema == CURRENT:
        return report
    if schema != "boundry-review/report@1":
        raise ValueError(f"unsupported report schema '{schema}'")
    r = dict(report)
    r["legacy"] = {"schema": schema, "note": "written by engine 0.1: no integrity hash, no stored evidence, no gap reasons"}
    r.setdefault("library", {"digest": None, "calibration": "unrecorded", "calibration_note": ""})
    r["overall"] = dict(r["overall"], provisional=True)
    t = dict(r["target"])
    t.setdefault("snapshot", {"recoverable": False, "how": "not recorded by engine 0.1"})
    t.setdefault("scope", None)
    r["target"] = t
    outs = []
    for o in r["outcomes"]:
        o = dict(o)
        o.setdefault("scope", "full")
        o.setdefault("dissent", [])
        o.setdefault("interpretation", {"by": o.get("source"), "text": o.get("summary", "")})
        if o.get("class") == "gap":
            o.setdefault("gap_reason", "verification_required" if o.get("status") == "implemented" else "unrecorded")
        else:
            o.setdefault("gap_reason", None)
        outs.append(o)
    r["outcomes"] = outs
    return r


class StoreProblem(Exception):
    pass


class Store:
    def __init__(self, root: Path):
        self.root = root
        self.runs = root / "runs"
        self.blobs = root / "blobs"
        self.cache = root / "cache"
        self.problems: list[str] = []  # runs that exist but were excluded; callers must surface these

    # -- blobs -------------------------------------------------------------

    def blob_path(self, sha: str) -> Path:
        return self.blobs / sha[:2] / sha

    def put_blob(self, data: bytes) -> str:
        sha = hashlib.sha256(data).hexdigest()
        p = self.blob_path(sha)
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name(f"{sha}.{os.getpid()}.tmp")
            tmp.write_bytes(data)
            tmp.replace(p)
        return sha

    def get_blob(self, sha: str) -> bytes:
        p = self.blob_path(sha)
        data = p.read_bytes()
        if hashlib.sha256(data).hexdigest() != sha:
            raise StoreProblem(f"blob {sha} is corrupt")
        return data

    # -- runs --------------------------------------------------------------

    def save(self, report: dict, *, target=None, assessments=(), library=None) -> Path:
        """Store everything the run relied on, then the run itself (atomically, last)."""
        artifacts = {"library": {}, "assessments": [], "cited_files": {}, "document": None}
        if library is not None:
            artifacts["library"] = {name: self.put_blob(data) for name, data in sorted(library.files.items())}
        for a in assessments:
            artifacts["assessments"].append(self.put_blob(a["_source"]["bytes"]))
        if target is not None:
            if target.kind == "document":
                data = target.read_bytes(target.fingerprint["path"])
                if data is not None:
                    artifacts["document"] = self.put_blob(data)
            for o in report["outcomes"]:
                for e in o["evidence"]:
                    if not e.get("sha256"):
                        continue
                    path = normalize_path(_LOC.match(e["locator"]).group("path"))
                    if path and path not in artifacts["cited_files"]:
                        data = target.read_bytes(path)
                        if data is not None and hashlib.sha256(data).hexdigest() == e["sha256"]:
                            artifacts["cited_files"][path] = self.put_blob(data)
        report["artifacts"] = artifacts
        report["integrity"] = {"algorithm": "sha256-canonical-json", "sha256": canonical_hash(report)}
        self.runs.mkdir(parents=True, exist_ok=True)
        path = self.runs / f"{report['run_id']}.json"
        tmp = self.runs / f".{report['run_id']}.{os.getpid()}.tmp"
        tmp.write_text(json.dumps(report, indent=2) + "\n")
        tmp.replace(path)  # atomic: a run file is either complete or absent
        return path

    def _load(self, f: Path) -> dict:
        try:
            r = json.loads(f.read_text())
        except (ValueError, OSError) as e:
            raise StoreProblem(f"{f.name}: unreadable: {e}") from e
        if not isinstance(r, dict) or r.get("schema") not in SUPPORTED:
            raise StoreProblem(f"{f.name}: not a supported review report (schema {r.get('schema') if isinstance(r, dict) else None!r})")
        if r["schema"] == CURRENT:
            want = (r.get("integrity") or {}).get("sha256")
            if want != canonical_hash(r):
                raise StoreProblem(f"{f.name}: integrity hash mismatch: the file was altered or damaged after it was written")
        if f.stem != r.get("run_id"):
            raise StoreProblem(f"{f.name}: file name does not match run id {r.get('run_id')!r}")
        return migrate(r)

    def all(self) -> list[dict]:
        self.problems = []
        if not self.runs.is_dir():
            return []
        out = []
        for f in sorted(self.runs.glob("*.json")):
            try:
                out.append(self._load(f))
            except StoreProblem as e:
                self.problems.append(str(e))  # never silently drop history
        return out  # run ids sort chronologically

    def for_target(self, key: str) -> list[dict]:
        return [r for r in self.all() if r["target"]["key"] == key]

    def latest(self, key: str) -> dict | None:
        runs = self.for_target(key)
        return runs[-1] if runs else None

    def get(self, ref: str) -> dict:
        """Load a run by id or unique id prefix, or a path to a report file."""
        p = Path(ref)
        if p.is_file():
            return self._load(p)
        matches = sorted(self.runs.glob(f"{ref}*.json")) if self.runs.is_dir() else []
        if not matches:
            raise KeyError(f"no run matching '{ref}' in {self.runs}")
        if len(matches) > 1:
            raise KeyError(f"'{ref}' matches {len(matches)} runs; give more of the id")
        return self._load(matches[0])

    def verify(self) -> dict:
        """Check every run and every blob it references. Use after backup/restore."""
        runs = self.all()
        problems = list(self.problems)
        checked = 0
        for r in runs:
            if r.get("legacy"):
                continue
            art = r.get("artifacts") or {}
            shas = list((art.get("library") or {}).values()) + list(art.get("assessments") or []) \
                + list((art.get("cited_files") or {}).values()) + ([art["document"]] if art.get("document") else [])
            for sha in shas:
                checked += 1
                try:
                    self.get_blob(sha)
                except FileNotFoundError:
                    problems.append(f"{r['run_id']}: missing blob {sha}")
                except StoreProblem as e:
                    problems.append(f"{r['run_id']}: {e}")
            for path, sha in (art.get("cited_files") or {}).items():
                for o in r["outcomes"]:
                    for e in o["evidence"]:
                        if e.get("sha256") and normalize_path(_LOC.match(e["locator"]).group("path")) == path \
                                and e["sha256"] != sha:
                            problems.append(f"{r['run_id']}: evidence {e['locator']} hash differs from stored blob")
        leftovers = sorted(p.name for p in self.runs.glob(".*.tmp")) if self.runs.is_dir() else []
        return {"runs": len(runs), "legacy_runs": sum(bool(r.get("legacy")) for r in runs),
                "blobs_checked": checked, "problems": problems, "interrupted_writes": leftovers}


def compare(old: dict, new: dict) -> dict:
    """What changed between two runs of the same target."""
    o = {x["id"]: x for x in old["outcomes"]}
    n = {x["id"]: x for x in new["outcomes"]}
    common = sorted(set(o) & set(n))
    entries = {k: [] for k in ("resolved", "regressed", "new_findings", "persisting", "status_changed",
                               "newly_evaluated", "lost_evidence", "only_in_old", "only_in_new", "retired")}
    for k in common:
        a, b = o[k], n[k]
        ac, bc = a["class"], b["class"]
        row = {"id": k, "title": b["title"], "severity": b["severity"], "gate": b["gate"],
               "old": a["status"], "new": b["status"], "old_class": ac, "new_class": bc,
               "new_gap_reason": b.get("gap_reason")}
        if ac == "finding" and bc == "pass":
            entries["resolved"].append(row)
        elif ac == "pass" and bc == "finding":
            entries["regressed"].append(row)
        elif ac != "finding" and bc == "finding":
            entries["new_findings"].append(row)
        elif ac == "finding" and bc == "finding":
            entries["persisting"].append(row)
            if a["status"] != b["status"]:
                entries["status_changed"].append(row)
        elif ac == "gap" and bc in ("pass", "finding"):
            entries["newly_evaluated"].append(row)
        elif ac in ("pass", "finding") and bc == "gap":
            entries["lost_evidence"].append(row)
        elif a["status"] != b["status"] or ac != bc:
            entries["status_changed"].append(row)
    entries["only_in_old"] = sorted(set(o) - set(n))
    entries["only_in_new"] = sorted(set(n) - set(o))
    # Criteria retired by a later library: show what replaced them rather than
    # letting the old finding silently disappear.
    retired = {(r["discipline"], r["id"]): r for r in new.get("retired_criteria", [])}
    remapped = []
    for k in entries["only_in_old"]:
        disc, cid = k.split("/", 1)
        r = retired.get((disc, cid))
        if r is None:
            continue
        remapped.append({"id": k, "old": o[k]["status"], "old_class": o[k]["class"], "reason": r["reason"],
                         "replaced_by": [{"id": f"{disc}/{x}", "new": n[f"{disc}/{x}"]["status"],
                                          "new_class": n[f"{disc}/{x}"]["class"]}
                                         for x in r["replaced_by"] if f"{disc}/{x}" in n]})
    entries["retired"] = remapped

    warnings = []
    if old["target"]["key"] != new["target"]["key"]:
        warnings.append(f"different targets: {old['target']['ref']} vs {new['target']['ref']}")
    if old["standard"]["version"] != new["standard"]["version"]:
        warnings.append(f"standard changed {old['standard']['version']} -> {new['standard']['version']}: "
                        "differences may come from the criteria, not the target")
    for r, label in ((old, "old"), (new, "new")):
        if r.get("legacy"):
            warnings.append(f"{label} run was written by engine 0.1: no gap reasons or stored evidence")
    ov = {d["id"]: d["version"] for d in old["disciplines"]}
    for d in new["disciplines"]:
        if d["id"] in ov and ov[d["id"]] != d["version"]:
            warnings.append(f"discipline {d['id']} changed {ov[d['id']]} -> {d['version']}")
    od = {d["id"]: d for d in old["disciplines"]}
    decisions = [{"discipline": d["id"], "old": od[d["id"]].get("decision"), "new": d.get("decision"),
                  "old_coverage": od[d["id"]].get("coverage"), "new_coverage": d.get("coverage")}
                 for d in new["disciplines"] if d["id"] in od]
    return {
        "schema": "boundry-review/comparison@1",
        "old": {"run_id": old["run_id"], "created_at": old["created_at"], "fingerprint": old["target"]["fingerprint"]},
        "new": {"run_id": new["run_id"], "created_at": new["created_at"], "fingerprint": new["target"]["fingerprint"]},
        "overall": {"old": old["overall"]["decision"], "new": new["overall"]["decision"]},
        "decisions": decisions,
        "warnings": warnings,
        **entries,
    }
