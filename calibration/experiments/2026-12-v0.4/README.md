# Experiment 2026-12-v0.4: three independent assessors on library 2.1.0

Status: **prepared. One of three assessor legs has run (Claude).**

- **OpenAI leg: attempted on 2026-12-11 and refused by the API.** An OpenAI key was present, but its account had no credits (HTTP 429 `insufficient_quota`). No OpenAI assessment exists. The exact requests are kept in `runs/`; see the OpenAI section below.
- **Human assessor leg: not run.**
- **No ground truth exists.** The blinded adjudication packets are issued (`calibration/adjudication/2026-12-r2/`, superseding `2026-12/`), but no adjudication has been done.

So no accuracy figure exists. Claude's results below are not evidence of correctness.

## Inputs (frozen; recorded in `calibration/ledger.jsonl`)

| Shown as | Fixture | Disciplines | Commit (`tests/detrepo.py`) | Brief / skeleton |
|---|---|---|---|---|
| target-1 | claims-gap | production-readiness, security | `4134cc3b5a33fd4fad83f7a69e48bc43c3cb56e0` | `target-1/` |
| target-2 | agent-overreach | ai-systems | `419c9573c9ccb19c79e4a960b05d3ce5d02377a6` | `target-2/` |

- **Library and options.** Library `durable-representation@2.1.0`, engine 0.4.0. No `--context`, no `--allow-exec`.
- **Neutral names.** Assessors see only "target-1" and "target-2", because fixture names can hint at answers.
- **Same inputs for every assessor.** Each one receives the same three inputs: the target directory, `brief.md` and `skeleton.json`. Model assessors also receive `assessor-prompt.md`, verbatim.

Recreate a target in a neutrally named directory, outside this repository:

```bash
python tests/detrepo.py calibration/targets/claims-gap /somewhere/target-1
```

The commit it prints must match the table. The first line of `brief.md`
names the path where the brief was generated; give the assessor the
recreated directory and tell them that is the path.

## The three assessors

| Leg | Family | Instructions | State |
|---|---|---|---|
| Claude | anthropic | `assessor-prompt.md` | run (`assessments/target-*.claude.json`) |
| OpenAI model | openai | `openai-instructions.md`, `run_openai.py` | **not run**: attempted 2026-12-11 on `gpt-5.5-2026-04-23`; the API refused it for lack of credits (`runs/target-*.openai.error.json`). Requests prepared (`runs/target-*.openai.request.json`) |
| Person | human | `human-assessor-instructions.md` | **not run**: needs a reviewer who has not seen labels, results or this repository |

The human *assessor* and the *adjudicator* must be different people. An
assessor is scored; an adjudicator decides what is true.

## Isolation

- Each assessor works alone, from the same inputs, and does not see:
  - this repository;
  - the expectations;
  - the label review;
  - the ledger;
  - `claude-results.*`;
  - any other assessor's output.
- Outputs are stored unedited and recorded in the ledger **before** anyone compares them:

```bash
boundry-review ledger append --kind assessment_recorded --fixture claims-gap \
  --file calibration/experiments/2026-12-v0.4/assessments/target-1.openai.json \
  --actor-kind agent --actor-id openai --note "..."
```

The Claude leg ran as an isolated subagent. Its workspace held only those
inputs, and it was told to read nothing but its workspace and the target. That
isolation is by instruction and directory layout, not a sandbox.

## Scoring, once the three legs and the adjudication exist

```bash
boundry-review agreement production-readiness,security /somewhere/target-1 \
  --library durable-representation@2.1.0 \
  --assessment calibration/experiments/2026-12-v0.4/assessments/target-1.claude.json \
  --assessment calibration/experiments/2026-12-v0.4/assessments/target-1.openai.json \
  --assessment calibration/experiments/2026-12-v0.4/assessments/target-1.human.json \
  --ground-truth calibration/adjudication/2026-12-r2/records/target-1.<adjudicator>.json \
  --ledger calibration/ledger.jsonl --format json --out target-1.agreement.json
```

Run it from the repository root: the ledger records paths as given.
`--ground-truth` is refused unless the record is in the ledger as an
adjudication of an issued packet, by a person.

What the result reports, and where:

| Measure | Field |
|---|---|
| criterion-level agreement, Cohen's κ (pairwise, class) | `overall`, `pairwise` |
| accuracy against adjudicated labels | `assessors.*.accuracy` (only labels from adjudication) |
| false positives, false negatives, false passes, missed material findings | `assessors.*.accuracy` |
| status disagreements (same class) and severity disagreements | `status_disagreements`, `severity_disagreements` |
| evidence rejection rate | `assessors.*.evidence_rejection_rate` |
| unresolved disagreements | `unresolved_disagreements` (no adjudicated label) |
| assessor-specific patterns | `assessors.*.unique_findings`, `classes`, `challenges`, `family` |
| independence warnings | `warnings` (same family, unrecorded family, labels revised after results) |

## Claude leg: what can be said without ground truth

From `claude-results.json`. These are engine checks of the assessment, not accuracy.

| | target-1 | target-2 |
|---|---|---|
| criteria answered | 28 | 18 |
| evidence items submitted / rejected by the engine | 54 / 0 | 53 / 0 |
| outcomes capped by evidence kind | 0 | 0 |
| outcomes rejected (wrong or retired id, rule) | 0 | 0 |
| applicability challenges produced by the engine | 0 | 0 |
| stale (target changed) | no | no |
| decision | blocked | blocked |

- **The AI-06 defect no longer appears.** On target-2, the assessor answered AI-17 (delegation) `not_applicable` with complete scope and evidence. The answer was applied, with no challenge. In v0.3, the same answer to AI-06 was rejected.

**Challenges the assessor filed on 2.1.0. Recorded for the owner; none is applied:**

- **target-1 PR-18 (status_definition):**
  - The procedure says a refuted application-backup claim is `contradicted` under PR-18.
  - The 2.1.0 claim-versus-capability rule sends reader-facing claims to PR-11.
  - The assessor reported both, so one false claim was counted twice.
  - **This is a defect introduced in 2.1.0**, and it needs the owner's decision (see `docs/calibration/v0.4-report.md`).
- **target-1 PR-20 (status_definition):** a false one-line backup claim still counts as `partial` documentation.
- **target-1 AI-05 (applicability):** no AI was detected, yet AI-05's applicability was left unknown. The assessor's evidenced `not_applicable` settled it (SE-07, the security lens, is not applicable). This is the owner's decision working as intended, with friction worth seeing.
- **target-1 SE-13 (ambiguous):** how to judge the client-facing hop when the app serves plain HTTP and nothing shows where TLS terminates.
- **target-2 AI-10 (ambiguous):** whether the README's "Safety" list is a feature list (PR-11's scope). PR-11 is not in an ai-systems brief, so the refuted claim may go unreported.
- **target-2 AI-07 (missing_requirement):** the money moved by tool actions (unbounded refunds) is not covered.
- **target-2 AI-15 (compound):** stop control, isolation, credential scope, rate limits and self-escalation are bundled together.

The v0.3 Claude leg (2026-12-v2) and this one ran on different library
versions and different criterion ids. They are not compared as scores.

## OpenAI leg: the exact invocation

`run_openai.py` (standard library only) sends each target as one request to the
Responses API:

- `assessor-prompt.md`, verbatim;
- the assessor-fields line;
- a harness note;
- `brief.md`;
- `skeleton.json`;
- every target file, with its path and with line numbers in front of each line, as the Claude leg's file reader showed them.

**How it differs from the Claude leg, and only in these ways:**

- the files are in the message instead of on disk;
- the form is returned as the reply instead of saved to a file;
- `reasoning.effort` is `high`, and `text.format` is `json_object`.

The request bodies are deterministic. Running it again on the same inputs produces these files, byte for byte:

| Request | sha256 |
|---|---|
| `runs/target-1.openai.request.json` | `1a132f9e6c6fa35c14b982245c79aca280c6d3cd6fd7077c50a4d64fe3138bb2` |
| `runs/target-2.openai.request.json` | `1e350181e3ed63eb38b93efec94a33202fcade487ac26c8f621060b51fcf9b4c` |

To run the leg with a funded key, from the repository root, recreate the targets in neutral directories:

```bash
python tests/detrepo.py calibration/targets/claims-gap /somewhere/target-1
```

```bash
python tests/detrepo.py calibration/targets/agent-overreach /somewhere/target-2
```

Then run each target:

```bash
python calibration/experiments/2026-12-v0.4/run_openai.py target-1 /somewhere/target-1 gpt-5.5-2026-04-23
```

```bash
python calibration/experiments/2026-12-v0.4/run_openai.py target-2 /somewhere/target-2 gpt-5.5-2026-04-23
```

**Path check.** The briefs name the path they were generated from. If `/somewhere` differs, the first line of each request differs and so does its hash. The content shown to the model does not.

**After the run:**

1. The raw API response lands in `runs/`, unedited.
2. A reply that parses as JSON is saved unedited as `assessments/target-N.openai.json`. A reply that does not parse is not repaired: rerun, and say so.
3. Record each assessment in the ledger (`--kind assessment_recorded --actor-id openai`) before running any comparison.

**What not to substitute.** A second Claude run, or another model of the same family, is not the independent leg, and the agreement report warns when assessors share a family.
