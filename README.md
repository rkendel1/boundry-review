# Boundry Review

One evaluation engine. Multiple audit disciplines. Any target.

Boundry Review turns recurring review judgment into a versioned, executable
standard: *is this production-ready, would I fund it, can we operate it, would
a customer want it, is the architecture durable, is it secure?* Every review
applies the same rules about evidence, produces the same report shape, and is
recorded so it can be compared with the next one.

It does not depend on any AI model. **The library owns the criteria. Whoever
executes them does not.** Deterministic checks run inside the engine. Judgment
criteria are handed to any assessor (Claude, another model, a coding agent, a
person) through a brief, and their answers come back as JSON that the engine
verifies before accepting it.

## Quickstart

Requires Python 3.11+. No third-party dependencies.

```bash
pip install -e .
```

```bash
boundry-review disciplines
```

```bash
boundry-review run production-readiness ./some-repo
```

```bash
boundry-review run all github:owner/repo --allow-exec
```

`run` prints a Markdown report, records the full JSON report in the history
store, and exits `0` ready · `1` conditional · `2` blocked · `3` undetermined.

## How a review works

```
            library/standard.toml          library/disciplines/*.toml
            (universal rules)               (criteria, checks, gates)
                        \                     /
 target ──► evidence adapter ──► deterministic checks ──► engine ──► report (JSON + Markdown)
                                          │                  ▲            │
                                          ▼                  │            ▼
                                   brief (for any     assessment JSON   history store
                                   assessor)  ──────► (verified, capped)  (compare runs)
```

1. **Target → evidence adapter.** A directory or `github:owner/repo[@ref]`
   is a *repository*; a single file is a *document*. The target's commit or
   content hash is recorded. Website, application, business and organization
   targets are recognized by the standard but have no adapter yet. The engine
   says so and refuses; it does not guess.
2. **Deterministic checks** (`checks.py`) settle what can be settled without
   judgment: secret scanning, lockfiles, CI/test/license presence, health
   endpoints, git activity, and with `--allow-exec`, actually running the test
   suite.
3. **Brief.** `boundry-review brief <disciplines> <target> --skeleton out.json`
   writes the rules, each unsettled criterion with its procedure and required
   evidence, and a response skeleton. Give it to any assessor.
4. **Assessment.** The assessor's JSON (`schema/assessment.schema.json`) goes
   back in with `run ... --assessment out.json`. Repeat `--assessment` to
   combine assessors.
5. **Report and history.** Each run is saved under
   `$BOUNDRY_REVIEW_STORE` (default `~/.boundry-review/runs/`), with a link
   to the target's previous run.

## The standard

`src/boundry_review/library/standard.toml` holds the rules every discipline
inherits. The engine reads them from that file rather than hard-coding them,
and each principle states how it is enforced:

| Principle | Enforcement |
|---|---|
| Reality before representation | `document` evidence cannot support more than `designed`, unless the criterion is about the document itself |
| Evidence is sacred | Any status without surviving evidence becomes `unverified` |
| Provenance is meaning | File evidence must exist in the target; line ranges must be in range; quoted excerpts must appear in the file. Failing evidence is discarded |
| Intent is not execution | `verified` needs `execution`, `observation` or `external` evidence. Test code is `implemented`; a passing run is `verified` |
| Products outlive models | Assessors are interchangeable and recorded per outcome; criteria live in the library |
| Say what was not evaluated | Unverified criteria are *gaps*, never passes; unsupported targets are listed |
| Gates are not averages | The decision comes from gates and severities; coverage and satisfaction are reported separately |

Statuses: `verified` › `implemented` › `partial` › `designed` › `missing` ›
`contradicted`, plus `unverified` and `not_applicable`. The engine also
re-derives file evidence kinds from the path, so an assessor cannot relabel
a README as source code.

**Outcome classes.** *pass* (status meets the criterion's `pass_at`),
*finding* (below it), *gap* (unverified, or implemented where verification is
required), *not_applicable*.

**Decision per discipline**, then the worst across disciplines:

- `blocked`: a gate criterion has a finding, or any critical finding
- `undetermined`: a gate is a gap, or evidence coverage is below 70%
- `conditional`: any open high finding
- `ready`: otherwise

**Merging sources.** A deterministic `contradicted` (for example a secret
found) cannot be overridden by an assessor. Otherwise an assessor's
evidence-backed outcome takes precedence over a path-based check, because it
can see what a glob cannot. Among several assessors, the most conservative
status wins. Every disagreement is written into the outcome's notes.

## Disciplines in this release

| Discipline | Question | Criteria | Gates |
|---|---|---|---|
| `production-readiness` | Can this safely go live? | 12 | tests pass, no secrets |
| `founder` | Would I build, fund, or continue this? | 11 | specific customer/problem, evidenced demand, value survives without the model |
| `operations` | Can we operate it without excessive human labor? | 9 | failures detected before customers |
| `cx` | Would customers understand, trust, and enjoy it? | 9 | unaided time to first value |
| `dx` | Can developers successfully adopt and extend it? | 10 | README quickstart works |
| `architecture` | Is the underlying design durable and extensible? | 9 | one authoritative home per state |
| `security` | What can go wrong, and how effectively is it contained? | 9 | no secrets, server-side access control |

`boundry-review show <discipline>` prints every criterion. Not yet authored:
business viability, product, competitive, cost, strategic. Adding one is a
TOML file in `library/disciplines/` with no engine change (see
`tests/test_cli_and_store.py::test_new_discipline_needs_no_code`).
`boundry-review validate` checks a library. `--library DIR` runs any review
against a different library, for example an organization's own standard.

## Commands

| Command | Purpose |
|---|---|
| `disciplines` | List disciplines in the library |
| `show <d>` | Print a discipline's criteria |
| `validate` | Validate the library (ids, severities, dimensions, check types and parameters) |
| `run <d,d\|all> <target>` | Run a review. `--assessment F` (repeatable), `--allow-exec`, `--format json`, `--json-out F`, `--no-save` |
| `brief <d,d\|all> <target>` | Write the assessor brief; `--skeleton F` writes the response template |
| `history [target]` | List recorded runs |
| `compare <old> <new>` / `compare --target T` | Resolved, regressed, new, persisting, newly evaluated, lost evidence |
| `report <run>` | Re-render a recorded run |

## Trust boundaries

- `--allow-exec` runs the target's own test command (pytest, `go test`,
  `cargo test`, `npm test` if dependencies are installed, or `make test`).
  That executes the target's code: only use it on code you trust or inside a
  sandbox.
- Evidence of kind `execution`, `observation` and `external` cannot be checked
  against the target. It is recorded as *attested*, tied to the assessor, and
  limits confidence to medium.
- The secret scan covers the current tree with known patterns. A clean scan is
  `implemented` at medium confidence, not a guarantee. It does not scan history.

## Not built yet

- Adapters for websites, running applications, business data and organizations.
- An execution provider that calls a model API directly. The brief/assessment
  contract is deliberately the only coupling, so any agent can do this today.
- Waivers/accepted-risk records, and a remediation-status field beyond what
  `compare` derives.
- API and web UI. The JSON report is the interface for those.

## Layout

```
src/boundry_review/
  library/standard.toml        universal rules (versioned)
  library/disciplines/*.toml   audit disciplines (versioned)
  library.py   load + validate the library
  targets.py   evidence adapters (repository, document, github)
  checks.py    deterministic checks
  assessment.py  verify assessor output: provenance, kind, caps
  engine.py    evaluate, merge, classify, decide
  brief.py     assessor hand-off
  store.py     history + comparison
  render.py    Markdown views of reports and comparisons
schema/assessment.schema.json  the assessor contract
```
