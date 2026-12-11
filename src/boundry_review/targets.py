"""Evidence adapters: turn a target reference into something checks can read.

Implemented adapters:
  repository  local directory, or github:owner/repo[@ref] (shallow clone into the store cache)
  document    a single local file

Other target kinds recognised by the standard (website, application, business,
organization) have no adapter yet. They are refused with an explicit message;
they are never approximated.

Every target records:
  fingerprint  what was reviewed: commit (git), sha256 (document), and always a
               content digest over every file the review could see
  snapshot     whether that state can be recovered later, and if not, why
  scope        what was visible: file count, files that could not be read,
               shallow history, uninitialised submodules, links leaving the target
"""

from __future__ import annotations

import fnmatch
import hashlib
import os
import posixpath
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path


class TargetError(Exception):
    pass


SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build",
             "target", ".next", ".tox", ".mypy_cache", ".pytest_cache", ".boundry-review", "vendor"}
READ_LIMIT = 2_000_000

DOC_EXT = {".md", ".markdown", ".rst", ".txt", ".adoc", ".org"}
CONFIG_EXT = {".toml", ".yaml", ".yml", ".json", ".ini", ".cfg", ".conf", ".env", ".lock", ".xml", ".tf", ".hcl"}
CONFIG_NAMES = {"Dockerfile", "Makefile", "Procfile", "justfile", "Jenkinsfile", "go.mod", "go.sum",
                "Gemfile", "Gemfile.lock", ".gitignore", ".dockerignore", ".editorconfig"}
CI_PATTERNS = (".github/workflows/*", ".gitlab-ci.yml", ".circleci/*", "Jenkinsfile",
               "azure-pipelines.yml", ".buildkite/*", "bitbucket-pipelines.yml", ".travis.yml",
               ".woodpecker.yml", ".drone.yml")
TEST_RE = re.compile(r"(^|/)(tests?|__tests__|spec|specs)/|(^|/)test_[^/]+\.py$|_test\.[a-z]+$|\.(test|spec)\.[a-z]+$")


def classify(path: str) -> str:
    """Classify a file into an evidence kind. Deterministic, path-based."""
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


def normalize_path(path: str) -> str | None:
    """Normalise a target-relative path. None if it is absolute or escapes the target."""
    p = path.strip().replace("\\", "/")
    if not p or p.startswith("/") or re.match(r"^[A-Za-z]:/", p):
        return None
    p = posixpath.normpath(p)
    if p == ".." or p.startswith("../"):
        return None
    return p


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass
class Target:
    kind: str
    ref: str            # what the user asked for, normalised
    key: str            # stable identity used to link history
    root: Path
    fingerprint: dict
    exclude: tuple[str, ...] = ()   # reviewer-chosen globs left out of the review; recorded in scope
    # (glob, evidence kind) overrides from the library's [[path_kinds]], consulted before the
    # built-in classifier. Set by the engine for each run from the library in use, so the
    # classification that applies is the one of the library version the run was made with.
    path_kinds: tuple[tuple[str, str], ...] = ()
    _files: list[str] | None = field(default=None, repr=False)
    _excluded: int = field(default=0, repr=False)
    _fileset: frozenset | None = field(default=None, repr=False)
    _bytes: dict = field(default_factory=dict, repr=False)
    _scope: dict | None = field(default=None, repr=False)

    # -- file access -------------------------------------------------------

    @property
    def files(self) -> list[str]:
        if self._files is None:
            listed = self._list_files()
            self._files = [f for f in listed if not any(match(f, g) or f.startswith(g.rstrip("/*") + "/")
                                                        for g in self.exclude)]
            self._excluded = len(listed) - len(self._files)
            self._fileset = frozenset(self._files)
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
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for fn in filenames:
                found.append(os.path.relpath(os.path.join(dirpath, fn), self.root).replace(os.sep, "/"))
        return sorted(found)

    def kind_of(self, path: str) -> str:
        if self.kind == "document":
            return "document"
        for glob, kind in self.path_kinds:
            if match(path, glob):
                return kind
        return classify(path)

    def _inside(self, p: Path) -> bool:
        try:
            p.resolve().relative_to(self.root.resolve())
            return True
        except (ValueError, OSError):
            return False

    def read_bytes(self, path: str) -> bytes | None:
        """Raw content of a target file, or None if absent, too large, or a link leaving the target."""
        if path not in self._bytes:
            p = self.root / path
            data = None
            try:
                if self._inside(p) and p.is_file() and p.stat().st_size <= READ_LIMIT:
                    data = p.read_bytes()
            except OSError:
                data = None
            self._bytes[path] = data
        return self._bytes[path]

    def read(self, path: str) -> str | None:
        data = self.read_bytes(path)
        if data is None or b"\0" in data[:8192]:
            return None
        return data.decode("utf-8", "replace")

    def file_sha256(self, path: str) -> str | None:
        data = self.read_bytes(path)
        return sha256_bytes(data) if data is not None else None

    def has_file(self, path: str) -> bool:
        self.files
        return path in self._fileset

    def git(self, *args: str) -> str | None:
        if self.fingerprint.get("type") != "git":
            return None
        return _git(self.root, *args)

    # -- scope -------------------------------------------------------------

    @property
    def scope(self) -> dict:
        """What the review could and could not see. Computed once, recorded in the report."""
        if self._scope is None:
            unreadable, escaping = [], []
            for f in self.files:
                p = self.root / f
                if p.is_symlink() and not self._inside(p):
                    escaping.append(f)
                elif self.read_bytes(f) is None:
                    unreadable.append(f)
            s = {
                "files_visible": len(self.files),
                "files_unreadable": len(unreadable),
                "unreadable_examples": unreadable[:20],
                "links_leaving_target": escaping[:20],
                "file_listing": "git tracked files" if self.fingerprint.get("type") == "git"
                else ("single document" if self.kind == "document" else
                      f"directory walk excluding {', '.join(sorted(SKIP_DIRS))}"),
                "history": None,
                "uninitialised_submodules": [],
                "read_limit_bytes": READ_LIMIT,
                "excluded_by_reviewer": {"patterns": list(self.exclude), "files": self._excluded},
            }
            if self.fingerprint.get("type") == "git":
                shallow = (_git(self.root, "rev-parse", "--is-shallow-repository") or "").strip() == "true"
                s["history"] = "shallow (partial)" if shallow else "complete"
                sub = _git(self.root, "submodule", "status") or ""
                s["uninitialised_submodules"] = [l.split()[1] for l in sub.splitlines()
                                                 if l.startswith("-") and len(l.split()) > 1]
            self._scope = s
        return self._scope

    def content_digest(self) -> str:
        """sha256 over every visible file's path and content hash. Identifies the exact
        state reviewed, independent of git, so plain directories can be checked too."""
        h = hashlib.sha256()
        for f in self.files:
            fh = self.file_sha256(f) or "unreadable"
            h.update(f"{f}\0{fh}\n".encode())
        return h.hexdigest()

    def describe(self) -> dict:
        fp = dict(self.fingerprint)
        fp["content_digest"] = self.content_digest()
        return {"kind": self.kind, "ref": self.ref, "key": self.key, "fingerprint": fp,
                "snapshot": snapshot_status(self), "scope": self.scope}


def snapshot_status(t: Target) -> dict:
    """Can the reviewed state be recovered later?"""
    fp = t.fingerprint
    if t.kind == "document":
        return {"recoverable": True, "how": "document content is stored in the review store by hash"}
    if fp.get("type") == "git" and fp.get("commit") and not fp.get("dirty"):
        how = f"git commit {fp['commit']}" + (f" from {fp['remote']}" if fp.get("remote") else "")
        return {"recoverable": True, "how": how + "; cited files are also stored by hash"}
    if fp.get("type") == "git" and fp.get("dirty"):
        return {"recoverable": False,
                "how": "uncommitted changes: only the cited files (stored by hash) and the content digest survive"}
    return {"recoverable": False,
            "how": "not a git repository: only the cited files (stored by hash) and the content digest survive"}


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
    commit = _git(root, "rev-parse", "--verify", "--quiet", "HEAD")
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
        return Target(kind="document", ref=str(f), key=f"path:{f}", root=f.parent,
                      fingerprint={"type": "sha256", "sha256": sha256_bytes(f.read_bytes()), "path": f.name})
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


def materialize_commit(source: Path, commit: str) -> tuple[Path, tempfile.TemporaryDirectory]:
    """Check out `commit` from the git repository at `source` into a temporary
    directory, without modifying the source repository. The caller must keep the
    returned TemporaryDirectory alive while using the path."""
    tmp = tempfile.TemporaryDirectory(prefix="boundry-replay-")
    dest = Path(tmp.name) / "target"
    r = subprocess.run(["git", "clone", "--quiet", "--no-checkout", str(source), str(dest)],
                       capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        tmp.cleanup()
        raise TargetError(f"could not clone {source} for replay: {r.stderr.strip()}")
    if _git(dest, "checkout", "--quiet", "--detach", commit) is None:
        _git(dest, "fetch", "--quiet", "origin", commit)
        if _git(dest, "checkout", "--quiet", "--detach", commit) is None:
            tmp.cleanup()
            raise TargetError(f"commit {commit} is not available in {source}; "
                              "the reviewed state cannot be recovered from it")
    return dest, tmp
