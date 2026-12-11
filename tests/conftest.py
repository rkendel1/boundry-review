import json
import subprocess
from pathlib import Path

import pytest

from boundry_review.library import library_path, load_library
from boundry_review.targets import resolve

# Engine-mechanics tests are pinned to library 1.1.0: they must keep passing
# unchanged as later libraries are added (backward compatibility).
V11 = "durable-representation@1.1.0"
V2 = "durable-representation@2.0.0"


def make_repo(root: Path, files: dict[str, str], commit: bool = True) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for name, body in files.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
    if commit:
        env = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(root), *env, "commit", "-qm", "init"], check=True)
    return root


@pytest.fixture
def lib():
    return load_library(library_path(V11))


@pytest.fixture
def lib2():
    return load_library(library_path(V2))


@pytest.fixture
def repo(tmp_path):
    def _make(files, commit=True):
        root = make_repo(tmp_path / "repo", files, commit)
        return resolve(str(root), tmp_path / "cache")
    return _make


@pytest.fixture
def write_assessment(tmp_path):
    def _write(outcomes, fingerprint=None, name="a.json", assessor="test-agent"):
        data = {"schema": "boundry-review/assessment@1", "assessor": {"id": assessor, "kind": "agent"},
                "target": {"fingerprint": fingerprint}, "outcomes": outcomes}
        p = tmp_path / name
        p.write_text(json.dumps(data))
        return p
    return _write


GOOD_REPO = {
    "README.md": "# Thing\n\nInstall: pip install thing\n\nThe service exposes /healthz.\n",
    "LICENSE": "MIT\n",
    "src/app.py": "import os\nPORT = os.environ.get('PORT')\n\n@route('/healthz')\ndef healthz():\n    return 'ok'\n",
    "tests/test_app.py": "def test_ok():\n    assert 1 + 1 == 2\n",
    ".github/workflows/ci.yml": "on: push\njobs: {}\n",
    "pyproject.toml": "[project]\nname='thing'\nversion='0'\ndependencies=[]\n",
}
