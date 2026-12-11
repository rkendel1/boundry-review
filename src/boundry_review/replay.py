"""Replay: re-run a recorded review from what was recorded, and say whether it reproduces.

A replay uses the run's own stored artifacts, not whatever exists today:
  * the review library, from the stored copy (so later edits to criteria do not leak in),
  * the assessments, from the stored copies,
  * the target, at the recorded commit (git), from the stored document, or from a
    directory whose content digest matches the recorded one,
  * the recorded time, for time-dependent checks.

Every outcome is compared on status, class, gap reason and the exact evidence
(locator + content hash). Differences are either expected (test execution not
repeated) or unexpected; a run reproduces only with no unexpected differences.
"""

from __future__ import annotations

import datetime as _dt
import json
import tempfile
from pathlib import Path

from .engine import Inputs, evaluate
from .library import load_library
from .targets import GITHUB_RE, TargetError, materialize_commit, resolve


class ReplayError(Exception):
    pass


def _ts(iso: str) -> float:
    return _dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def _evidence_set(o: dict) -> set:
    return {(e["locator"], e.get("sha256")) for e in o["evidence"]}


def replay(store, run_ref: str, *, source: str | None = None, allow_exec: bool = False) -> dict:
    orig = store.get(run_ref)
    if orig.get("legacy"):
        raise ReplayError(f"run {orig['run_id']} was written by engine 0.1, which stored no artifacts; it cannot be replayed")
    art = orig["artifacts"]
    with tempfile.TemporaryDirectory(prefix="boundry-replay-lib-") as libdir:
        # Library, exactly as it was.
        for name, sha in art["library"].items():
            p = Path(libdir) / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(store.get_blob(sha))
        lib = load_library(Path(libdir))
        if lib.digest != orig["library"]["digest"]:
            raise ReplayError("stored library does not match the run's recorded library digest")

        # Assessments, exactly as they were.
        assessments = []
        for sha in art["assessments"]:
            raw = store.get_blob(sha)
            data = json.loads(raw)
            data["_source"] = {"path": f"store:blob/{sha}", "sha256": sha, "bytes": raw}
            assessments.append(data)

        target, keep, how = _recover_target(store, orig, source)
        target.exclude = tuple(orig["options"].get("exclude") or ())
        try:
            ids = [d["id"] for d in orig["disciplines"]]
            new = evaluate(lib, lib.select(ids), target, Inputs(assessments=assessments, allow_exec=allow_exec,
                                                                    as_of=_ts(orig.get("as_of") or orig["created_at"]),
                                                                    context=orig["options"].get("context") or {}))
        finally:
            if keep is not None:
                keep.cleanup()

    want = orig["target"]["fingerprint"].get("content_digest")
    got = new["target"]["fingerprint"]["content_digest"]
    o_by = {o["id"]: o for o in orig["outcomes"]}
    n_by = {o["id"]: o for o in new["outcomes"]}
    unexpected, expected = [], []
    for oid in sorted(set(o_by) | set(n_by)):
        a, b = o_by.get(oid), n_by.get(oid)
        if a is None or b is None:
            unexpected.append({"id": oid, "difference": "present in only one run"})
            continue
        diffs = [f"{k}: {a.get(k)} -> {b.get(k)}" for k in ("status", "class", "gap_reason") if a.get(k) != b.get(k)]
        if _evidence_set(a) != _evidence_set(b):
            diffs.append("evidence differs")
        if not diffs:
            continue
        row = {"id": oid, "difference": "; ".join(diffs)}
        if a["source"] == "check:tests_run" and not allow_exec:
            expected.append(row | {"reason": "test execution was not repeated (replay without --allow-exec)"})
        elif a["source"] == "check:tests_run":
            expected.append(row | {"reason": "test execution was repeated; its results may legitimately differ"})
        else:
            unexpected.append(row)
    if "defects" in orig:
        # Library 2.2+: the defect grouping is derived from the same inputs and must reproduce too.
        shape = lambda r: sorted((d["id"], d["primary"]["criterion"], tuple(sorted(m["criterion"] for m in d["related"])))
                                 for d in (r.get("defects") or {}).get("items", []))
        if shape(orig) != shape(new):
            unexpected.append({"id": "defects", "difference": f"distinct defects {orig['defects']['count']} -> "
                                                              f"{(new.get('defects') or {}).get('count')}, or grouped differently"})
    return {
        "schema": "boundry-review/replay@1",
        "run_id": orig["run_id"],
        "target_recovered_from": how,
        "target_state": "identical" if want == got else "differs",
        "recorded_content_digest": want,
        "replayed_content_digest": got,
        "library_digest": orig["library"]["digest"],
        "decision": {"recorded": orig["overall"]["decision"], "replayed": new["overall"]["decision"]},
        "reproduced": want == got and not unexpected,
        "unexpected_differences": unexpected,
        "expected_differences": expected,
    }


def _recover_target(store, orig: dict, source: str | None):
    t = orig["target"]
    fp = t["fingerprint"]
    art = orig["artifacts"]
    if t["kind"] == "document":
        if not art.get("document"):
            raise ReplayError("the reviewed document was not stored with this run")
        tmp = tempfile.TemporaryDirectory(prefix="boundry-replay-doc-")
        p = Path(tmp.name) / fp["path"]
        p.write_bytes(store.get_blob(art["document"]))
        return resolve(str(p), store.cache), tmp, "stored document"
    if fp.get("type") == "git" and fp.get("commit"):
        if source:
            repo = Path(source)
        elif t["key"].startswith("github:"):
            m = GITHUB_RE.match(t["ref"])
            repo = store.cache / "github" / m.group(1) / m.group(2)
        else:
            repo = Path(t["ref"])
        if not (repo / ".git").exists():
            raise ReplayError(f"no git repository at {repo} to recover commit {fp['commit']} from; pass --source")
        try:
            path, tmp = materialize_commit(repo, fp["commit"])
        except TargetError as e:
            raise ReplayError(str(e)) from e
        target = resolve(str(path), store.cache)
        note = f"git commit {fp['commit']}" + (" (original run had uncommitted changes)" if fp.get("dirty") else "")
        return target, tmp, note
    if not source:
        raise ReplayError("the target was not a git commit; pass --source with a directory to check against the recorded content digest")
    return resolve(source, store.cache), None, f"directory {source} (checked against recorded content digest)"
