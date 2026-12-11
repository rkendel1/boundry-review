# Exploratory run 2026-12-v0.5-defects: can an assessor declare defects?

**This is not validation and not an independent assessment.**

- **The assessor family is anthropic.** It is the same family as the engine's author and as the v0.4 Claude leg.
- **There is no ground truth.**

It answers one engineering question: whether an assessor given the 2.2.0 brief can produce defect declarations that the engine accepts and that read sensibly. It does not show that the declarations are right.

| | |
|---|---|
| Target | target-1 (fixture claims-gap, commit `4134cc3b5a33fd4fad83f7a69e48bc43c3cb56e0`) |
| Library | `durable-representation@2.2.0`, production-readiness + security, 28 criteria |
| Inputs | `assessor-prompt.md` (identical to the v0.4 round), `target-1/brief.md`, `target-1/skeleton.json`, the target directory |
| Assessor | isolated subagent; isolation by instruction and directory layout, not a sandbox |
| Output | `assessments/target-1.claude.json`, unedited (sha256 `0db60701…a882`), recorded as ledger entry 11 before any result was looked at |
| Results | `results/target-1.report.json` and `.md`: engine 0.5.0, after the counting fixes below |

## What the engine did with it

- **The assessment itself.**
  - 28 outcomes and 68 evidence items: none rejected, none capped, no outcome rejected.
  - Decision: blocked, as in the v0.4 leg.
- **Findings and defects.** There are 15 findings and **14 distinct defects**, all of them declared and accepted.
- **PR-11 carries seven of them.** Its one finding is a related impact of seven different defects. Six belong to other criteria: unprotected resync, role taken from a header, tests that miss the core, CI that runs no tests, a static health check and missing timeouts.
- **The audit-log claim:**
  - It belongs to SE-08, but SE-08 is medium while PR-11, its related impact, is high.
  - The report notes that the defect's highest severity comes from the related criterion.
- **The backup defect (D-NO-BACKUP)** has PR-18 as primary and PR-11 and PR-20 as related. In v0.4, those three were three findings.
- **SE-02 holds two independent defects:** an unprotected endpoint, and a role taken from a header.
- **Refusals (5).** Declarations on PR-07, PR-13, OP-06 and SE-12, which are gaps in this run, not findings. Refusing these is correct: a gap is not a defect.
- **Partly attributed (8).** Findings that cite supporting evidence they attribute to no declaration. The clearest is PR-18 citing the README claim as context.
  - These findings are not counted again.
  - The report says the count may be low by up to 8. The bound is loose because assessors cite context evidence.
- **The assessor filed three challenges:**
  - PR-01 is compound: suite exists vs suite passes.
  - SE-13 is ambiguous about platform-terminated TLS.
  - OP-06 applicability: rollback is a consequence of having no deployment.

## What this run changed in the engine before release

The first evaluation of this unedited assessment, under the draft counting rules, reported **23 defects for 15 findings**. That is inflation, the failure this release exists to prevent. Three causes, all fixed and covered by tests in `tests/test_v22_finding_integrity.py`:

1. **Counting twice.** A finding already in a declared defect was counted again as its own defect whenever it cited evidence it had not attributed.
   - Now it is listed as *partly attributed* and not counted again.
   - Test: `test_supporting_evidence_on_a_primary_does_not_create_a_second_defect`.
2. **A related-impact check that was too narrow.** It compared against the primary's declared locators instead of all the evidence the primary outcome kept. That refused PR-20 → D-NO-BACKUP and PR-11 → D-NO-AUDIT-LOG, both of which cite evidence their primary rests on.
3. **Owner declarations refused for lenses.** The assessor answered AR-08, the owner. Only its lens PR-15 is in a production-readiness run, so the declaration was refused as "not reported".
   - Test: `test_a_declaration_on_an_owner_applies_to_its_lens_when_the_owner_is_not_in_the_run`.

The assessment was not edited to fit the engine. The engine was corrected, and the same file re-evaluated.

## What it does not show

- **Whether the 14 defects are the right grouping.** That needs adjudication. The 2026-12-r2 form asks `same_defect_as` for 2.1.0's criteria.
- **Whether another assessor would group the same way.** That needs an assessor of another family.
- **Whether an assessor who never saw a brief written by this engine's author would understand the rule.**
