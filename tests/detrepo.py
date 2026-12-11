"""Build a git repository with a deterministic commit id, so recorded runs can be replayed in tests."""

import os
import subprocess
from pathlib import Path

ENV = {"GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
       "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
       "GIT_AUTHOR_DATE": "2026-12-01T00:00:00+00:00", "GIT_COMMITTER_DATE": "2026-12-01T00:00:00+00:00"}


def deterministic_repo(dest: Path, source: Path) -> str:
    dest.mkdir(parents=True, exist_ok=True)
    for p in sorted(source.rglob("*")):
        if p.is_file():
            out = dest / p.relative_to(source)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(p.read_bytes())
    env = dict(os.environ, **ENV)
    subprocess.run(["git", "init", "-q", str(dest)], check=True, env=env)
    subprocess.run(["git", "-C", str(dest), "add", "-A"], check=True, env=env)
    subprocess.run(["git", "-C", str(dest), "-c", "commit.gpgsign=false", "commit", "-qm", "fixture"], check=True, env=env)
    return subprocess.run(["git", "-C", str(dest), "rev-parse", "HEAD"], check=True, env=env,
                          capture_output=True, text=True).stdout.strip()


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        sys.exit("usage: python tests/detrepo.py SOURCE_DIR DEST_DIR")
    print(deterministic_repo(Path(sys.argv[2]), Path(sys.argv[1])))
