"""Evidence integrity: can a recorded review be re-checked and reproduced later?"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from boundry_review.cli import main
from boundry_review.library import library_path
from boundry_review.replay import ReplayError, replay
from boundry_review.store import Store

from conftest import GOOD_REPO, make_repo

GIT = ["-c", "user.name=t", "-c", "user.email=t@x.invalid", "-c", "commit.gpgsign=false"]


def commit_all(repo: Path, msg="change"):
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), *GIT, "commit", "-qm", msg], check=True)


def run_json(capsys, *args) -> dict:
    capsys.readouterr()
    main(["run", *args, "--format", "json"])
    return json.loads(capsys.readouterr().out)


@pytest.fixture
def arch_assessment(tmp_path):
    p = tmp_path / "arch.json"
    p.write_text(json.dumps({
        "schema": "boundry-review/assessment@1", "assessor": {"id": "a1", "kind": "agent", "version": "2026.12"},
        "produced_at": "2026-12-11T00:00:00Z",
        "outcomes": [{"criterion": "AR-01", "status": "implemented", "confidence": "high", "summary": "env is the config home",
                      "evidence": [{"kind": "source", "locator": "src/app.py:2", "excerpt": "PORT = os.environ.get('PORT')"}]}],
    }))
    return p


def test_report_records_provenance(tmp_path, capsys, arch_assessment):
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    store = tmp_path / "s"
    r = run_json(capsys, "architecture,production-readiness", str(repo), "--store", str(store), "--assessment", str(arch_assessment))
    fp = r["target"]["fingerprint"]
    assert fp["commit"] and len(fp["content_digest"]) == 64 and fp["dirty"] is False
    assert r["target"]["snapshot"]["recoverable"] is True
    assert r["environment"]["python"] and r["environment"]["git"]
    assert r["library"]["digest"] and r["library"]["calibration"] == "draft" and r["overall"]["provisional"] is True
    assert r["providers"][0]["version"] == "2026.12" and r["providers"][0]["produced_at"]
    ar01 = next(o for o in r["outcomes"] if o["criterion"] == "AR-01")
    assert ar01["interpretation"] == {"by": "assessment:a1", "text": "env is the config home"}
    ev = ar01["evidence"][0]
    assert ev["provenance"] == "confirmed" and len(ev["sha256"]) == 64

    saved = json.loads(next((store / "runs").glob("*.json")).read_text())
    art = saved["artifacts"]
    assert "src/app.py" in art["cited_files"] and art["assessments"] and "standard.toml" in art["library"]
    s = Store(store)
    assert s.get_blob(art["cited_files"]["src/app.py"]) == (repo / "src/app.py").read_bytes()
    assert s.verify()["problems"] == []


def test_old_review_keeps_its_meaning_after_target_changes(tmp_path, capsys, arch_assessment):
    """A branch moving on must not silently change what an old review meant."""
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    store = tmp_path / "s"
    r = run_json(capsys, "architecture", str(repo), "--store", str(store), "--assessment", str(arch_assessment))
    original_app = (repo / "src/app.py").read_bytes()
    (repo / "src/app.py").write_text("print('rewritten')\n")
    commit_all(repo)

    s = Store(store)
    rp = replay(s, r["run_id"])
    assert rp["reproduced"] and rp["target_state"] == "identical", rp
    # The evidence it cited is still exactly recoverable from the store.
    saved = s.get(r["run_id"])
    assert s.get_blob(saved["artifacts"]["cited_files"]["src/app.py"]) == original_app
    # Running today gives a different answer, and says why: the old assessment is stale.
    capsys.readouterr()
    now = run_json(capsys, "architecture", str(repo), "--store", str(store), "--assessment", str(arch_assessment))
    ar01 = next(o for o in now["outcomes"] if o["criterion"] == "AR-01")
    assert ar01["status"] == "unverified"


def test_replay_uses_stored_library_not_current(tmp_path, capsys, arch_assessment):
    lib = tmp_path / "lib"
    shutil.copytree(library_path("durable-representation@1.1.0"), lib)
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    store = tmp_path / "s"
    r = run_json(capsys, "dx", str(repo), "--store", str(store), "--library", str(lib))
    f = lib / "disciplines" / "dx.toml"
    f.write_text(f.read_text().replace('id = "DX-05"\ntitle = "License is declared"', 'id = "DX-05"\ntitle = "Changed"'))
    assert replay(Store(store), r["run_id"])["reproduced"]


def test_replay_document_after_deletion(tmp_path, capsys):
    doc = tmp_path / "plan.md"
    doc.write_text("# Plan\n\nCustomer: clinics losing 6 hours a week to insurance calls.\n")
    store = tmp_path / "s"
    r = run_json(capsys, "founder", str(doc), "--store", str(store))
    doc.unlink()
    assert replay(Store(store), r["run_id"])["reproduced"]


def test_plain_directory_replay_checks_content_digest(tmp_path, capsys):
    d = make_repo(tmp_path / "plain", GOOD_REPO, commit=False)
    store = tmp_path / "s"
    r = run_json(capsys, "dx", str(d), "--store", str(store))
    assert r["target"]["snapshot"]["recoverable"] is False
    s = Store(store)
    with pytest.raises(ReplayError):
        replay(s, r["run_id"])
    assert replay(s, r["run_id"], source=str(d))["reproduced"]
    (d / "LICENSE").unlink()
    rp = replay(s, r["run_id"], source=str(d))
    assert rp["target_state"] == "differs" and not rp["reproduced"]


def test_execution_differences_are_expected_not_hidden(tmp_path, capsys):
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    store = tmp_path / "s"
    r = run_json(capsys, "production-readiness", str(repo), "--store", str(store), "--allow-exec")
    assert next(o for o in r["outcomes"] if o["criterion"] == "PR-01")["status"] == "verified"
    rp = replay(Store(store), r["run_id"])
    assert rp["reproduced"]
    assert [x["id"] for x in rp["expected_differences"]] == ["production-readiness/PR-01"]
    # Repeating execution on the same commit gives the same result.
    assert replay(Store(store), r["run_id"], allow_exec=True)["expected_differences"] == []


def test_time_dependent_checks_use_recorded_time(tmp_path, capsys):
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    from boundry_review.checks import CheckContext, git_recent_activity
    from boundry_review.targets import resolve
    t = resolve(str(repo), tmp_path / "c")
    assert git_recent_activity(t, {"days": 60}, CheckContext()).status == "implemented"
    later = CheckContext(as_of=CheckContext().as_of + 400 * 86400)
    assert git_recent_activity(t, {"days": 60}, later).status == "partial"


def test_legacy_v1_report_is_readable_not_replayable(tmp_path, capsys):
    store = tmp_path / "s"
    (store / "runs").mkdir(parents=True)
    legacy = json.loads((Path(__file__).parent / "fixtures" / "report_v1.json").read_text())
    (store / "runs" / f"{legacy['run_id']}.json").write_text(json.dumps(legacy))
    s = Store(store)
    runs = s.all()
    assert len(runs) == 1 and runs[0]["legacy"] and s.problems == []
    assert any(o["gap_reason"] for o in runs[0]["outcomes"] if o["class"] == "gap")
    assert main(["report", legacy["run_id"], "--store", str(store)]) == 0
    assert "Legacy run" in capsys.readouterr().out
    with pytest.raises(ReplayError):
        replay(s, legacy["run_id"])
    assert s.verify()["problems"] == []
