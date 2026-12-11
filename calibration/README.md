# Calibration

The engine can prove that a review followed its rules. Only calibration can
show that the rules produce *right* answers, and that different assessors
reach the same material conclusions.

```
calibration/
  targets/<name>/              fixture targets with seeded, known properties
  expectations/<name>.toml     labelled expectations, kept apart from the target
  pilots/<date>-<name>/        recorded experiments: brief, assessments, agreement report
```

## The cross-assessor experiment

Goal: do Claude, an OpenAI model and a human reviewer, given the same target,
criteria and brief, reach defensible agreement on material findings? Expect
different prose; look for agreement on findings.

1. **Freeze the inputs.** Make the target a git repository, then generate one brief and one skeleton:

   ```bash
   boundry-review brief production-readiness,security <target> --skeleton skeleton.json --out brief.md
   ```

2. **Isolate each assessor.** Give each one only `brief.md`, `skeleton.json`
   and the target. Not the expectations, and not the other assessors' output.
   Use distinct `assessor.id` values, and record `assessor.model` and
   `assessor.version` in each JSON. Decide in advance whether code execution is
   allowed, and keep it the same for everyone.
3. **The human assessor** fills in the same skeleton. Evidence rules are the
   same: paths, lines, verbatim excerpts.
4. **Compare:**

   ```bash
   boundry-review agreement production-readiness,security <target> \
     --assessment claude.json --assessment openai.json --assessment human.json \
     --expected calibration/expectations/<name>.toml --out agreement.md
   ```

5. **Record it.** Copy the brief, the assessments and the agreement report into
   `pilots/<date>-<name>/`, write up what it shows, and add a regression test
   like `test_pilot_assessments_still_agree`.

What the report measures, per the questions in the v0.2 plan:

| Question | Measure |
|---|---|
| Same problems? | Finding overlap (Jaccard), material-finding agreement, findings only one assessor reached |
| Same status? | Status agreement; disagreements list each assessor's status and interpretation |
| Valid evidence? | Evidence survival rate (share surviving engine verification), over-claims capped |
| Implemented vs. designed? | Claimed vs. engine-accepted status per criterion (README-backed claims are capped) |
| Overlooked gaps? | Missed material findings against expectations; false passes |
| Severity? | Fixed by the criterion, so not an assessor variable (see `docs/calibration/criteria-review-v1.1.md` §1.6) |
| Recommendations? | Not scored automatically. Compare by hand from the assessment files |

Disagreement is reported, never resolved by the agreement tool. In a real
review the engine keeps the most conservative status and records every
dissent on the outcome.

## Labels

Since v0.3 each label has a `label_status`:
- `draft`: the default, and what any label written by the fixture's author stays.
- `disputed`: needs `dispute`.
- `adjudicated`: needs `adjudicated_by`.

Only adjudicated labels count toward accuracy. See
`docs/calibration/methodology-v0.3.md`. The current round is
`experiments/2026-12-v2/`.

Expectation files are written **before** any assessor runs and are not edited
after seeing their output. When assessors make a good case against a label,
record it in the pilot write-up and let the standard's owner decide. A changed
label is a new labelling round, with its own date.
