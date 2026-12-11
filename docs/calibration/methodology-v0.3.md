# Calibration methodology (v0.3)

The question calibration answers: **does the standard produce right answers,
and do different assessors reach them?** Agreement alone does not answer it:
assessors can agree and both be wrong, and a permissive label agrees with
anything.

## Roles, kept apart

| Role | Who | Must not |
|---|---|---|
| Fixture author | writes targets with seeded, known properties | adjudicate their own labels |
| Labeller | writes expectations before any assessor runs | edit labels after seeing assessor output |
| Assessor | answers the brief (Claude, an OpenAI model, a person) | see labels, other assessors' output, or this repository |
| Adjudicator | settles labels and disagreements | be the fixture author or an assessor in the same round |
| Owner of the standard | decides rule changes (status definitions, applicability, splits) | change rules to raise a score |

In the 2026-12 round, Claude was fixture author, labeller and one assessor.
So every label is `draft`, and no accuracy figure exists. That is the
correct state, not a gap in the tooling.

## Order of work (git history is the record)

1. Freeze the fixture (deterministic commit via `tests/detrepo.py`) and the library version.
2. Review the existing labels against the fixture. Record disputes with rationale (`docs/calibration/label-review-*.md`). Write new labels with `label_status`. **Commit.**
3. Generate one brief and skeleton per fixture. **Commit.**
4. Run assessors in isolation; store their output unedited under `calibration/experiments/<round>/assessments/`.
5. Score: `boundry-review agreement … --expected …`.
6. Adjudicate in a new commit: an independent person sets `label_status = "adjudicated"` (with `adjudicated_by`) or `disputed` (with `dispute`). Re-score.
7. Route every challenge, dispute and status-rule question to the owner. A rule change is a new library version; the experiment is re-run on it, and the old round stays reproducible.

## What is reported

| Measure | Where | Notes |
|---|---|---|
| Accuracy vs adjudicated labels | `assessors.*.accuracy` | The only accuracy figure. Empty until something is adjudicated. |
| Results vs draft labels | `accuracy_unadjudicated` | Provisional; shown separately. |
| False positives / false negatives | in both | FP: finding the label does not allow. FN: no finding where the label requires one. |
| False passes, missed material findings | in both | |
| Class / status agreement, Cohen's κ, finding Jaccard | `overall`, `pairwise` | Agreement, not correctness. |
| Status disagreements (same class) | `status_disagreements` | e.g. partial vs missing on the same evidence. |
| Severity disagreements | `severity_disagreements` | From `severity_opinion`; severity itself stays fixed by the criterion. |
| Evidence rejection rate | `assessors.*.evidence_rejection_rate` | Share of submitted evidence the engine discarded. |
| Unresolved disagreements | `unresolved_disagreements` | Class disagreements without an adjudicated label. Never resolved by vote. |
| Disputed labels | `disputed_labels` | Not scored. |
| Challenges to the criteria | `assessors.*.challenges` | The standard being found inadequate; routed to the owner. |

Each capability is scored once, under its owner, so a lens never doubles a
hit or a miss.

## Guarding against optimizing the wrong thing

- A label that accepts every class measures nothing. Prefer one class plus a dispute over a list.
- Accuracy can only go up when an adjudicator agrees, not when the engine changes.
- Engine changes that would alter a recorded result are versioned in the library and opt-in. The recorded rounds have regression tests (`test_pilot_assessments_still_agree`, `test_experiment_2026_12_v2_is_reproduced`).
- A high draft-label match between assessors of one model family is a warning sign, not a result.
