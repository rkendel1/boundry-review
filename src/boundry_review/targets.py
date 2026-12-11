"""Evidence adapters: turn a target reference into something checks can read.

Implemented adapters:
  repository  local directory, or github:owner/repo[@ref] (shallow clone into the store cache)
  document    a single local file

Other target kinds recognised by the standard (website, application, business,
organization) have no adapter yet. They are refused with an explicit message;
they are never approximated.
"""

from __future__ import annotations

import fnmatch
import hashlib
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path


class TargetError(Exception):
    pass


SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build",
             "target", ".next", ".tox", ".mypy_cache", ".pytest_cache", ".boundry-review", "vendor"}

DOC_EXT = {".md", ".markdown", ".rst", ".txt", ".adoc", ".org"}
CONFIG_EXT = {".toml", ".yaml", ".yml", ".json", ".ini", ".cfg", ".conf", ".env", ".lock", ".xml", ".tf", ".hcl"}
CONFIG_NAMES = {"Dockerfile", "Makefile", "Procfile", "justfile", "Jenkinsfile", "go.mod", "go.sum",
                "Gemfile", "Gemfile.lock", ".gitignore", ".dockerignore", ".editorconfig"}
CI_PATTERNS = (".github/workflows/*", ".gitlab-ci.yml", ".circleci/*", "Jenkinsfile",
               "azure-pipelines.yml", ".buildkite/*", "bitbucket-pipelines.yml", ".travis.yml",
               ".woodpecker.yml", ".drone.yml")
TEST_RE = re.compile(r"(^|/)(tests?|__tests__|spec|specs)/|(^|/)test_[^/]+\.py$|_test\.[a-z]+$|\.(test|spec)\.[a-z]+$")


def classify(path: str) -> str:
    """Classify a tracked file into an evidence kind. Deterministic, path-based."""
    name = path.rsplit("/", 1)[-1]
    ext = os.path.splitext(name)[1].lower()
    if any(fnmatch.fnmatch(path, p) for p in CI_PATTERNS):
        return "ci"
    if TEST_RE.search(path):
        return "test"
    if ext in DOC_EXT or path.startswith("docs/") or name.upper().startswith(("LICENSE", "LICENCE", "COPYING")):
        return "document"
    if ext in CONFIG_EXT or name in CONFIG_NAMES or name.startswith((".env", "Dockerfile")):
        return "config"
    return "source"


def match(path: str, pattern: str) -> bool:
    """Glob match. Patterns without '/' match the basename; '*' crosses directories."""
    if "/" not in pattern:
        return fnmatch.fnmatch(path.rsplit("/", 1)[-1], pattern)
    return fnmatch.fnmatch(path, pattern)


@dataclass
class Target:
    kind: str
    ref: str            # what the user asked for, normalised
    key: str            # stable identity used to link history
    root: Path
    fingerprint: dict
    _files: list[str] | None = field(default=None, repr=False)
    _text: dict = field(default_factory=dict, repr=False)

    # -- file access -------------------------------------------------------

    @property
    def files(self) -> list[str]:
        if self._files is None:
            self._files = self._list_files()
        return self._files

    def _list_files(self) -> list[str]:
        if self.kind == "document":
            return [self.fingerprint["path"]]
        if self.fingerprint.get("type") == "git":
            out = _git(self.root, "ls-files", "-z")
            if out is not None:
                return sorted(p for p in out.split("\0") if p and (self.root / p).is_file())
        found = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for fn in filenames:
                found.append(os.path.relpath(os.path.join(dirpath, fn), self.root).replace(os.sep, "/"))
        return sorted(found)

    def kind_of(self, path: str) -> str:
        return "document" if self.kind == "document" else classify(path)

    def read(self, path: str, limit: int = 2_000_000) -> str | None:
        if path not in self._text:
            p = self.root / path
            try:
                if p.stat().st_size > limit:
                    self._text[path] = None
                else:
                    data = p.read_bytes()
                    self._text[path] = None if b"\0" in data[:8192] else data.decode("utf-8", "replace")
            except OSError:
                self._text[path] = None
        return self._text[path]

    def has_file(self, path: str) -> bool:
        return path in set(self.files)

    def git(self, *args: str) -> str | None:
        if self.fingerprint.get("type") != "git":
            return None
        return _git(self.root, *args)

    def describe(self) -> dict:
        return {"kind": self.kind, "ref": self.ref, "key": self.key, "fingerprint": self.fingerprint}


def _git(root: Path, *args: str) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def _git_fingerprint(root: Path) -> dict | None:
    top = _git(root, "rev-parse", "--show-toplevel")
    if top is None or Path(top.strip()).resolve() != root.resolve():
        return None
    commit = _git(root, "rev-parse", "HEAD")
    status = _git(root, "status", "--porcelain")
    return {
        "type": "git",
        "commit": commit.strip() if commit else None,
        "dirty": bool(status and status.strip()),
    }


GITHUB_RE = re.compile(r"^(?:github:|https?://github\.com/)([\w.-]+)/([\w.-]+?)(?:\.git)?/?(?:@([\w./-]+))?$")


def key_for(spec: str) -> str:
    """History key for a target reference, without fetching anything."""
    m = GITHUB_RE.match(spec)
    if m:
        return f"github:{m.group(1)}/{m.group(2)}".lower()
    p = Path(spec).expanduser()
    return f"path:{p.resolve()}" if p.exists() else spec


def resolve(spec: str, cache_dir: Path) -> Target:
    m = GITHUB_RE.match(spec)
    if m:
        return _github(m.group(1), m.group(2), m.group(3), cache_dir)
    if re.match(r"^https?://", spec):
        raise TargetError(
            f"'{spec}' is a website/application target. No evidence adapter for that kind exists in "
            "this version, so it cannot be evaluated. Review its source repository or a document instead."
        )
    p = Path(spec).expanduser()
    if p.is_dir():
        root = p.resolve()
        fp = _git_fingerprint(root) or {"type": "directory", "commit": None, "dirty": None}
        return Target(kind="repository", ref=str(root), key=f"path:{root}", root=root, fingerprint=fp)
    if p.is_file():
        f = p.resolve()
        digest = hashlib.sha256(f.read_bytes()).hexdigest()
        return Target(kind="document", ref=str(f), key=f"path:{f}", root=f.parent,
                      fingerprint={"type": "sha256", "sha256": digest, "path": f.name})
    raise TargetError(f"target '{spec}' is not a directory, file, or github:owner/repo reference")


def _github(owner: str, repo: str, ref: str | None, cache_dir: Path) -> Target:
    dest = cache_dir / "github" / owner / repo
    url = f"https://github.com/{owner}/{repo}.git"
    if not (dest / ".git").is_dir():
        dest.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["git", "clone", "--quiet", "--depth", "200", url, str(dest)],
                           capture_output=True, text=True, timeout=600)
        if r.returncode != 0:
            raise TargetError(f"could not clone {url}: {r.stderr.strip()}")
        fetched = bool(ref)
    else:
        fetched = True
    if _git(dest, "rev-parse", "--verify", "--quiet", "HEAD") is None and not ref:
        raise TargetError(f"{url} has no commits; there is nothing to review")
    if fetched:
        if _git(dest, "fetch", "--quiet", "--depth", "200", "origin", ref or "HEAD") is None:
            raise TargetError(f"could not fetch {ref or 'default branch'} from {url}")
        if _git(dest, "checkout", "--quiet", "--detach", "FETCH_HEAD") is None:
            raise TargetError(f"could not check out {ref or 'default branch'} of {url}")
    fp = _git_fingerprint(dest) or {"type": "git", "commit": None, "dirty": None}
    fp["remote"] = url
    if ref:
        fp["ref"] = ref
    ref_s = f"github:{owner}/{repo}" + (f"@{ref}" if ref else "")
    return Target(kind="repository", ref=ref_s, key=f"github:{owner}/{repo}".lower(), root=dest, fingerprint=fp)
