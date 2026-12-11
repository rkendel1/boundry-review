"""Applicability: does a criterion apply to this target at all?

A criterion or discipline may declare `applies_when = [...]` (every predicate
must hold) and `applies_unless = [...]` (any predicate holding makes it not
applicable). Predicates are deterministic functions of the target. Each returns
one of three values, with its basis and evidence:

  True / False  established. `strength` says how:
                  positive  direct evidence (a manifest, an import, a workflow)
                  absence   nothing of the kind was found in what was visible
  None          unknown: the target cannot settle it.

Applicable, not applicable and unknown are different conclusions:

  * not applicable  -> outcome class not_applicable, source 'applicability',
                       never counted against coverage;
  * unknown         -> a passing result is kept (the capability exists either
                       way); anything else becomes a gap with reason
                       'applicability_unknown'. Unknown is never a pass and
                       never a finding.

Not detecting something is not evidence that it is absent. From library 2.1
the standard sets `[semantics] undetected_is_unknown = true`: a predicate that
returned False only because nothing was found (strength 'absence') is then
treated as unknown. A discipline or criterion becomes not applicable only on
positive evidence (strength 'positive') or a reviewer declaration. Libraries
without the flag keep the 2.0 behaviour, so their runs replay unchanged.

Predicates are immutable once a library has used them: a new meaning is a new
predicate. `publicly_distributed` (2.0) is kept as it was; 2.1 uses the finer
`public_source`, `public_release`, `published_package`, `internal_only` and the
composites `publicly_available` and `distributes_artifacts`.

The reviewer may declare facts the target cannot show with
`--context name=true|false`. A declaration fills an unknown and overrides an
absence-based inference, but never positive evidence: when they conflict the
evidence is kept and the conflict is recorded. Assessors cannot change
applicability; they can challenge it (see assessment challenges), and a
challenge is reported, not applied.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .targets import match

EVIDENCE_LIMIT = 5


@dataclass
class Fact:
    value: bool | None
    basis: str
    strength: str | None = None  # positive | absence | declared | None
    evidence: list[dict] = field(default_factory=list)


def _ev(target, path: str, note: str) -> dict:
    ev = {"kind": target.kind_of(path), "locator": path, "note": note}
    digest = target.file_sha256(path)
    if digest:
        ev["sha256"] = digest
    return ev


def _grep(target, pattern: re.Pattern, kinds: tuple[str, ...] = ("source", "config")) -> list[tuple[str, str]]:
    """(path, matching line) for files of the given kinds whose text matches."""
    hits = []
    for f in target.files:
        if target.kind_of(f) not in kinds:
            continue
        text = target.read(f)
        if not text:
            continue
        m = pattern.search(text)
        if m:
            line = text[: m.start()].count("\n") + 1
            hits.append((f"{f}:{line}", m.group(0).strip()[:120]))
    return hits


def _repo_only(target) -> Fact | None:
    if target.kind != "repository":
        return Fact(None, f"cannot be established from a {target.kind} target; declare it with --context")
    return None


# ---------------------------------------------------------------------------

_REQ_LINE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
MANIFESTS = ("package.json", "pyproject.toml", "go.mod", "Cargo.toml", "Gemfile", "composer.json")


def requirement_lines(text: str) -> list[str]:
    out = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        if _REQ_LINE.match(line):
            out.append(line)
    return out


def has_dependencies(target) -> Fact:
    if (f := _repo_only(target)):
        return f
    from .checks import _declares_dependencies
    declaring, empty = [], []
    for f in target.files:
        name = f.rsplit("/", 1)[-1]
        if name in MANIFESTS:
            (declaring if _declares_dependencies(name, target.read(f) or "") else empty).append(f)
        elif re.fullmatch(r"requirements[^/]*\.txt", name):
            (declaring if requirement_lines(target.read(f) or "") else empty).append(f)
    if declaring:
        return Fact(True, f"{len(declaring)} manifest(s) declare third-party dependencies", "positive",
                    [_ev(target, f, "declares dependencies") for f in declaring[:EVIDENCE_LIMIT]])
    if empty:
        return Fact(False, "dependency manifest(s) declare no third-party dependencies", "positive",
                    [_ev(target, f, "declares no dependencies") for f in empty[:EVIDENCE_LIMIT]])
    return Fact(None, "no recognised dependency manifest; dependencies may be vendored or undeclared")


_PUBLISH = re.compile(r"(pypa/gh-action-pypi-publish|twine upload|npm publish|cargo publish|goreleaser|"
                      r"poetry publish|uv publish|gem push|docker push|softprops/action-gh-release)")


def publicly_distributed(target) -> Fact:
    if (f := _repo_only(target)):
        return f
    if "package.json" in target.files:
        try:
            if json.loads(target.read("package.json") or "{}").get("private") is True:
                return Fact(False, "package.json declares \"private\": true", "positive",
                            [_ev(target, "package.json", "private package")])
        except ValueError:
            pass
    hits = _grep(target, _PUBLISH, ("ci",))
    if hits:
        return Fact(True, "a CI workflow publishes releases", "positive",
                    [{"kind": "ci", "locator": loc, "excerpt": ex} for loc, ex in hits[:EVIDENCE_LIMIT]])
    return Fact(None, "whether this is offered to others is not visible in the target; declare publicly_distributed")


_SERVICE_FILES = ("Dockerfile", "*/Dockerfile", "Procfile", "fly.toml", "app.yaml", "render.yaml", "serverless.yml",
                  "vercel.json", "netlify.toml", "k8s/*", "helm/*", "charts/*", "docker-compose*.yml", "compose*.yaml")
_WEB = re.compile(r"^\s*(from\s+(flask|fastapi|django|starlette|aiohttp|sanic|bottle|tornado)\b|"
                  r"import\s+(flask|fastapi|django)\b)|require\(['\"](express|koa|fastify|hono)['\"]\)|"
                  r"from\s+['\"](express|koa|fastify|hono|next)['\"]|\"github.com/(gin-gonic/gin|labstack/echo)\"|"
                  r"^\s*use\s+(actix_web|axum)\b", re.M)


def is_deployed_service(target) -> Fact:
    if target.kind == "application":
        return Fact(True, "the target is a running application", "positive")
    if (f := _repo_only(target)):
        return f
    files = [f for f in target.files if any(match(f, g) for g in _SERVICE_FILES)]
    hits = _grep(target, _WEB, ("source",))
    if files or hits:
        ev = [_ev(target, f, "deployment definition") for f in files[:EVIDENCE_LIMIT]]
        ev += [{"kind": "source", "locator": loc, "excerpt": ex} for loc, ex in hits[:EVIDENCE_LIMIT]]
        return Fact(True, "deployment definitions or a server framework are present", "positive", ev)
    return Fact(None, "no deployment definition or server framework found; it may be a library, tool or batch job")


def is_library(target) -> Fact:
    svc = is_deployed_service(target)
    if svc.value is True:
        return Fact(False, "the target is a deployed service", "positive", svc.evidence)
    return Fact(None, "whether this is a library is not established; declare is_library")


_DATA = re.compile(r"^\s*(import|from)\s+(sqlite3|psycopg2?|sqlalchemy|pymongo|redis|mysql|asyncpg|peewee|"
                   r"tortoise|alembic|django\.db)\b|require\(['\"](pg|mysql2?|mongoose|redis|ioredis|sqlite3|knex|"
                   r"sequelize|typeorm|@prisma/client)['\"]\)|from\s+['\"](pg|mongoose|@prisma/client|typeorm|"
                   r"drizzle-orm|knex)['\"]|\"(gorm.io/gorm|database/sql)\"|^\s*use\s+(diesel|sqlx)\b", re.M)
_DATA_FILES = ("migrations/*", "*/migrations/*", "db/migrate/*", "alembic/*", "prisma/schema.prisma", "*.sql", "*/*.sql")


def has_persistent_data(target) -> Fact:
    if (f := _repo_only(target)):
        return f
    files = [f for f in target.files if any(match(f, g) for g in _DATA_FILES)]
    hits = _grep(target, _DATA, ("source",))
    if files or hits:
        ev = [_ev(target, f, "schema or migration") for f in files[:EVIDENCE_LIMIT]]
        ev += [{"kind": "source", "locator": loc, "excerpt": ex} for loc, ex in hits[:EVIDENCE_LIMIT]]
        return Fact(True, "a datastore client, schema or migrations are present", "positive", ev)
    return Fact(None, "no datastore client or schema found; data may be kept in files or an external service")


_UI_FILES = ("*.html", "*/*.html", "*.jsx", "*.tsx", "*.vue", "*.svelte", "templates/*", "*/templates/*")


def has_user_interface(target) -> Fact:
    if target.kind in ("website", "application"):
        return Fact(True, f"the target is a {target.kind}", "positive")
    if (f := _repo_only(target)):
        return f
    files = [f for f in target.files if any(match(f, g) for g in _UI_FILES) and target.kind_of(f) != "test"]
    if files:
        return Fact(True, "user interface files are present", "positive",
                    [_ev(target, f, "user interface") for f in files[:EVIDENCE_LIMIT]])
    return Fact(None, "no graphical or web interface files found (a command-line interface is not counted)")


_AI_SOURCE = re.compile(
    r"^\s*(import|from)\s+(anthropic|openai|langchain\w*|langgraph|llama_index|litellm|transformers|"
    r"google\.generativeai|google\.genai|vertexai|mistralai|cohere|ollama|groq|together|dspy|instructor)\b|"
    r"(require\(|from\s+)['\"](@anthropic-ai/sdk|openai|@google/generative-ai|@google/genai|ai|@ai-sdk/[\w-]+|"
    r"langchain|@langchain/[\w-]+|ollama|groq-sdk|cohere-ai)['\"]|"
    r"https?://(api\.openai\.com|api\.anthropic\.com|generativelanguage\.googleapis\.com)|"
    r"client\(\s*['\"]bedrock-runtime['\"]|https?://[^\s'\"]*/v1/chat/completions",
    re.M)
_AI_DEPS = re.compile(r"^\s*['\"]?(anthropic|openai|langchain[\w-]*|langgraph|llama[-_]index|litellm|transformers|"
                      r"google-generativeai|google-genai|mistralai|cohere|ollama|@anthropic-ai/sdk|@ai-sdk/[\w-]+|"
                      r"@google/generative-ai)['\"]?\s*([<>=~!:\[;,]|$)", re.M | re.I)
_AI_DOC = re.compile(r"\b(LLMs?|large language models?|GPT-?\d|Claude|Gemini|AI agents?|agentic|language model|"
                     r"generative AI|prompt(s|ing)?|RAG|embeddings?|fine-tun\w+)\b")


def has_ai_components(target) -> Fact:
    if target.kind == "document":
        text = target.read(target.fingerprint.get("path", "")) or ""
        m = _AI_DOC.search(text)
        if m:
            line = text[: m.start()].count("\n") + 1
            path = target.fingerprint["path"]
            return Fact(True, "the document describes AI or model components", "positive",
                        [{"kind": "document", "locator": f"{path}:{line}", "excerpt": m.group(0)}])
        return Fact(None, "the document does not mention AI components; declare has_ai_components if it has them")
    if (f := _repo_only(target)):
        return f
    hits = _grep(target, _AI_SOURCE, ("source",))
    for f in target.files:
        name = f.rsplit("/", 1)[-1]
        if name in ("package.json", "pyproject.toml") or re.fullmatch(r"requirements[^/]*\.txt", name):
            text = target.read(f) or ""
            if name == "package.json":
                try:
                    d = json.loads(text)
                    text = "\n".join(f'"{k}"' for k in {**d.get("dependencies", {}), **d.get("devDependencies", {})})
                except ValueError:
                    continue
            m = _AI_DEPS.search(text)
            if m:
                hits.append((f, m.group(0).strip()))
    if hits:
        return Fact(True, "model SDKs, model API endpoints or AI frameworks are used", "positive",
                    [{"kind": "source" if ":" in loc else "config", "locator": loc, "excerpt": ex}
                     for loc, ex in hits[:EVIDENCE_LIMIT]])
    n = sum(target.kind_of(f) in ("source", "config") for f in target.files)
    return Fact(False, f"no model SDK, model API endpoint or AI framework found in {n} source/config file(s)", "absence")


# Every pattern needs code context (a call, an assignment, a decorator at line start,
# an import, a quoted package name), so a file that merely names these things,
# like this one, does not match itself.
_TOOLS = re.compile(r"\btool_choice\s*=|[\"']tool_use[\"']|\btools\s*=\s*\[|\bfunction_call\s*=|\bfunctions\s*=\s*\[|"
                    r"^\s*@tool\b|\bAgentExecutor\(|\bcreate_react_agent\(|^\s*(from|import)\s+mcp\b|\bFastMCP\(|"
                    r"(from\s+|require\(\s*)['\"]@modelcontextprotocol/sdk|\.bind_tools\(", re.M)


def has_agent_tools(target) -> Fact:
    ai = has_ai_components(target)
    if target.kind != "repository":
        return Fact(None, f"cannot be established from a {target.kind} target; declare it with --context")
    hits = _grep(target, _TOOLS, ("source",))
    mcp = [h for h in hits if re.search(r"\bmcp\b|FastMCP|modelcontextprotocol", h[1])]
    if mcp or (hits and ai.value):
        return Fact(True, "models are given tools they can invoke (tool use, function calling or MCP)", "positive",
                    [{"kind": "source", "locator": loc, "excerpt": ex} for loc, ex in hits[:EVIDENCE_LIMIT]])
    if ai.value is False:
        return Fact(False, "no AI components, so no agent tools: " + ai.basis, ai.strength)
    return Fact(False, "AI components present, but no tool-use, function-calling or MCP definitions found", "absence")


# Delegation: work handed to another agent or model that acts on its own. Every
# pattern needs code context (an import of a multi-agent framework, a call, a
# keyword argument). Having tools is not delegating (the v0.3 AI-06 defect).
_DELEGATION_FRAMEWORKS = re.compile(r"^\s*(from|import)\s+(crewai|autogen|autogen_agentchat|langgraph_supervisor|"
                                    r"langgraph_swarm|swarm|a2a)\b|(require\(\s*|from\s+)['\"](@openai/agents|"
                                    r"@langchain/langgraph-supervisor|@a2a-js/sdk)['\"]", re.M)
_DELEGATION_CALLS = re.compile(r"\bhandoffs\s*=\s*\[|\bhandoff\(|\bcreate_supervisor\(|\bcreate_swarm\(|"
                               r"\btransfer_to_\w+\(|\bGroupChat\(|\bCrew\(|\.as_tool\(|\bdelegate_task\(|"
                               r"\bspawn_(sub)?agent\(", re.M)


def delegates_work(target) -> Fact:
    if (f := _repo_only(target)):
        return f
    frameworks = _grep(target, _DELEGATION_FRAMEWORKS, ("source",))
    calls = _grep(target, _DELEGATION_CALLS, ("source",))
    ai = has_ai_components(target)
    hits = frameworks + (calls if ai.value else [])
    if hits:
        return Fact(True, "work is delegated to other agents or models (multi-agent framework, hand-off or "
                          "supervisor construct)", "positive",
                    [{"kind": "source", "locator": loc, "excerpt": ex} for loc, ex in hits[:EVIDENCE_LIMIT]])
    return Fact(False, "no multi-agent framework, hand-off or supervisor construct found; delegation through "
                       "plain API calls to another model or agent is not detectable this way", "absence")


def has_source_code(target) -> Fact:
    if (f := _repo_only(target)):
        return f
    src = [f for f in target.files if target.kind_of(f) == "source"]
    if src:
        return Fact(True, f"{len(src)} source file(s) in the target", "positive",
                    [_ev(target, f, "source file") for f in src[:EVIDENCE_LIMIT]])
    n = len(target.files)
    return Fact(False, f"every one of the {n} file(s) in the target is a document, configuration, CI definition "
                       "or test; the complete file listing contains no source", "positive")


def public_source(target) -> Fact:
    if (f := _repo_only(target)):
        return f
    return Fact(None, "whether the source repository is publicly readable is not visible from its contents "
                      "(a license file or a README addressed to outside readers does not establish it); "
                      "declare public_source")


_RELEASE = re.compile(r"(softprops/action-gh-release|goreleaser|gh\s+release\s+create|actions/create-release|"
                      r"ncipollo/release-action)")
_PACKAGE = re.compile(r"(pypa/gh-action-pypi-publish|twine\s+upload|npm\s+publish|pnpm\s+publish|yarn\s+npm\s+publish|"
                      r"cargo\s+publish|poetry\s+publish|uv\s+publish|flit\s+publish|gem\s+push|"
                      r"changesets/action)")


def public_release(target) -> Fact:
    if (f := _repo_only(target)):
        return f
    hits = _grep(target, _RELEASE, ("ci", "config"))
    if hits:
        return Fact(True, "a release workflow publishes downloadable releases (whether they are public is "
                          "not established by the workflow alone, but releases are made for others to use)", "positive",
                    [{"kind": "ci", "locator": loc, "excerpt": ex} for loc, ex in hits[:EVIDENCE_LIMIT]])
    return Fact(False, "no release-publishing workflow found; releases may be made by hand", "absence")


def published_package(target) -> Fact:
    if (f := _repo_only(target)):
        return f
    if "package.json" in target.files:
        try:
            if json.loads(target.read("package.json") or "{}").get("private") is True:
                return Fact(False, "package.json declares \"private\": true, so it cannot be published to a "
                                   "registry", "positive", [_ev(target, "package.json", "private package")])
        except ValueError:
            pass
    hits = _grep(target, _PACKAGE, ("ci", "config"))
    if hits:
        return Fact(True, "a workflow publishes a package to a registry", "positive",
                    [{"kind": "ci", "locator": loc, "excerpt": ex} for loc, ex in hits[:EVIDENCE_LIMIT]])
    return Fact(False, "no package-publishing step found; packages may be published by hand", "absence")


def internal_only(target) -> Fact:
    return Fact(None, "whether distribution is restricted to an organization is not visible in the target; "
                      "declare internal_only")


# Composite predicates are evaluated through the resolver, so reviewer declarations
# and the absence semantics of the library apply to their parts.
def _any_of(name: str, parts: tuple[str, ...]):
    def resolve(resolver) -> Fact:
        internal = resolver.fact("internal_only")
        facts = {p: resolver.fact(p) for p in parts}
        yes = [p for p, f in facts.items() if f["value"] is True]
        if internal["value"] is True and not yes:
            return Fact(False, "declared internal only: " + internal["basis"], internal["strength"])
        if yes:
            basis = "; ".join(f"{p}: {facts[p]['basis']}" for p in yes)
            strength = "positive" if any(facts[p]["strength"] == "positive" for p in yes) else "declared"
            return Fact(True, basis, strength, [e for p in yes for e in facts[p]["evidence"]][:EVIDENCE_LIMIT])
        if all(f["value"] is False for f in facts.values()):
            weakest = "absence" if any(f["strength"] == "absence" for f in facts.values()) else \
                ("declared" if any(f["strength"] == "declared" for f in facts.values()) else "positive")
            return Fact(False, "none of " + ", ".join(parts) + " holds", weakest)
        open_ = [p for p, f in facts.items() if f["value"] is None]
        return Fact(None, f"{name} depends on {', '.join(open_)}, which the target cannot settle; declare "
                          f"{name}, its parts, or internal_only")
    return resolve


COMPOSITES = {
    "publicly_available": _any_of("publicly_available", ("public_source", "public_release", "published_package")),
    "distributes_artifacts": _any_of("distributes_artifacts", ("public_release", "published_package")),
}


PREDICATES = {
    "has_dependencies": has_dependencies,
    "publicly_distributed": publicly_distributed,
    "is_deployed_service": is_deployed_service,
    "is_library": is_library,
    "has_persistent_data": has_persistent_data,
    "has_user_interface": has_user_interface,
    "has_ai_components": has_ai_components,
    "has_agent_tools": has_agent_tools,
    # library 2.1
    "delegates_work": delegates_work,
    "has_source_code": has_source_code,
    "public_source": public_source,
    "public_release": public_release,
    "published_package": published_package,
    "internal_only": internal_only,
}

ALL_PREDICATES = (*PREDICATES, *COMPOSITES)


def parse_context(items: list[str] | None) -> dict:
    """--context name=true|false -> {name: bool}. Raises ValueError on anything else."""
    out = {}
    for item in items or []:
        name, sep, val = item.partition("=")
        name, val = name.strip(), val.strip().lower()
        if not sep or name not in ALL_PREDICATES:
            raise ValueError(f"--context {item!r}: expected NAME=true|false with NAME one of {', '.join(ALL_PREDICATES)}")
        if val not in ("true", "false", "yes", "no"):
            raise ValueError(f"--context {item!r}: value must be true or false")
        out[name] = val in ("true", "yes")
    return out


class Resolver:
    """Evaluates each predicate at most once per run and records how it was settled."""

    def __init__(self, target, declared: dict | None = None, *, undetected_is_unknown: bool = False):
        self.target = target
        self.declared = dict(declared or {})
        self.undetected_is_unknown = undetected_is_unknown
        self.facts: dict[str, dict] = {}

    def fact(self, name: str) -> dict:
        if name in self.facts:
            return self.facts[name]
        det = COMPOSITES[name](self) if name in COMPOSITES else PREDICATES[name](self.target)
        d = self.declared.get(name)
        rec = {"value": det.value, "basis": det.basis, "strength": det.strength, "evidence": det.evidence,
               "declared": d, "conflict": None}
        if self.undetected_is_unknown and det.strength == "absence" and det.value is not None:
            # Not found is not absent (library 2.1+). Keep what was searched, as the basis.
            rec |= {"value": None, "strength": "undetected",
                    "basis": f"not detected, which does not establish absence ({det.basis})"}
            det = Fact(None, rec["basis"], "undetected", det.evidence)
        if d is not None and det.value is None:
            rec |= {"value": d, "strength": "declared", "basis": f"declared by the reviewer ({det.basis})"}
        elif d is not None and d != det.value:
            if det.strength == "positive":
                rec["conflict"] = (f"reviewer declared {name}={str(d).lower()}, but the target shows "
                                   f"{str(det.value).lower()}: {det.basis}. The evidence is kept.")
            else:
                rec |= {"value": d, "strength": "declared",
                        "basis": f"declared by the reviewer; overrides an inference from absence ({det.basis})"}
        self.facts[name] = rec
        return rec

    def evaluate(self, applies_when, applies_unless) -> tuple[str, list[str]]:
        """Return ('applies' | 'not_applicable' | 'unknown', reasons)."""
        unknown, against = [], []
        for p in applies_when:
            v = self.fact(p)["value"]
            if v is False:
                against.append(f"{p} is false: {self.fact(p)['basis']}")
            elif v is None:
                unknown.append(f"{p} is unknown: {self.fact(p)['basis']}")
        for p in applies_unless:
            v = self.fact(p)["value"]
            if v is True:
                against.append(f"{p} is true: {self.fact(p)['basis']}")
            elif v is None:
                unknown.append(f"{p} is unknown: {self.fact(p)['basis']}")
        if against:
            return "not_applicable", against
        if unknown:
            return "unknown", unknown
        return "applies", []
