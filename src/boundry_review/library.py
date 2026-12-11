"""Load and validate the review library: the universal standard plus disciplines.

The library is data. The engine reads statuses, evidence caps, severities and
decision thresholds from the standard rather than hard-coding them, so a
different organization can supply its own library with --library.
"""

from __future__ import annotations

import hashlib
import re
import tomllib
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

from .checks import CHECKS


class LibraryError(Exception):
    """Raised when the library is malformed. Carries every problem found."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("invalid review library:\n  " + "\n  ".join(problems))


@dataclass(frozen=True)
class Criterion:
    id: str
    discipline: str
    title: str
    question: str
    dimension: str
    severity: str
    gate: bool
    pass_at: str
    targets: tuple[str, ...]
    evidence: str
    procedure: str
    recommendation: str
    document_is_subject: bool
    checks: tuple[dict, ...]
    scope: dict  # target kind -> "full" | "partial" | "external" (2.1+); unlisted kinds are "full"
    # --- Optional fields introduced with library 2.0. Absent in 1.x libraries,
    # where they keep their defaults and change nothing. ---
    capability: str | None = None       # capability this criterion is the authoritative owner of
    ref: str | None = None              # this is a lens on the owner criterion `ref`, evaluated once there
    lens: str = ""                      # what this discipline cares about in the referenced capability
    builds_on: tuple[str, ...] = ()     # traceability: criteria whose result this one depends on
    kind: str = "capability"            # "capability": does it exist? "outcome": does it achieve its effect?
    outcome_of: tuple[str, ...] = ()    # for outcome criteria: the capability criteria they measure
    applies_when: tuple[str, ...] = ()  # applicability predicates that must all hold
    applies_unless: tuple[str, ...] = ()  # applicability predicates any of which makes it not applicable
    status_labels: dict = field(default_factory=dict)  # criterion-specific words for statuses (display only)
    # --- Optional fields introduced with library 2.1. ---
    gate_status: str = "established"    # "provisional": a gate the standard's owner has not yet confirmed
    compound_review: str = ""           # recorded decision on a criterion lint flags as possibly compound

    def scope_for(self, kind: str) -> str:
        return self.scope.get(kind, "full")


@dataclass(frozen=True)
class Discipline:
    id: str
    version: str
    title: str
    question: str
    targets: tuple[str, ...]
    dimensions: tuple[str, ...]
    labels: dict
    criteria: tuple[Criterion, ...]
    sha256: str
    calibration: str
    applies_when: tuple[str, ...] = ()
    retired: tuple[dict, ...] = ()  # {id, replaced_by: [...], reason}


@dataclass(frozen=True)
class Standard:
    id: str
    version: str
    title: str
    principles: tuple[dict, ...]
    status_rank: dict          # ladder statuses -> rank
    statuses: tuple[str, ...]  # every status id, ladder and off-ladder
    evidence_caps: dict        # evidence kind -> max status
    evidence_locators: dict    # evidence kind -> "file" | "free"
    outside_target_kinds: frozenset  # evidence kinds that come from outside the target
    gap_reasons: tuple[str, ...]
    calibration: str
    calibration_note: str
    severity_rank: dict
    target_kinds: tuple[str, ...]
    minimum_coverage: float
    decision_order: tuple[str, ...]
    sha256: str
    raw: dict = field(repr=False, default_factory=dict)
    # [semantics] flags (library 2.0+); all off in 1.x so old runs replay unchanged.
    semantics: dict = field(default_factory=dict)
    # [[path_kinds]] (library 2.1+): (glob, evidence kind) overrides of the built-in file
    # classifier. Empty in older libraries, which therefore keep the classifier they ran with.
    path_kinds: tuple = ()

    def rule(self, name: str) -> bool:
        return bool(self.semantics.get(name, False))


@dataclass(frozen=True)
class Library:
    root: Path
    standard: Standard
    disciplines: dict  # id -> Discipline
    files: dict        # relative path -> bytes: exactly what was loaded
    digest: str        # sha256 over `files`; identifies this library version

    @property
    def calibration(self) -> str:
        """'calibrated' only if the standard and every discipline say so."""
        states = {self.standard.calibration} | {d.calibration for d in self.disciplines.values()}
        return "calibrated" if states == {"calibrated"} else "draft"

    def select(self, names: list[str]) -> list[Discipline]:
        if not names or names == ["all"]:
            return list(self.disciplines.values())
        unknown = [n for n in names if n not in self.disciplines]
        if unknown:
            raise KeyError(
                f"unknown discipline(s): {', '.join(unknown)}. "
                f"Known: {', '.join(self.disciplines)}"
            )
        return [self.disciplines[n] for n in names]

    def criterion(self, criterion_id: str) -> Criterion | None:
        for d in self.disciplines.values():
            for c in d.criteria:
                if c.id == criterion_id:
                    return c
        return None

    def owner(self, c: Criterion) -> Criterion:
        """The criterion that actually carries the evaluation (itself unless it is a reference)."""
        return self.criterion(c.ref) if c.ref else c

    def retired(self, criterion_id: str) -> dict | None:
        for d in self.disciplines.values():
            for r in d.retired:
                if r["id"] == criterion_id:
                    return r | {"discipline": d.id}
        return None

    def lenses(self, owner_id: str) -> list[Criterion]:
        return [c for d in self.disciplines.values() for c in d.criteria if c.ref == owner_id]


DEFAULT_LIBRARY = "durable-representation"


def libraries_root() -> Path:
    return Path(str(resources.files("boundry_review") / "libraries"))


def _semver(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def available_libraries() -> list[tuple[str, str, Path]]:
    """Built-in libraries as (name, version, path), oldest first within each name."""
    out = []
    root = libraries_root()
    for name_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        for v in sorted((p for p in name_dir.iterdir() if (p / "standard.toml").is_file()), key=lambda p: _semver(p.name)):
            out.append((name_dir.name, v.name, v))
    return out


def library_path(spec: str | None = None) -> Path:
    """Resolve a library: a directory path, 'name@version', 'name' (latest), or None (default, latest)."""
    if spec and Path(spec).expanduser().is_dir():
        return Path(spec).expanduser()
    name, _, version = (spec or DEFAULT_LIBRARY).partition("@")
    matches = [(v, p) for n, v, p in available_libraries() if n == name and (not version or v == version)]
    if not matches:
        known = ", ".join(f"{n}@{v}" for n, v, _ in available_libraries())
        raise LibraryError([f"no library '{spec}'. Built-in: {known}"])
    return matches[-1][1]


def default_library_path() -> Path:
    return library_path(None)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_library(path: Path | None = None) -> Library:
    root = Path(path) if path else default_library_path()
    problems: list[str] = []

    std_path = root / "standard.toml"
    if not std_path.is_file():
        raise LibraryError([f"{std_path}: standard.toml not found"])
    std_bytes = std_path.read_bytes()
    loaded = {"standard.toml": std_bytes}
    standard = _load_standard(tomllib.loads(std_bytes.decode()), _sha(std_bytes), problems)

    disciplines: dict[str, Discipline] = {}
    seen_criteria: dict[str, str] = {}
    files = sorted((root / "disciplines").glob("*.toml"))
    if not files:
        problems.append(f"{root / 'disciplines'}: no discipline files")
    for f in files:
        data = f.read_bytes()
        loaded[f"disciplines/{f.name}"] = data
        try:
            parsed = tomllib.loads(data.decode())
        except tomllib.TOMLDecodeError as e:
            problems.append(f"{f.name}: {e}")
            continue
        d = _load_discipline(parsed, _sha(data), standard, f.name, problems)
        if d is None:
            continue
        if d.id in disciplines:
            problems.append(f"{f.name}: duplicate discipline id '{d.id}'")
        for c in d.criteria:
            if c.id in seen_criteria:
                problems.append(f"{f.name}: criterion {c.id} also defined in {seen_criteria[c.id]}")
            seen_criteria[c.id] = f.name
        disciplines[d.id] = d

    _validate_references(disciplines, standard, problems)
    if problems:
        raise LibraryError(problems)
    h = hashlib.sha256()
    for name in sorted(loaded):
        h.update(f"{name}\0{_sha(loaded[name])}\n".encode())
    return Library(root=root, standard=standard, disciplines=disciplines, files=loaded, digest=h.hexdigest())


def _validate_references(disciplines: dict, std: Standard, problems: list[str]) -> None:
    from .applicability import ALL_PREDICATES as PREDICATES
    by_id = {c.id: c for d in disciplines.values() for c in d.criteria}
    capabilities: dict[str, str] = {}
    retired_ids = {r["id"]: d.id for d in disciplines.values() for r in d.retired}
    for d in disciplines.values():
        for p in d.applies_when:
            if p not in PREDICATES:
                problems.append(f"{d.id}: unknown applicability predicate '{p}'")
        for r in d.retired:
            if r["id"] in by_id:
                problems.append(f"{d.id}: retired id {r['id']} is still defined as a criterion")
            for new in r.get("replaced_by", []):
                if new not in by_id:
                    problems.append(f"{d.id}: retired {r['id']} replaced_by unknown criterion {new}")
        for c in d.criteria:
            where = f"{d.id}:{c.id}"
            if c.capability:
                if c.ref:
                    problems.append(f"{where}: a reference cannot also own a capability")
                if c.capability in capabilities:
                    problems.append(f"{where}: capability '{c.capability}' already owned by {capabilities[c.capability]}")
                capabilities[c.capability] = c.id
            if c.ref:
                owner = by_id.get(c.ref)
                if owner is None:
                    problems.append(f"{where}: ref to unknown criterion {c.ref}")
                elif owner.ref:
                    problems.append(f"{where}: ref to {c.ref}, which is itself a reference (refs must point at the owner)")
                elif c.targets and not set(c.targets) <= set(owner.targets):
                    problems.append(f"{where}: evaluates target kinds its owner {c.ref} does not")
                if c.checks:
                    problems.append(f"{where}: a reference has no checks of its own; the owner's are used")
            for other in (*c.builds_on, *c.outcome_of):
                if other not in by_id:
                    problems.append(f"{where}: references unknown criterion {other}")
            if c.kind not in ("capability", "outcome"):
                problems.append(f"{where}: kind must be 'capability' or 'outcome'")
            if c.kind == "outcome" and not c.ref and c.pass_at != "verified":
                problems.append(f"{where}: an outcome criterion must pass only at 'verified' (existence is not effect)")
            if c.outcome_of and c.kind != "outcome":
                problems.append(f"{where}: outcome_of is only meaningful on kind = 'outcome'")
            for p in (*c.applies_when, *c.applies_unless):
                if p not in PREDICATES:
                    problems.append(f"{where}: unknown applicability predicate '{p}'")
            if c.id in retired_ids:
                problems.append(f"{where}: id was retired in {retired_ids[c.id]}; retired ids are never reused")
    if (std.rule("applicability_unknown_is_gap") or any(
            c.applies_when or c.applies_unless for d in disciplines.values() for c in d.criteria)) \
            and "applicability_unknown" not in std.gap_reasons:
        problems.append("standard.toml: applicability rules need the gap reason 'applicability_unknown'")


def _load_standard(raw: dict, sha: str, problems: list[str]) -> Standard:
    s = raw.get("standard", {})
    for key in ("id", "version", "title"):
        if not s.get(key):
            problems.append(f"standard.toml: [standard].{key} is required")
    rank = {x["id"]: x["rank"] for x in raw.get("statuses", []) if "rank" in x}
    statuses = tuple(x["id"] for x in raw.get("statuses", []))
    for required in ("verified", "implemented", "unverified", "not_applicable"):
        if required not in statuses:
            problems.append(f"standard.toml: status '{required}' must be defined")
    caps, locators = {}, {}
    for ek in raw.get("evidence_kinds", []):
        if ek.get("max_status") not in rank:
            problems.append(f"standard.toml: evidence kind {ek.get('id')} has invalid max_status")
        caps[ek["id"]] = ek.get("max_status")
        locators[ek["id"]] = ek.get("locator", "free")
    sev = {x["id"]: x["rank"] for x in raw.get("severities", [])}
    gap_reasons = tuple(x["id"] for x in raw.get("gap_reasons", []))
    for required in ("not_examined", "inaccessible", "outside_target_scope", "insufficient_evidence", "verification_required"):
        if required not in gap_reasons:
            problems.append(f"standard.toml: gap reason '{required}' must be defined")
    calibration = s.get("calibration", "draft")
    if calibration not in ("draft", "calibrated"):
        problems.append("standard.toml: calibration must be 'draft' or 'calibrated'")
    dec = raw.get("decision", {})
    return Standard(
        id=s.get("id", ""),
        version=s.get("version", ""),
        title=s.get("title", ""),
        principles=tuple(raw.get("principles", [])),
        status_rank=rank,
        statuses=statuses,
        evidence_caps=caps,
        evidence_locators=locators,
        outside_target_kinds=frozenset(e["id"] for e in raw.get("evidence_kinds", []) if e.get("outside_target")),
        gap_reasons=gap_reasons,
        calibration=calibration,
        calibration_note=s.get("calibration_note", ""),
        severity_rank=sev,
        target_kinds=tuple(x["id"] for x in raw.get("target_kinds", [])),
        minimum_coverage=float(dec.get("minimum_coverage", 0.7)),
        decision_order=tuple(dec.get("order", ["blocked", "undetermined", "conditional", "ready"])),
        sha256=sha,
        raw=raw,
        semantics=dict(raw.get("semantics", {})),
        path_kinds=_path_kinds(raw, caps, problems),
    )


def _path_kinds(raw: dict, caps: dict, problems: list[str]) -> tuple:
    out = []
    for pk in raw.get("path_kinds", []):
        glob, kind = pk.get("glob"), pk.get("kind")
        if not glob or kind not in caps:
            problems.append(f"standard.toml: path_kinds entry {pk!r} needs a glob and a known evidence kind")
            continue
        out.append((glob, kind))
    return tuple(out)


def _load_discipline(raw: dict, sha: str, std: Standard, fname: str, problems: list[str]) -> Discipline | None:
    d = raw.get("discipline")
    if not d:
        problems.append(f"{fname}: missing [discipline] table")
        return None
    did = d.get("id", "")
    for key in ("id", "version", "title", "question"):
        if not d.get(key):
            problems.append(f"{fname}: [discipline].{key} is required")
    targets = tuple(d.get("targets", []))
    for t in targets:
        if t not in std.target_kinds:
            problems.append(f"{fname}: unknown target kind '{t}'")
    dims = tuple(d.get("dimensions", []))
    criteria = []
    for c in raw.get("criteria", []):
        cid = c.get("id", "?")
        where = f"{fname}:{cid}"
        required = ("id", "dimension", "severity", "lens") if c.get("ref") else \
            ("id", "title", "question", "dimension", "severity", "evidence", "procedure")
        for key in required:
            if not c.get(key):
                problems.append(f"{where}: '{key}' is required")
        if c.get("dimension") not in dims:
            problems.append(f"{where}: dimension '{c.get('dimension')}' not declared by discipline")
        if c.get("severity") not in std.severity_rank:
            problems.append(f"{where}: unknown severity '{c.get('severity')}'")
        pass_at = c.get("pass_at", "implemented")
        if pass_at not in std.status_rank:
            problems.append(f"{where}: pass_at '{pass_at}' is not a ladder status")
        ctargets = tuple(c.get("targets", targets))
        for t in ctargets:
            if t not in targets:
                problems.append(f"{where}: target '{t}' not supported by discipline")
        scope = dict(c.get("scope", {}))
        for kind, val in scope.items():
            if kind not in ctargets:
                problems.append(f"{where}: scope given for '{kind}', which the criterion does not evaluate")
            if val not in ("full", "partial", "external"):
                problems.append(f"{where}: scope for '{kind}' must be 'full', 'partial' or 'external'")
        for chk in c.get("checks", []):
            spec = CHECKS.get(chk.get("type"))
            if spec is None:
                problems.append(f"{where}: unknown check type '{chk.get('type')}'")
                continue
            for k in ("found", "absent"):
                if k in chk and chk[k] not in std.statuses:
                    problems.append(f"{where}: check {chk['type']} {k}='{chk[k]}' is not a status")
            problems.extend(f"{where}: {p}" for p in spec.validate(chk))
        criteria.append(Criterion(
            id=cid,
            discipline=did,
            title=c.get("title", ""),
            question=c.get("question", ""),
            dimension=c.get("dimension", ""),
            severity=c.get("severity", ""),
            gate=bool(c.get("gate", False)),
            pass_at=pass_at,
            targets=ctargets,
            evidence=c.get("evidence", ""),
            procedure=c.get("procedure", ""),
            recommendation=c.get("recommendation", ""),
            document_is_subject=bool(c.get("document_is_subject", False)),
            checks=tuple(c.get("checks", [])),
            scope=scope,
            capability=c.get("capability"),
            ref=c.get("ref"),
            lens=c.get("lens", ""),
            builds_on=tuple(c.get("builds_on", [])),
            kind=c.get("kind", "capability"),
            outcome_of=tuple(c.get("outcome_of", [])),
            applies_when=tuple(c.get("applies_when", [])),
            applies_unless=tuple(c.get("applies_unless", [])),
            status_labels=dict(c.get("status_labels", {})),
            gate_status=c.get("gate_status", "established"),
            compound_review=c.get("compound_review", ""),
        ))
        if c.get("gate_status", "established") not in ("established", "provisional"):
            problems.append(f"{where}: gate_status must be 'established' or 'provisional'")
        if "gate_status" in c and not c.get("gate"):
            problems.append(f"{where}: gate_status is only meaningful on a gate")
        for st in c.get("status_labels", {}):
            if st not in std.statuses:
                problems.append(f"{where}: status_labels names unknown status '{st}'")
    if not criteria:
        problems.append(f"{fname}: discipline has no criteria")
    return Discipline(
        id=did,
        version=d.get("version", ""),
        title=d.get("title", ""),
        question=d.get("question", ""),
        targets=targets,
        dimensions=dims,
        labels=dict(d.get("labels", {})),
        criteria=tuple(criteria),
        sha256=sha,
        calibration=d.get("calibration", "draft"),
        applies_when=tuple(d.get("applies_when", [])),
        retired=tuple({"id": r.get("id"), "replaced_by": list(r.get("replaced_by", [])), "reason": r.get("reason", "")}
                      for r in raw.get("retired", [])),
    )
