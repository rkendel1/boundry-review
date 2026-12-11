"""Review history: one JSON file per run. The run files are the only source of
truth; listings and comparisons are derived from them, never stored separately.

Store location: --store, else $BOUNDRY_REVIEW_STORE, else ~/.boundry-review
"""

from __future__ import annotations

import json
import os
from pathlib import Path


def store_path(explicit: str | None = None) -> Path:
    p = explicit or os.environ.get("BOUNDRY_REVIEW_STORE") or "~/.boundry-review"
    return Path(p).expanduser()


class Store:
    def __init__(self, root: Path):
        self.root = root
        self.runs = root / "runs"
        self.cache = root / "cache"
        self.unreadable: list[str] = []  # run files that exist but could not be parsed

    def save(self, report: dict) -> Path:
        self.runs.mkdir(parents=True, exist_ok=True)
        path = self.runs / f"{report['run_id']}.json"
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(report, indent=2, sort_keys=False) + "\n")
        tmp.replace(path)  # atomic: a run file is either complete or absent
        return path

    def all(self) -> list[dict]:
        if not self.runs.is_dir():
            return []
        out, bad = [], []
        for f in sorted(self.runs.glob("*.json")):
            try:
                out.append(json.loads(f.read_text()))
            except (ValueError, OSError) as e:
                bad.append(f"{f}: {e}")  # never silently drop history; callers must surface this
        self.unreadable = bad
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
            return json.loads(p.read_text())
        matches = sorted(self.runs.glob(f"{ref}*.json")) if self.runs.is_dir() else []
        if not matches:
            raise KeyError(f"no run matching '{ref}' in {self.runs}")
        if len(matches) > 1:
            raise KeyError(f"'{ref}' matches {len(matches)} runs; give more of the id")
        return json.loads(matches[0].read_text())


def compare(old: dict, new: dict) -> dict:
    """What changed between two runs of the same target."""
    o = {x["id"]: x for x in old["outcomes"]}
    n = {x["id"]: x for x in new["outcomes"]}
    common = sorted(set(o) & set(n))
    entries = {k: [] for k in ("resolved", "regressed", "new_findings", "persisting", "status_changed",
                               "newly_evaluated", "lost_evidence", "only_in_old", "only_in_new")}
    for k in common:
        a, b = o[k], n[k]
        ac, bc = a["class"], b["class"]
        row = {"id": k, "title": b["title"], "severity": b["severity"], "gate": b["gate"],
               "old": a["status"], "new": b["status"]}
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
        elif a["status"] != b["status"]:
            entries["status_changed"].append(row)
    entries["only_in_old"] = sorted(set(o) - set(n))
    entries["only_in_new"] = sorted(set(n) - set(o))

    warnings = []
    if old["target"]["key"] != new["target"]["key"]:
        warnings.append(f"different targets: {old['target']['ref']} vs {new['target']['ref']}")
    if old["standard"]["version"] != new["standard"]["version"]:
        warnings.append(f"standard changed {old['standard']['version']} -> {new['standard']['version']}: "
                        "differences may come from the criteria, not the target")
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
