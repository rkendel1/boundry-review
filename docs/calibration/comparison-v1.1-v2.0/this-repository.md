# Comparison: `20261211T164223874352Z-45e4df` → `20261211T164224147250Z-c84c4f`

Overall: UNDETERMINED → UNDETERMINED

> Warning: standard changed 1.1.0 -> 2.0.0: differences may come from the criteria, not the target
> Warning: discipline architecture changed 1.1.0 -> 2.0.0
> Warning: discipline cx changed 1.1.0 -> 2.0.0
> Warning: discipline dx changed 1.1.0 -> 2.0.0
> Warning: discipline founder changed 1.1.0 -> 2.0.0
> Warning: discipline operations changed 1.1.0 -> 2.0.0
> Warning: discipline production-readiness changed 1.1.0 -> 2.0.0
> Warning: discipline security changed 1.1.0 -> 2.0.0

| Discipline | Decision | Coverage |
|---|---|---|
| architecture | undetermined → undetermined | 0% → 0% |
| cx | undetermined → undetermined | 0% → 0% |
| dx | undetermined → undetermined | 40% → 10% |
| founder | undetermined → undetermined | 9% → 10% |
| operations | undetermined → undetermined | 11% → 0% |
| production-readiness | undetermined → undetermined | 33% → 23% |
| security | undetermined → undetermined | 33% → 11% |

## Resolved (0)

## Regressed (was passing) (0)

## New findings (0)

## Still open (0)

## Newly evaluated (was a gap) (0)

## Lost evidence (now a gap) (4)
- dx/DX-05 License is declared [high]: missing → missing (gap: applicability_unknown)
- dx/DX-07 Releases are versioned with a change record [medium]: missing → missing (gap: applicability_unknown)
- dx/DX-10 Contribution path is defined [low]: missing → missing (gap: applicability_unknown)
- security/SE-09 Vulnerabilities can be reported [low]: missing → missing (gap: applicability_unknown)

## Status or class changed (5)
- founder/FR-03 Value survives without the model [high, gate]: unverified → not_applicable
- production-readiness/PR-03 Dependency versions are pinned [medium]: implemented → not_applicable
- production-readiness/PR-12 Dependencies have no known critical vulnerabilities [high]: unverified → not_applicable
- security/SE-04 Dependencies are tracked and updated [medium]: missing → not_applicable
- security/SE-07 Consequential actions are authorized by the system, not the model [high]: unverified → not_applicable

## Retired criteria (7)

- cx/CX-04 was unverified (gap) → cx/CX-10 unverified (gap), cx/CX-11 unverified (gap), cx/CX-12 not_applicable (not_applicable). Compound: pricing, data handling and automated-action transparency are separate. Split in 2.0.0.
- cx/CX-09 was unverified (gap) → cx/CX-13 unverified (gap), cx/CX-14 unverified (gap), cx/CX-15 unverified (gap). Compound: support, data export and cancellation are separate capabilities. Split in 2.0.0.
- operations/OP-03 was unverified (gap) → operations/OP-10 unverified (gap), operations/OP-11 unverified (gap). Compound: runbooks can be in the repository, a named on-call owner cannot. Split in 2.0.0.
- operations/OP-09 was partial (finding) → operations/OP-12 unverified (gap). Measured the number of git authors, which fails every solo project permanently and says nothing about whether operating knowledge is written down.
- production-readiness/PR-09 was unverified (gap) → production-readiness/PR-15 unverified (gap), production-readiness/PR-16 unverified (gap), production-readiness/PR-17 unverified (gap). Compound: versioned migrations can be settled from a repository, backups and restores cannot. Split in 2.0.0.
- production-readiness/PR-10 was unverified (gap) → production-readiness/PR-13 unverified (gap), production-readiness/PR-14 unverified (gap). Compound: automated deployment and rollback are separate capabilities. Split in 2.0.0.
- security/SE-06 was unverified (gap) → security/SE-10 unverified (gap), security/SE-11 unverified (gap), security/SE-12 unverified (gap). Compound: classification, encryption and retention are separate controls; assessors disagreed on partial vs missing. Split in 2.0.0.

## Criteria present in only one run

- Only in old: cx/CX-04, cx/CX-09, operations/OP-03, operations/OP-09, production-readiness/PR-09, production-readiness/PR-10, security/SE-06
- Only in new: cx/CX-10, cx/CX-11, cx/CX-12, cx/CX-13, cx/CX-14, cx/CX-15, operations/OP-10, operations/OP-11, operations/OP-12, production-readiness/PR-13, production-readiness/PR-14, production-readiness/PR-15, production-readiness/PR-16, production-readiness/PR-17, security/SE-10, security/SE-11, security/SE-12
