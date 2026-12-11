"""Operational reliability of the history store."""

import json
import shutil
import subprocess
import sys
import time

from boundry_review.cli import main
from boundry_review.store import Store, canonical_hash

from conftest import GOOD_REPO, make_repo


def _run(repo, store, *extra):
    return main(["run", "dx", str(repo), "--store", str(store), *extra])


def test_interrupted_write_is_invisible_and_reported(tmp_path, capsys):
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    store = tmp_path / "s"
    _run(repo, store)
    (store / "runs" / ".20261211T000000000000Z-dead.1234.tmp").write_text('{"schema": "boundry-')
    s = Store(store)
    assert len(s.all()) == 1 and s.problems == []
    v = s.verify()
    assert v["problems"] == [] and v["interrupted_writes"]


def test_concurrent_reviews(tmp_path):
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    store = tmp_path / "s"
    procs = [subprocess.Popen([sys.executable, "-m", "boundry_review", "run", "dx,security", str(repo), "--store", str(store)],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for _ in range(8)]
    codes = [p.wait(timeout=120) for p in procs]
    assert set(codes) <= {0, 1, 2, 3}
    s = Store(store)
    runs = s.all()
    assert len(runs) == 8 and len({r["run_id"] for r in runs}) == 8
    assert s.verify()["problems"] == []


def test_duplicate_runs_compare_clean(tmp_path, capsys):
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    store = tmp_path / "s"
    _run(repo, store)
    _run(repo, store)
    capsys.readouterr()
    main(["compare", "--target", str(repo), "--store", str(store), "--format", "json"])
    c = json.loads(capsys.readouterr().out)
    changed = [k for k in ("resolved", "regressed", "new_findings", "status_changed", "newly_evaluated", "lost_evidence") if c[k]]
    assert changed == []


def test_invalid_records_are_excluded_and_named(tmp_path, capsys):
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    store = tmp_path / "s"
    _run(repo, store)
    good = next((store / "runs").glob("*.json"))
    r = json.loads(good.read_text())

    tampered = dict(r, run_id="20261211T000000000001Z-aaaaaa")
    tampered["integrity"] = {"sha256": canonical_hash(tampered)}
    tampered["overall"] = dict(tampered["overall"], decision="ready")  # edited after hashing
    (store / "runs" / "20261211T000000000001Z-aaaaaa.json").write_text(json.dumps(tampered))
    (store / "runs" / "20261211T000000000002Z-bbbbbb.json").write_text(json.dumps({"schema": "boundry-review/report@99"}))
    (store / "runs" / "20261211T000000000003Z-cccccc.json").write_text(json.dumps(dict(r)))  # name != run id
    (store / "runs" / "20261211T000000000004Z-dddddd.json").write_text('{"schema": "boundry-review/report@2", "run_')

    s = Store(store)
    assert [x["run_id"] for x in s.all()] == [r["run_id"]]
    text = "\n".join(s.problems)
    assert "integrity hash mismatch" in text and "report@99" in text and "does not match run id" in text and "unreadable" in text
    assert main(["verify", "--store", str(store)]) == 1


def test_interrupted_assessment_saves_nothing(tmp_path, capsys):
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    store = tmp_path / "s"
    bad = tmp_path / "a.json"
    bad.write_text('{"schema": "boundry-review/assessment@1", "assessor": {"id": "x"}, "outcomes": [{"criterion": "DX-0')
    assert _run(repo, store, "--assessment", str(bad)) == 64
    assert "truncated" in capsys.readouterr().err
    assert not (store / "runs").exists() or not list((store / "runs").glob("*.json"))


def test_missing_or_corrupt_evidence_blob_is_detected(tmp_path):
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    store = tmp_path / "s"
    _run(repo, store)
    s = Store(store)
    blobs = sorted(p for p in (store / "blobs").rglob("*") if p.is_file())
    blobs[0].write_bytes(b"damaged")
    blobs[1].unlink()
    problems = "\n".join(s.verify()["problems"])
    assert "corrupt" in problems and "missing blob" in problems


def test_backup_and_restore(tmp_path, capsys):
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    store = tmp_path / "s"
    _run(repo, store)
    _run(repo, store)
    before = [r["run_id"] for r in Store(store).all()]
    backup = tmp_path / "backup"
    shutil.copytree(store, backup)
    shutil.rmtree(store)
    shutil.copytree(backup, store)
    s = Store(store)
    assert [r["run_id"] for r in s.all()] == before
    assert s.verify()["problems"] == []
    capsys.readouterr()
    assert main(["replay", before[-1], "--store", str(store)]) == 0


def test_scale(tmp_path, capsys):
    """Thousands of files and hundreds of runs stay usable. Times are recorded in the assertion messages."""
    files = dict(GOOD_REPO)
    for i in range(3000):
        files[f"src/pkg{i % 30}/mod{i}.py"] = f"def f{i}():\n    return {i}\n"
    repo = make_repo(tmp_path / "r", files)
    store = tmp_path / "s"
    t0 = time.time()
    assert _run(repo, store) in (0, 1, 2, 3)
    run_s = time.time() - t0
    assert run_s < 30, f"dx review of 3006 files took {run_s:.1f}s"

    src = next((store / "runs").glob("*.json"))
    r = json.loads(src.read_text())
    for i in range(300):
        rid = f"2026120{1 + i // 100}T{i:06d}000000Z-{i:06x}"
        c = dict(r, run_id=rid)
        c.pop("integrity")
        c["integrity"] = {"algorithm": "sha256-canonical-json", "sha256": canonical_hash(c)}
        (store / "runs" / f"{rid}.json").write_text(json.dumps(c))
    t0 = time.time()
    s = Store(store)
    assert len(s.all()) == 301
    v = s.verify()
    hist_s = time.time() - t0
    assert v["problems"] == [] and hist_s < 20, f"loading and verifying 301 runs took {hist_s:.1f}s"
