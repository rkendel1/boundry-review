# Experiment 2026-12-v2: three independent assessors on library 2.0.0

Status: **prepared; one of three assessments recorded (Claude). OpenAI and
human assessments not yet produced.** No accuracy figure exists yet, because
no label has been adjudicated (`docs/calibration/label-review-2026-12.md`).

## Inputs (frozen)

| Fixture | Disciplines | Commit (from `tests/detrepo.py`) | Brief | Skeleton | Labels |
|---|---|---|---|---|---|
| claims-gap | production-readiness, security | `4134cc3b5a33fd4fad83f7a69e48bc43c3cb56e0` | `claims-gap/brief.md` | `claims-gap/skeleton.json` | `calibration/expectations/claims-gap.v2.toml` |
| agent-overreach | ai-systems | `419c9573c9ccb19c79e4a960b05d3ce5d02377a6` | `agent-overreach/brief.md` | `agent-overreach/skeleton.json` | `calibration/expectations/agent-overreach.v2.toml` |

The labels were committed before any brief was handed out (commit `c38ee88`).
Library: `durable-representation@2.0.0`. No `--allow-exec`, no `--context`.
The `ref` in each brief and skeleton is the local path where the brief was
generated. What identifies the target is the commit.

## Recreate a target

```bash
python tests/detrepo.py calibration/targets/claims-gap /some/dir/claims-gap
```

It prints the commit id. It must match the table, or the assessment will be
marked stale.

## Protocol for each assessor (Claude, OpenAI, human)

1. Give the assessor **only**: the target directory (recreated outside this
   repository), `brief.md` and `skeleton.json`. Not the expectations, not the
   label review, not this repository, not any other assessor's output.
2. Fill the skeleton. Use a distinct `assessor.id` (`claude`, `openai`,
   `human`). Record `assessor.kind`, `assessor.model` (or `null` for a
   person), `assessor.version` and `produced_at`.
3. Same rules for everyone: no code execution, evidence must be verbatim
   excerpts at real paths, `scope: "complete"` only for criteria you examined
   fully. Challenges to criteria go in `challenges`; severity disagreements
   go in `severity_opinion`.
4. Save the result as `assessments/<fixture>.<assessor>.json`.
5. Do not edit an assessment after seeing anyone else's.

The OpenAI assessment needs an OpenAI model run by someone with access. It
cannot be produced from this environment, which has no OpenAI credential.
The human assessment needs a person who has not seen the labels.

## Scoring (after all three are in)

```bash
boundry-review agreement production-readiness,security <claims-gap dir> \
  --library durable-representation@2.0.0 \
  --assessment assessments/claims-gap.claude.json \
  --assessment assessments/claims-gap.openai.json \
  --assessment assessments/claims-gap.human.json \
  --expected calibration/expectations/claims-gap.v2.toml --out claims-gap/agreement.md
```

Then adjudicate: an independent person (not the fixture's author) goes
through every label and every disagreement, sets `label_status =
"adjudicated"` with `adjudicated_by`, or `disputed` with the reason, **in a
new commit**. Then re-run agreement. Accuracy is reported only against
adjudicated labels. See `docs/calibration/methodology-v0.3.md`.

## What has been run so far

- `assessments/claims-gap.claude.json` and `assessments/agent-overreach.claude.json`:
  each produced by an isolated Claude subagent that received only the
  target, brief and skeleton, in a scratch directory outside this repository.
  Blindness was enforced by instruction and directory layout, not by a
  sandbox: the subagent had filesystem access and was told not to read
  anything outside its directory. Only the evidence-rejection and
  challenge figures are reported (`claude-results.md`); accuracy is not,
  because nothing is adjudicated.
