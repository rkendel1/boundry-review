import json
import shutil
from pathlib import Path

import pytest

from boundry_review.cli import main
from boundry_review.library import LibraryError, library_path, load_library

from conftest import GOOD_REPO, V11, make_repo


def test_library_rejects_bad_criteria(tmp_path):
    lib = tmp_path / "lib"
    shutil.copytree(library_path("durable-representation@1.1.0"), lib)
    f = lib / "disciplines" / "dx.toml"
    f.write_text(f.read_text().replace('severity = "medium"', 'severity = "spicy"', 1)
                 .replace('type = "git_tags"', 'type = "vibes"'))
    with pytest.raises(LibraryError) as e:
        load_library(lib)
    text = "\n".join(e.value.problems)
    assert "unknown severity 'spicy'" in text and "unknown check type 'vibes'" in text


def test_new_discipline_needs_no_code(tmp_path, capsys):
    lib = tmp_path / "lib"
    shutil.copytree(library_path("durable-representation@1.1.0"), lib)
    (lib / "disciplines" / "cost.toml").write_text('''
[discipline]
id = "cost"
version = "0.1.0"
title = "Cost Review"
question = "What does it cost to build, operate and maintain?"
targets = ["repository"]
dimensions = ["run"]

[[criteria]]
id = "CO-01"
title = "Run cost per unit is known"
question = "Is cost per unit known?"
dimension = "run"
severity = "medium"
evidence = "Cost data."
procedure = "Find it."
''')
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    store = tmp_path / "store"
    code = main(["run", "cost", str(repo), "--library", str(lib), "--store", str(store), "--format", "json"])
    report = json.loads(capsys.readouterr().out)
    assert report["outcomes"][0]["criterion"] == "CO-01"
    assert code == 3  # undetermined: nothing evaluated


def test_run_history_compare(tmp_path, capsys):
    repo = make_repo(tmp_path / "r", {k: v for k, v in GOOD_REPO.items() if k != "LICENSE"})
    store = str(tmp_path / "store")
    # undetermined: the README gate exists but its quickstart has not been demonstrated
    # History/compare mechanics, pinned to 1.1.0 (where a missing license is a finding).
    assert main(["run", "dx", str(repo), "--store", store, "--library", V11]) == 3
    first = capsys.readouterr().out
    assert "DX-05" in first  # license missing

    (repo / "LICENSE").write_text("MIT\n")
    import subprocess
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@x.invalid", "commit", "-qm", "license"], check=True)
    main(["run", "dx", str(repo), "--store", store, "--library", V11])
    capsys.readouterr()

    assert main(["history", str(repo), "--store", store]) == 0
    hist = capsys.readouterr().out.strip().splitlines()
    assert len(hist) == 2

    assert main(["compare", "--target", str(repo), "--store", store, "--format", "json"]) == 0
    c = json.loads(capsys.readouterr().out)
    assert [x["id"] for x in c["resolved"]] == ["dx/DX-05"]

    runs = sorted((Path(store) / "runs").glob("*.json"))
    second = json.loads(runs[-1].read_text())
    assert second["previous_run"] == runs[0].stem
    assert second["target"]["fingerprint"]["commit"]

    assert main(["report", second["run_id"][:20], "--store", store]) == 0
    assert "Review:" in capsys.readouterr().out


def test_brief_and_skeleton_roundtrip(tmp_path, capsys):
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    store = str(tmp_path / "store")
    skel = tmp_path / "skel.json"
    assert main(["brief", "architecture", str(repo), "--store", store, "--skeleton", str(skel)]) == 0
    md = capsys.readouterr().out
    assert "AR-01" in md and "Response" in md
    data = json.loads(skel.read_text())
    assert len(data["outcomes"]) == 10  # 2.1.0: AR-02 split into AR-10 and AR-11
    # An untouched skeleton is valid input and changes nothing: all unverified.
    data["assessor"]["id"] = "nobody"
    skel.write_text(json.dumps(data))
    assert main(["run", "architecture", str(repo), "--store", store, "--assessment", str(skel), "--format", "json"]) == 3
    report = json.loads(capsys.readouterr().out)
    assert all(o["class"] == "gap" for o in report["outcomes"])


def test_unsupported_target_kind_is_explicit(tmp_path, capsys):
    assert main(["run", "cx", "https://example.com", "--store", str(tmp_path)]) == 64
    assert "No evidence adapter" in capsys.readouterr().err


def test_bad_assessment_is_refused(tmp_path, capsys):
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    bad = tmp_path / "bad.json"
    bad.write_text('{"outcomes": []}')
    assert main(["run", "dx", str(repo), "--store", str(tmp_path / "s"), "--assessment", str(bad)]) == 64
    assert "schema" in capsys.readouterr().err


def test_corrupt_history_is_reported_not_hidden(tmp_path, capsys):
    repo = make_repo(tmp_path / "r", GOOD_REPO)
    store = tmp_path / "store"
    main(["run", "dx", str(repo), "--store", str(store)])
    (store / "runs" / "20200101T000000000000Z-bad.json").write_text("{not json")
    capsys.readouterr()
    assert main(["history", "--store", str(store)]) == 0
    out = capsys.readouterr()
    assert "excluded from history" in out.err and "bad.json" in out.err
    assert len(out.out.strip().splitlines()) == 1
