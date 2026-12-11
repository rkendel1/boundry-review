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


PREDICATES = {
    "has_dependencies": has_dependencies,
    "publicly_distributed": publicly_distributed,
    "is_deployed_service": is_deployed_service,
    "is_library": is_library,
    "has_persistent_data": has_persistent_data,
    "has_user_interface": has_user_interface,
    "has_ai_components": has_ai_components,
    "has_agent_tools": has_agent_tools,
}


def parse_context(items: list[str] | None) -> dict:
    """--context name=true|false -> {name: bool}. Raises ValueError on anything else."""
    out = {}
    for item in items or []:
        name, sep, val = item.partition("=")
        name, val = name.strip(), val.strip().lower()
        if not sep or name not in PREDICATES:
            raise ValueError(f"--context {item!r}: expected NAME=true|false with NAME one of {', '.join(PREDICATES)}")
        if val not in ("true", "false", "yes", "no"):
            raise ValueError(f"--context {item!r}: value must be true or false")
        out[name] = val in ("true", "yes")
    return out


class Resolver:
    """Evaluates each predicate at most once per run and records how it was settled."""

    def __init__(self, target, declared: dict | None = None):
        self.target = target
        self.declared = dict(declared or {})
        self.facts: dict[str, dict] = {}

    def fact(self, name: str) -> dict:
        if name in self.facts:
            return self.facts[name]
        det = PREDICATES[name](self.target)
        d = self.declared.get(name)
        rec = {"value": det.value, "basis": det.basis, "strength": det.strength, "evidence": det.evidence,
               "declared": d, "conflict": None}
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
