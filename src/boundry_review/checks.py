"""Deterministic checks.

A check is a known procedure that produces a status with evidence, without any
model. Criteria reference checks by type in the library. Every check is honest
about its limits: when it cannot conclude, it returns 'unverified' rather than
a guess, and absence-based conclusions carry reduced confidence.

A check returns a CheckResult. Evidence items use the same shape as assessor
evidence: {kind, locator, excerpt?, note?}, with kind taken from the file's
classification, so the standard's evidence caps apply to checks too.
"""

from __future__ import annotations

import json
import platform
import re
import shutil
import sys
import subprocess
import time
from dataclasses import dataclass, field
from typing import Callable

EVIDENCE_LIMIT = 10  # evidence items recorded per check


@dataclass
class CheckResult:
    status: str
    summary: str
    confidence: str = "medium"
    evidence: list[dict] = field(default_factory=list)
    # When status is 'unverified': why. One of the standard's gap reasons.
    gap_reason: str | None = None


@dataclass
class CheckContext:
    allow_exec: bool = False
    exec_timeout: int = 900
    # Reference time for time-dependent checks. A replay passes the original
    # run's time so the same evidence yields the same result later.
    as_of: float = field(default_factory=time.time)


@dataclass(frozen=True)
class CheckSpec:
    run: Callable
    params: tuple[str, ...] = ()
    required: tuple[str, ...] = ()

    def validate(self, chk: dict) -> list[str]:
        allowed = set(self.params) | {"type", "found", "absent", "confidence", "document_is_subject"}
        probs = [f"check {chk['type']}: unknown parameter '{k}'" for k in chk if k not in allowed]
        probs += [f"check {chk['type']}: '{k}' is required" for k in self.required if k not in chk]
        if "pattern" in chk:
            try:
                re.compile(chk["pattern"])
            except re.error as e:
                probs.append(f"check {chk['type']}: bad pattern: {e}")
        return probs


def _select(target, chk) -> list[str]:
    globs = chk.get("globs")
    kinds = chk.get("kinds")
    from .targets import match
    out = []
    for f in target.files:
        if globs and not any(match(f, g) for g in globs):
            continue
        if kinds and target.kind_of(f) not in kinds:
            continue
        out.append(f)
    return out


def _file_ev(target, path, excerpt=None, note=None) -> dict:
    ev = {"kind": target.kind_of(path), "locator": path}
    digest = target.file_sha256(path)
    if digest:
        ev["sha256"] = digest
    if excerpt:
        ev["excerpt"] = excerpt
    if note:
        ev["note"] = note
    return ev


# ---------------------------------------------------------------------------


def path_exists(target, chk, ctx) -> CheckResult:
    hits = _select(target, chk)
    desc = ", ".join(chk.get("globs") or chk.get("kinds") or [])
    conf = chk.get("confidence", "medium")
    if hits:
        return CheckResult(
            status=chk.get("found", "implemented"),
            summary=f"{len(hits)} file(s) matching {desc}",
            confidence=conf,
            evidence=[_file_ev(target, h) for h in hits[:EVIDENCE_LIMIT]],
        )
    return CheckResult(
        gap_reason="insufficient_evidence",
        status=chk.get("absent", "missing"),
        summary=f"no tracked files matching {desc}",
        confidence=conf,
        evidence=[{"kind": "source", "locator": ".", "note": f"searched {len(target.files)} tracked files for {desc}; none found"}]
        if chk.get("absent", "missing") != "unverified" else [],
    )


def content_match(target, chk, ctx) -> CheckResult:
    rx = re.compile(chk["pattern"])
    hits = []
    for f in _select(target, chk):
        text = target.read(f)
        if text is None:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if rx.search(line):
                hits.append((f, i, line.strip()[:200]))
                break
        if len(hits) >= EVIDENCE_LIMIT:
            break
    conf = chk.get("confidence", "medium")
    if hits:
        return CheckResult(
            status=chk.get("found", "implemented"),
            summary=f"pattern found in {len(hits)}{'+' if len(hits) >= EVIDENCE_LIMIT else ''} file(s)",
            confidence=conf,
            evidence=[_file_ev(target, f"{f}", excerpt=line, note=f"line {i}") | {"locator": f"{f}:{i}"} for f, i, line in hits],
        )
    absent = chk.get("absent", "unverified")
    # An absence the library treats as a conclusion records what was searched, as path_exists
    # does. No library before 2.2.0 uses content_match with a concluding 'absent'.
    searched = len(_select(target, chk))
    evidence = [] if absent == "unverified" else [
        {"kind": "source", "locator": ".",
         "note": f"searched {searched} tracked file(s) matching {', '.join(chk.get('globs') or chk.get('kinds') or [])} "
                 f"for /{chk['pattern']}/; no line matched"}]
    return CheckResult(status=absent, summary="pattern not found", confidence="low", evidence=evidence,
                       gap_reason="insufficient_evidence")


SECRET_PATTERNS = [
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{40,}\b")),
    ("Slack token", re.compile(r"\bxox[abpors]-[A-Za-z0-9-]{10,}\b")),
    ("Stripe live key", re.compile(r"\b[sr]k_live_[A-Za-z0-9]{20,}\b")),
    ("Anthropic key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b")),
    ("OpenAI key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9]{32,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
]
ENV_FILE = re.compile(r"(^|/)\.env(\.[\w-]+)?$")
ENV_SAFE = re.compile(r"\.(example|sample|template|dist|defaults?)$")


def secret_scan(target, chk, ctx) -> CheckResult:
    found = []
    for f in target.files:
        if ENV_FILE.search(f) and not ENV_SAFE.search(f):
            found.append({"kind": "config", "locator": f, "sha256": target.file_sha256(f),
                          "note": "environment file is tracked in source control"})
            continue
        text = target.read(f)
        if text is None:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            for label, rx in SECRET_PATTERNS:
                m = rx.search(line)
                if m:
                    s = m.group(0)
                    redacted = s[:6] + "…" + s[-2:] if len(s) > 10 else "…"
                    found.append({"kind": target.kind_of(f), "locator": f"{f}:{i}", "sha256": target.file_sha256(f),
                                  "note": f"possible {label} ({redacted})"})
                    break
        if len(found) >= EVIDENCE_LIMIT:
            break
    if found:
        return CheckResult("contradicted", f"{len(found)} possible secret(s) in tracked files", "high", found)
    return CheckResult(
        "implemented",
        f"no known secret patterns or tracked .env files in {len(target.files)} files (pattern scan of current tree only, not history)",
        "medium",
        [{"kind": "source", "locator": ".", "note": f"pattern scan of {len(target.files)} tracked files: no matches"}],
    )


LOCKS = {
    "package.json": ("package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "bun.lock"),
    "pyproject.toml": ("poetry.lock", "uv.lock", "pdm.lock", "Pipfile.lock", "requirements.lock"),
    "Pipfile": ("Pipfile.lock",),
    "Cargo.toml": ("Cargo.lock",),
    "go.mod": ("go.sum",),
    "Gemfile": ("Gemfile.lock",),
    "composer.json": ("composer.lock",),
}


def _declares_dependencies(name: str, text: str) -> bool:
    try:
        if name == "package.json":
            d = json.loads(text)
            return bool(d.get("dependencies") or d.get("devDependencies"))
        if name == "pyproject.toml":
            import tomllib
            d = tomllib.loads(text)
            deps = list(d.get("project", {}).get("dependencies", []))
            deps += [k for k in d.get("tool", {}).get("poetry", {}).get("dependencies", {}) if k != "python"]
            return bool(deps)
        if name == "go.mod":
            return "require" in text
        if name == "Cargo.toml":
            return bool(re.search(r"^\[(dev-)?dependencies\]\s*\n\s*\w", text, re.M))
    except (ValueError, Exception):  # malformed manifest: assume it declares deps
        return True
    return True


def dependency_lock(target, chk, ctx) -> CheckResult:
    files = set(target.files)
    locked, unlocked, nodeps = [], [], []
    for f in sorted(files):
        name = f.rsplit("/", 1)[-1]
        if name not in LOCKS:
            continue
        d = f[: -len(name)]
        text = target.read(f) or ""
        if not _declares_dependencies(name, text):
            nodeps.append(f)
            continue
        locks = [d + lk for lk in LOCKS[name] if d + lk in files]
        if not locks and name == "pyproject.toml":
            locks = [p for p in files if p.startswith(d) and re.search(r"requirements[^/]*\.(txt|lock)$", p)]
        (locked if locks else unlocked).append((f, locks))
    if unlocked:
        ev = [_file_ev(target, f, note="declares dependencies; no lockfile beside it") for f, _ in unlocked]
        status = "partial" if locked else "missing"
        return CheckResult(status, f"{len(unlocked)} manifest(s) without a lockfile", "high", ev[:EVIDENCE_LIMIT])
    if locked:
        ev = [_file_ev(target, lk[0], note=f"lockfile for {f}") for f, lk in locked]
        return CheckResult("implemented", f"{len(locked)} manifest(s), all locked", "high", ev[:EVIDENCE_LIMIT])
    if nodeps:
        ev = [_file_ev(target, f, note="manifest declares no third-party dependencies") for f in nodeps]
        return CheckResult("implemented", "no third-party dependencies declared; nothing to lock", "high", ev[:EVIDENCE_LIMIT])
    return CheckResult("unverified", "no recognised dependency manifest", "low", gap_reason="insufficient_evidence")


def _test_command(target) -> tuple[list[str], str] | None:
    files = set(target.files)
    if "package.json" in files:
        try:
            pkg = json.loads(target.read("package.json") or "{}")
        except ValueError:
            pkg = {}
        script = pkg.get("scripts", {}).get("test", "")
        if script and "no test specified" not in script:
            if not (target.root / "node_modules").is_dir():
                return None if not shutil.which("npm") else (["npm", "test"], "npm (dependencies not installed)")
            return (["npm", "test"], "npm")
    if "go.mod" in files and shutil.which("go"):
        return (["go", "test", "./..."], "go")
    if "Cargo.toml" in files and shutil.which("cargo"):
        return (["cargo", "test", "--quiet"], "cargo")
    if any(target.kind_of(f) == "test" and f.endswith(".py") for f in files):
        import sys
        return ([sys.executable, "-m", "pytest", "-q"], "pytest")
    if "Makefile" in files and re.search(r"^test:", target.read("Makefile") or "", re.M) and shutil.which("make"):
        return (["make", "test"], "make")
    return None


def tests_run(target, chk, ctx) -> CheckResult:
    if target.kind != "repository":
        return CheckResult("unverified", "not a repository", "low", gap_reason="outside_target_scope")
    if not ctx.allow_exec:
        return CheckResult("unverified", "test execution not permitted (run with --allow-exec to execute the target's tests)",
                           "low", gap_reason="inaccessible")
    cmd = _test_command(target)
    if cmd is None:
        return CheckResult("unverified", "no runnable test command detected", "low", gap_reason="insufficient_evidence")
    argv, how = cmd
    if "not installed" in how:
        return CheckResult("unverified", "npm test is defined but node_modules is absent; install dependencies first",
                           "low", gap_reason="inaccessible")
    started = time.time()
    try:
        r = subprocess.run(argv, cwd=target.root, capture_output=True, text=True, timeout=ctx.exec_timeout)
    except subprocess.TimeoutExpired:
        return CheckResult("partial", f"`{' '.join(argv)}` timed out after {ctx.exec_timeout}s", "medium",
                           [{"kind": "execution", "locator": f"command: {' '.join(argv)}", "note": "timed out"}])
    except OSError as e:
        return CheckResult("unverified", f"could not run `{' '.join(argv)}`: {e}", "low", gap_reason="inaccessible")
    secs = round(time.time() - started, 1)
    tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-15:])
    ev = [{"kind": "execution", "locator": f"command: {' '.join(argv)}",
           "excerpt": tail, "note": f"exit {r.returncode} in {secs}s at {target.fingerprint.get('commit') or 'working tree'}",
           "environment": {"runner": how, "python": sys.version.split()[0], "platform": platform.platform()}}]
    if r.returncode == 0:
        return CheckResult("verified", f"`{' '.join(argv)}` passed in {secs}s", "high", ev)
    if how == "pytest" and r.returncode == 5:
        return CheckResult("missing", "pytest collected no tests", "medium", ev)
    return CheckResult("partial", f"`{' '.join(argv)}` failed (exit {r.returncode})", "high", ev)


def git_recent_activity(target, chk, ctx) -> CheckResult:
    days = int(chk.get("days", 60))
    out = target.git("log", "-1", "--format=%H %ct")
    if not out:
        return CheckResult("unverified", "no git history available", "low", gap_reason="inaccessible")
    commit, ts = out.split()
    age = (ctx.as_of - int(ts)) / 86400
    ev = [{"kind": "source", "locator": f"git:{commit}", "note": f"last commit {age:.0f} days ago"}]
    if age <= days:
        return CheckResult(chk.get("found", "implemented"), f"last commit {age:.0f} days ago (threshold {days})", "high", ev)
    return CheckResult(chk.get("absent", "partial"), f"no commits in {age:.0f} days (threshold {days})", "high", ev)


def git_contributors(target, chk, ctx) -> CheckResult:
    minimum = int(chk.get("minimum", 2))
    out = target.git("shortlog", "-sne", "HEAD")
    if out is None:
        return CheckResult("unverified", "no git history available", "low", gap_reason="inaccessible")
    people = [l.strip() for l in out.splitlines() if l.strip()]
    if (target.git("rev-parse", "--is-shallow-repository") or "").strip() == "true":
        return CheckResult("unverified", "shallow clone: contributor history incomplete", "low", gap_reason="inaccessible")
    ev = [{"kind": "source", "locator": "git:shortlog", "note": f"{len(people)} distinct author(s)"}]
    if len(people) >= minimum:
        return CheckResult(chk.get("found", "implemented"), f"{len(people)} authors", "medium", ev)
    return CheckResult(chk.get("absent", "partial"), f"{len(people)} author(s); minimum {minimum}", "medium", ev)


def git_tags(target, chk, ctx) -> CheckResult:
    out = target.git("tag", "--list")
    if out is None:
        return CheckResult("unverified", "no git history available", "low", gap_reason="inaccessible")
    tags = [t for t in out.split() if t]
    if tags:
        return CheckResult(chk.get("found", "implemented"), f"{len(tags)} tag(s)", "high",
                           [{"kind": "config", "locator": f"git:tag/{t}"} for t in tags[-EVIDENCE_LIMIT:]])
    return CheckResult(chk.get("absent", "unverified"), "no tags", "low", gap_reason="insufficient_evidence")


# --- Check types added with library 2.0. Released check types are immutable:
# changing what an existing type concludes would change the result of old runs
# on replay, so improved behavior ships as a new type. ---

_TEST_RUNNER = re.compile(
    r"\b(pytest|python3? -m (pytest|unittest)|tox|nox|(npm|yarn|pnpm|bun)( run)? test|go test|cargo (test|nextest)|"
    r"make (test|check)|mvn (test|verify)|gradlew? (test|check)|jest|vitest|mocha|rspec|phpunit|dotnet test|ctest|"
    r"bundle exec rake)\b")
_RUNS_SCRIPT = re.compile(r"(\./[\w./-]+\.sh|\bbash [\w./-]+|\bsh [\w./-]+|\bmake\b|\bjust\b|\btask\b)")


def ci_runs_tests(target, chk, ctx) -> CheckResult:
    """CI exists AND invokes a test runner. A CI file alone is not a tested change."""
    if target.kind != "repository":
        return CheckResult("unverified", "not a repository", "low", gap_reason="outside_target_scope")
    ci = [f for f in target.files if target.kind_of(f) == "ci"]
    if not ci:
        return CheckResult(chk.get("absent", "missing"), "no CI configuration in the repository", "medium")
    hits, scripts = [], []
    for f in ci:
        text = target.read(f) or ""
        m = _TEST_RUNNER.search(text)
        if m:
            line = text[: m.start()].count("\n") + 1
            excerpt = text.splitlines()[line - 1].strip()
            hits.append(_file_ev(target, f, excerpt=excerpt) | {"locator": f"{f}:{line}"})
        elif _RUNS_SCRIPT.search(text):
            scripts.append(f)
    if hits:
        return CheckResult(chk.get("found", "implemented"), f"CI invokes a test runner ({len(hits)} file(s))", "medium",
                           hits[:EVIDENCE_LIMIT])
    if scripts:
        return CheckResult("unverified", "CI calls scripts or make targets; whether they run tests needs inspection",
                           "low", [_file_ev(target, f, note="calls a script") for f in scripts[:EVIDENCE_LIMIT]],
                           gap_reason="insufficient_evidence")
    return CheckResult("partial", "CI exists but invokes no test runner", "medium",
                       [_file_ev(target, f, note="no test command found") for f in ci[:EVIDENCE_LIMIT]])


_PINNED = re.compile(r"===?\s*[\w.*+!-]+|--hash=|@\s*[0-9a-f]{40}\b")


def dependency_pinning(target, chk, ctx) -> CheckResult:
    """Like dependency_lock, but also reads requirements*.txt and checks that every entry is pinned."""
    if target.kind != "repository":
        return CheckResult("unverified", "not a repository", "low", gap_reason="outside_target_scope")
    from .applicability import requirement_lines
    files = set(target.files)
    pinned, unpinned, nodeps = [], [], []
    req_files = sorted(f for f in files if re.fullmatch(r"requirements[^/]*\.txt", f.rsplit("/", 1)[-1]))
    fully_pinned_reqs = set()
    for f in req_files:
        text = target.read(f) or ""
        lines = requirement_lines(text)
        if not lines:
            nodeps.append(f)
            continue
        loose = [l for l in lines if not _PINNED.search(l)]
        if loose:
            all_lines = text.splitlines()
            for l in loose[:EVIDENCE_LIMIT]:
                n = next((i for i, raw in enumerate(all_lines, 1) if raw.strip().startswith(l)), None)
                unpinned.append(_file_ev(target, f, excerpt=l, note="version not pinned")
                                | ({"locator": f"{f}:{n}"} if n else {}))
        else:
            fully_pinned_reqs.add(f)
            pinned.append(_file_ev(target, f, note=f"{len(lines)} requirement(s), all pinned"))
    for f in sorted(files):
        name = f.rsplit("/", 1)[-1]
        if name not in LOCKS:
            continue
        d = f[: -len(name)]
        if not _declares_dependencies(name, target.read(f) or ""):
            nodeps.append(f)
            continue
        locks = [d + lk for lk in LOCKS[name] if d + lk in files]
        if not locks and name == "pyproject.toml":
            locks = [p for p in fully_pinned_reqs if p.startswith(d)]
        if locks:
            pinned.append(_file_ev(target, locks[0], note=f"lockfile for {f}"))
        else:
            unpinned.append(_file_ev(target, f, note="declares dependencies; no lockfile or fully pinned requirements"))
    # requirements*.txt is a dependency manifest; the path classifier calls every .txt a document, and
    # changing the classifier would change evidence caps in recorded runs, so the check labels its own evidence.
    for ev in (*unpinned, *pinned, ):
        if re.fullmatch(r"requirements[^/]*\.txt", ev["locator"].split(":", 1)[0].rsplit("/", 1)[-1]):
            ev["kind"] = "config"
    if unpinned:
        status = "partial" if pinned else "missing"
        return CheckResult(status, f"{len(unpinned)} unpinned dependency declaration(s)", "high",
                           unpinned[:EVIDENCE_LIMIT] + pinned[:2])
    if pinned:
        return CheckResult("implemented", f"{len(pinned)} dependency set(s), all pinned or locked", "high",
                           pinned[:EVIDENCE_LIMIT])
    if nodeps:
        return CheckResult("implemented", "no third-party dependencies declared; nothing to pin", "high",
                           [_file_ev(target, f, note="declares no third-party dependencies") for f in nodeps[:EVIDENCE_LIMIT]])
    return CheckResult("unverified", "no recognised dependency manifest", "low", gap_reason="insufficient_evidence")


CHECKS: dict[str, CheckSpec] = {
    "path_exists": CheckSpec(path_exists, ("globs", "kinds")),
    "content_match": CheckSpec(content_match, ("globs", "kinds", "pattern"), ("pattern",)),
    "secret_scan": CheckSpec(secret_scan),
    "dependency_lock": CheckSpec(dependency_lock),
    "tests_run": CheckSpec(tests_run),
    "git_recent_activity": CheckSpec(git_recent_activity, ("days",)),
    "git_contributors": CheckSpec(git_contributors, ("minimum",)),
    "git_tags": CheckSpec(git_tags),
    "ci_runs_tests": CheckSpec(ci_runs_tests),
    "dependency_pinning": CheckSpec(dependency_pinning),
}


def run_check(target, chk: dict, ctx: CheckContext) -> CheckResult:
    return CHECKS[chk["type"]].run(target, chk, ctx)
