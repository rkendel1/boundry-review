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

## Reproducibility

A review means something only relative to what was reviewed, so each run
records enough to re-check it after the target, the criteria or the assessors
have moved on:

- **What was reviewed:** the commit (or document hash), whether the tree had
  uncommitted changes, and a content digest over every file the review could
  see. Plain directories can be checked too.
- **What it relied on:** every cited file, every assessment file, the exact
  review library and any reviewed document, stored by content hash in the store.
  Each evidence item carries the hash of the file it cites.
- **Who and how:** assessor id, kind, model and version; engine version;
  Python, platform and git versions; the time the run took as "now".
- **Observation vs. interpretation:** evidence items (with provenance
  `engine`, `confirmed`, `located` or `attested`) are kept separate from each
  outcome's interpretation and who made it.
- **Integrity:** each run file carries a hash over its own content.

```bash
boundry-review verify
```

```bash
boundry-review replay <run-id>
```

`verify` checks every run and every stored artifact; use it after a backup or
restore. `replay` re-evaluates a run from its stored library and assessments
against the recovered target (the recorded commit is cloned into a temporary
directory; the source repository is not touched). It reports whether the result
reproduces, and separates expected differences, such as tests not being
re-executed, from unexpected ones.

## Scope

A review states what it could not see:

- **Every gap has a reason:** `inaccessible` (could not reach the evidence),
  `outside_target_scope` (this kind of target cannot establish it),
  `verification_required` (exists, not demonstrated), `insufficient_evidence`
  (examined, not enough) or `not_examined`.
- **Criteria declare partial scope.** For example, a repository cannot show
  that deployed alerting works (`scope = { repository = "partial" }`). From such
  a target, a pass, an absence or a mere claim stays a gap unless an assessor
  brings observation or external evidence. Positive evidence of a weakness is
  still a finding.
- **The report's scope section** lists files visible and unreadable, shallow
  history, uninitialised submodules, links leaving the target, and paths the
  reviewer excluded with `--exclude`.

## The standard

Libraries are versioned and ship side by side under
`src/boundry_review/libraries/<name>/<version>/`. The default is the latest,
`durable-representation@2.2.0`. `--library durable-representation@2.1.0`,
`@2.0.0` or `@1.1.0` selects an earlier one, and `--library DIR` uses any other. A run
records the library it used and replays against that library, never against
a newer one. `boundry-review libraries` lists them. What changed:
`docs/calibration/v2.0-changes.md`, `docs/calibration/v2.1-changes.md`,
`docs/calibration/v2.2-changes.md`.
Versioning: MAJOR for principles or structure, MINOR for anything that can
change a result, PATCH for wording only.

`standard.toml` holds the rules every discipline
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
| Scope is part of the finding | Every gap carries a reason; partial-scope criteria need outside evidence |
| Observation is not interpretation | Evidence and interpretation are recorded separately and attributed |
| Disagreement is preserved | The most conservative status decides; every dissent is kept on the outcome |
| Standards can be inadequate (2.0) | "An evaluation system must be capable of finding its own standards inadequate." Assessors file `challenges` and `severity_opinion`; both are reported and never applied |
| One fact, one finding (2.0) | A capability has one owning criterion; other disciplines hold lenses (`ref`) evaluated through it and counted once |
| Applicability is a conclusion (2.0) | Applies / not applicable / unknown are decided by deterministic predicates with recorded evidence; unknown is never a pass or a finding. From 2.1, not detecting something is unknown, never "absent" |
| Existence is not effect (2.0) | Outcome criteria pass only at `verified`; an outcome shown while its capability is missing is reported as an inconsistency |

Statuses: `verified` › `implemented` › `partial` › `designed` › `missing` ›
`contradicted`, plus `unverified` and `not_applicable`. In 2.0 each has a
formal definition. For example, `missing` means "the required capability does
not exist, based on adequate inspection", so an assessor's `missing` counts
only when they declare scope `complete`. A status is never combined with a
gap reason.

**Applicability (2.0).** Criteria may declare `applies_when` /
`applies_unless` predicates:
- `has_dependencies`, `publicly_distributed`, `is_deployed_service`, `is_library`
- `has_persistent_data`, `has_user_interface`, `has_ai_components`, `has_agent_tools`
- from 2.1: `delegates_work`, `has_source_code`, and the distribution kinds
  `public_source`, `public_release`, `published_package`, `internal_only`, with the
  composites `publicly_available` and `distributes_artifacts`

In 2.1 a predicate that found nothing is *unknown*, not false: a repository
that shows no AI SDK may still call a model indirectly. A discipline or
criterion is not applicable only on positive evidence or a declaration
(`--context has_ai_components=false`). Scope `external` marks capabilities
that may live outside the target (infrastructure backups, encryption at rest,
provider retention): the target can show they are present, never that they
are absent. Gates the owner has not confirmed carry `gate_status =
"provisional"` and say so wherever they appear (FR-03, PR-01, DX-01).

Each predicate is true, false or unknown, with its basis and evidence.
Facts the target cannot show are declared with
`--context publicly_distributed=false` and recorded in the report. A
declaration never overrides positive evidence. The engine also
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

**Calibration.** The standard and each discipline carry `calibration = "draft"`
or `"calibrated"`. While anything in a run is draft, the decision is marked
*provisional*. The current criteria are **draft**: see
`docs/calibration/criteria-review-v1.1.md`.

**Merging sources.** A deterministic `contradicted` (for example a secret
found) cannot be overridden by an assessor. Otherwise an assessor's
evidence-backed outcome takes precedence over a path-based check, because it
can see what a glob cannot. Among several assessors, the most conservative
status wins. Every disagreement is written into the outcome's notes.

## Findings and defects

A finding is one criterion's view of the target, and a defect is the
underlying fact. From library 2.2.0, an assessor can declare that several
findings are one defect, with one primary criterion and the others as related
impacts that each state their consequence. The engine verifies each
declaration against the evidence the assessor cited, and the report counts
defects once (`defects`, "Distinct defects").

- **Every affected criterion stays listed**, and statuses, gates and decisions
  do not change.
- **A finding with no accepted declaration counts as its own defect.**
- **Shared evidence never merges findings.** Evidence cited by separate
  defects is listed for review instead.

See `docs/calibration/v2.2-changes.md`.

## Disciplines in this release

| Discipline | Question | Criteria | Gates |
|---|---|---|---|
Counts are for 2.2.0 (the same criteria as 2.1.0) and include lenses.

| Discipline | Question | Criteria | Gates |
|---|---|---|---|
| `production-readiness` | Can this safely go live? | 17 | tests pass (provisional), no secrets (lens on SE-01) |
| `founder` | Would I build, fund, or continue this? | 11 | specific customer/problem, value survives without the model (provisional; AI products only) |
| `operations` | Can we operate it without excessive human labor? | 10 | failures detected before customers |
| `cx` | Would customers understand, trust, and enjoy it? | 13 | unaided time to first value |
| `dx` | Can developers successfully adopt and extend it? | 10 | README quickstart works (provisional) |
| `architecture` | Is the underlying design durable and extensible? | 10 | one authoritative home per state |
| `security` | What can go wrong, and how effectively is it contained? | 12 | no secrets, server-side access control |
| `ai-systems` | Does the AI behave reliably, stay within its authority, and fail safely? | 18 | system-authorized actions, contained autonomy. Applies to products with AI components; unknown where AI is not detected |

`boundry-review show <discipline>` prints every criterion. Not yet authored:
business viability, product, competitive, cost, strategic. Adding one is a
TOML file in the library's `disciplines/` with no engine change (see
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
| `verify` | Check every stored run's integrity and the artifacts it relied on |
| `replay <run>` | Re-run a recorded review from its stored artifacts; `--source DIR`, `--allow-exec` |
| `agreement <d> <target> --assessment A --assessment B` | Compare assessors; `--expected F` scores them against labelled expectations |
| `lint` | Structural warnings about the criteria: double counting, possible compound criteria, weak gates, judgment-only share |
| `map` | Criterion ownership and cross-reference map: capabilities, owners, lenses, outcomes, applicability rules, retired ids (`docs/criteria-map.md`) |
| `libraries` | List built-in library versions |
| `packet <d> <target> --name N --out DIR` | Blinded adjudication packet: target files, criterion definitions, questions, form; no labels, assessments or results |
| `adjudication <record> --packet DIR` | Validate a completed adjudication record (human, attested independent, for that packet) |
| `ledger verify\|show\|append` | The calibration ledger: append-only, hash-chained record of labels, packets, assessments and adjudications |

`run`, `brief` and `agreement` accept `--context NAME=true|false` and `--exclude GLOB` (both repeatable). Exclusions
are the reviewer's choice and are recorded in the report's scope.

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

## Calibration

`calibration/` holds fixture targets with seeded defects, labelled
expectations kept apart from them, and recorded pilot experiments.
`calibration/README.md` is the protocol for comparing assessors (for example
Claude, an OpenAI model and a human). `docs/calibration/pilot-2026-12.md`
reports the first pilot. It used two Claude assessors, so it is not the
cross-family experiment.

v0.4 adds governance (`docs/calibration/methodology-v0.4.md`).
- **Ground truth** comes only from an independent person's adjudication of a blinded packet (`calibration/adjudication/`).
- **Every label, packet, assessment and adjudication** is recorded in `calibration/ledger.jsonl`, which `boundry-review ledger verify` checks.
- **`agreement --ground-truth`** is accepted only through the ledger. Same-family assessors are flagged as not independent.
- **State (v0.5).** The round-2 packets are issued (`calibration/adjudication/2026-12-r2/`), and no adjudication exists yet. The 2026-12-v0.4 round on 2.1.0 has its Claude leg. The OpenAI leg was attempted and refused by the API for lack of credits; its requests are prepared. The human leg has not run. There is no ground truth and no accuracy figure. Reports: `docs/calibration/v0.4-report.md`, `docs/calibration/v0.5-report.md`.

v0.3 separates agreement from accuracy. Labels carry `label_status`
(draft / disputed / adjudicated), and accuracy is computed only against
adjudicated labels. **None is adjudicated yet**, because the only labeller so far
also wrote the fixtures and the engine. The 2026-12-v2 experiment packet
(`calibration/experiments/2026-12-v2/`) is ready for Claude, OpenAI and human
assessors; only the Claude assessment has been run. Method:
`docs/calibration/methodology-v0.3.md`. Label disputes:
`docs/calibration/label-review-2026-12.md`.

## Not built yet

- Independent adjudication (the packets are issued; no adjudicator yet), and the OpenAI and human assessments.
- Adapters for websites, running applications, business data and organizations.
- An execution provider that calls a model API directly. The brief/assessment
  contract is deliberately the only coupling, so any agent can do this today.
- Waivers/accepted-risk records, and a remediation-status field beyond what
  `compare` derives.
- API and web UI. The JSON report is the interface for those.

## Layout

```
src/boundry_review/
  libraries/<name>/<version>/standard.toml        universal rules
  libraries/<name>/<version>/disciplines/*.toml   audit disciplines
  library.py   load + validate a library; resolve NAME@VERSION
  applicability.py  applicability predicates and --context
  mapping.py   ownership / cross-reference map
  targets.py   evidence adapters (repository, document, github)
  checks.py    deterministic checks
  assessment.py  verify assessor output: paths, excerpts, provenance, kind, caps
  engine.py    evaluate, merge, classify (with scope), decide
  brief.py     assessor hand-off
  store.py     history, content-addressed artifacts, integrity, migration, comparison
  replay.py    reproduce a recorded run
  agreement.py compare assessors, score against expectations
  lint.py      structural warnings about the library
  calibration.py  adjudication packets, adjudication records, ground truth, ledger
  render.py    Markdown views
schema/assessment.schema.json  the assessor contract
calibration/                   fixtures, expectations, pilots, experiments, adjudication packets, ledger.jsonl
docs/calibration/              criteria review, label review, methodology, v2.0 changes and comparison
docs/criteria-map.md           generated by `boundry-review map`
```
