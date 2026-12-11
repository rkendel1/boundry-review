# Calibration governance (v0.4)

This replaces `methodology-v0.3.md` (kept for the record).

**What the method answers.** Does the standard produce right answers, and do different assessors reach them?

**What changed since v0.3.** Ground truth now has a defined source (independent human adjudication of a blinded packet). Its history can be checked mechanically (the ledger).

## The five failure modes and what prevents each

| Failure mode | Prevention | Enforced by |
|---|---|---|
| Fixture authors silently validating their own assumptions | Labels written by the author of a fixture or the engine are `draft` and are never scored as accuracy. Ground truth comes only from adjudication records with `adjudicator.kind = "human"` and true attestations `not_target_author`, `not_engine_author`, `has_not_seen_labels`, `has_not_seen_assessments`, `has_not_seen_results`. | `calibration.load_adjudication` refuses anything else; `agreement` scores `accuracy` only on adjudicated labels |
| Assessors (or adjudicators) seeing expected answers | Packets and briefs are built from the target and the library only, under a neutral name. Fixture names, which can hint at answers, are not shown. | `boundry-review packet` (it cannot read labels); `test_packet_contains_no_labels_assessments_or_internal_names`; `verify_packet` detects added or altered files |
| Labels changed after observing results | The ledger records when labels were frozen, packets issued, assessments and adjudications recorded. A label revision after any result is marked `post_observation`. A file whose content differs from its last ledger entry is an unrecorded change. | `Ledger.append` refuses out-of-order entries; `ledger verify` re-checks the chain, the order, and file hashes against cited git commits; `agreement --ledger` warns on post-observation or unrecorded labels and refuses `--ground-truth` not recorded as an adjudication |
| Agreement confused with accuracy | Agreement and accuracy are separate fields. Every agreement result opens with "Agreement measures consistency between assessors, not correctness", and states when no accuracy figure exists. | `agreement.warnings` |
| Model-family agreement confused with independent validation | Assessments carry `assessor.family`. Same-family pairs are flagged per pair; one family overall, or an unrecorded family, produces a warning. | `agreement.warnings`, `pairwise.same_family` |

## Roles

| Role | Must not |
|---|---|
| Target (fixture) author | adjudicate, or label as anything but draft |
| Engine / library author | adjudicate |
| Assessor (model or person) | see labels, other assessors' output, results, or the repository |
| Adjudicator (person) | be an author or an assessor in the same round; see labels, assessments or results |
| Owner of the standard | change rules to raise a score; rule changes are new library versions |

## Order of work

1. **Freeze the target and library.**
   - The target is a deterministic commit (`tests/detrepo.py`). Record the library version.
2. **Issue packets.**
   - `boundry-review packet <disciplines> <target> --name target-N --out DIR`.
   - Record a `packet_issued` entry with the digest.
3. **Brief assessors.**
   - `boundry-review brief` from a neutrally named directory.
   - Model assessors get `assessor-prompt.md` verbatim, so every model receives identical instructions.
4. **Collect assessments in isolation.**
   - Store each unedited.
   - Record an `assessment_recorded` entry before any comparison.
   - The ledger refuses an assessment entry until labels are frozen or a packet is issued for that target.
5. **Adjudicate.**
   - Send the packet directory only.
   - Validate the returned record: `boundry-review adjudication REC --packet DIR`.
   - Record an `adjudication_recorded` entry. It must be a human, and it must name an issued packet.
   - Commit the record unedited. A correction is a new record.
6. **Score.**
   - `boundry-review agreement … --ground-truth REC --ledger calibration/ledger.jsonl`.
   - With several adjudicators, a criterion they disagree on becomes a *disputed* label and is not scored.
7. **Route changes to the owner.**
   - Every challenge, disputed label and rule question goes to the owner.
   - A rule change is a new library version, and the round is re-run on it. The old round stays reproducible.

## What ground truth means here

For each criterion the adjudicator records:

- whether it applies;
- the status, and other acceptable statuses (genuine borderlines);
- whether it is determinable from the packet at all;
- whether a failure is material;
- evidence and a rationale.

The label the engine is scored against is derived, not copied. It is what a review of this target *should conclude*, given what a repository can show (`calibration.ground_truth`):

- A `missing` truth on a criterion with scope `external` (e.g. PR-19 infrastructure backups) becomes the label class `gap`. The engine is right to say "cannot tell from here", and wrong to call it a finding.
- `undeterminable` and `determinable = false` become `gap`.

## Retroactive ledger entries

The ledger was introduced in v0.4. Its first four entries record v0.3 events from git history: labels in c38ee88, Claude assessments in c8b92b4. They are marked "retroactive" in their notes, and they cite those commits, so `ledger verify --root .` checks the recorded hashes against the files at the commits.

**What this does and does not establish.** It establishes the order of commits: c38ee88 is an ancestor of c8b92b4. It does not establish wall-clock order beyond what git records.

## Still not solved

- **Blindness of model assessors.** It is enforced by instruction and directory layout, not by a sandbox.
- **Independence attestations.** They are self-reported.
- **Commit history.** The ledger makes later changes detectable. It cannot make a dishonest first entry honest.
- **Coverage.** Two fixtures, written by the engine's author, are a narrow test of the standard. The fixtures' realism is itself unvalidated.
