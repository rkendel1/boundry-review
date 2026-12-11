# Comparison: `20261211T164118253136Z-25139f` → `20261211T164118432165Z-ff9025`

Overall: UNDETERMINED → UNDETERMINED

> Warning: standard changed 1.1.0 -> 2.0.0: differences may come from the criteria, not the target
> Warning: discipline production-readiness changed 1.1.0 -> 2.0.0
> Warning: discipline security changed 1.1.0 -> 2.0.0

| Discipline | Decision | Coverage |
|---|---|---|
| production-readiness | undetermined → undetermined | 33% → 27% |
| security | undetermined → undetermined | 33% → 20% |

## Resolved (0)

## Regressed (was passing) (1)
- production-readiness/PR-02 Continuous integration runs the tests on every change [high]: implemented → partial

## New findings (1)
- production-readiness/PR-03 Dependency versions are pinned [medium]: unverified → missing

## Still open (1)
- security/SE-04 Dependencies are tracked and updated [medium]: missing → missing

## Newly evaluated (was a gap) (0)

## Lost evidence (now a gap) (2)
- production-readiness/PR-06 Health reflects real readiness [high]: implemented → unverified (gap: not_examined)
- security/SE-09 Vulnerabilities can be reported [low]: missing → missing (gap: applicability_unknown)

## Status or class changed (1)
- security/SE-07 Consequential actions are authorized by the system, not the model [high]: unverified → not_applicable

## Retired criteria (3)

- production-readiness/PR-09 was unverified (gap) → production-readiness/PR-15 unverified (gap), production-readiness/PR-16 unverified (gap), production-readiness/PR-17 unverified (gap). Compound: versioned migrations can be settled from a repository, backups and restores cannot. Split in 2.0.0.
- production-readiness/PR-10 was unverified (gap) → production-readiness/PR-13 unverified (gap), production-readiness/PR-14 unverified (gap). Compound: automated deployment and rollback are separate capabilities. Split in 2.0.0.
- security/SE-06 was unverified (gap) → security/SE-10 unverified (gap), security/SE-11 unverified (gap), security/SE-12 unverified (gap). Compound: classification, encryption and retention are separate controls; assessors disagreed on partial vs missing. Split in 2.0.0.

## Criteria present in only one run

- Only in old: production-readiness/PR-09, production-readiness/PR-10, security/SE-06
- Only in new: production-readiness/PR-13, production-readiness/PR-14, production-readiness/PR-15, production-readiness/PR-16, production-readiness/PR-17, security/SE-10, security/SE-11, security/SE-12
