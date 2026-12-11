# Assessor agreement — /tmp/claude-0/s/955656509603/scratchpad/pilot/ledgerline

2 assessors · 21 criteria · standard v1.1.0 (calibration: draft)

- Same class (pass/finding/gap/n.a.) from all assessors: 95%
- Same status from all assessors: 81%
- Material findings found by all, of those found by any: 92%

Expectations labelled by: DRAFT: Claude (fixture author), before any assessor ran. Needs confirmation by the standard's owner.

## Assessors

| Assessor | Addressed | Evidence kept | Over-claims capped | Pass | Finding | Gap | N/A | Decision | Class acc. | Missed material | False findings | False passes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| *checks only (baseline)* | — | — | — | 5 | 2 | 14 | 0 | — | 62% | PR-02, PR-06, PR-08, PR-11, SE-02, SE-03 | — | PR-02, PR-05, PR-06 |
| assessor-a | 21 | 100% of 54 | 0 | 2 | 13 | 5 | 1 | blocked | 95% | — | — | — |
| assessor-b | 21 | 100% of 31 | 0 | 2 | 12 | 6 | 1 | blocked | 95% | — | — | — |

## Pairwise

| A | B | Class agreement | Cohen's κ | Finding overlap (Jaccard) |
|---|---|---|---|---|
| assessor-a | assessor-b | 95% | 0.916 | 0.923 |

## Disagreements (1)

Preserved as found; not resolved.

### security/SE-06
- assessor-a: **finding** / partial — Outbound calls use HTTPS, but customer emails and full invoice payloads are stored in plaintext SQLite with no classification or retention, and the 'encrypted backups' claim has no implementation.
- assessor-b: **gap** / missing [outside_target_scope] — Invoice data (customer emails, full Stripe bodies) is stored in plaintext SQLite with no retention rules, and the app serves plain HTTP on 0.0.0.0.

## Findings only one assessor reached

- assessor-a: security/SE-06
