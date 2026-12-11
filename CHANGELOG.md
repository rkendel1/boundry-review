# Changelog

## 0.4.0: calibration governance and standard integrity

Library `durable-representation@2.1.0` (default; 2.0.0 and 1.1.0 unchanged beside it).

**Fixed**

- **AI-06.** It treated having tools as delegating work, and rejected a correct not_applicable. It is retired in favour of AI-17, which applies when the new `delegates_work` predicate holds.
- **`requirements*.txt` classification.** It was classified as a document. File classification is now library data (`[[path_kinds]]`), so older libraries keep their classifier.

**Owner's decisions applied (2.1.0)**

- **AI applicability.** Not detecting AI is unknown, not "absent" (`undetected_is_unknown`).
- **Backups** are split by who provides them:
  - PR-18, application;
  - PR-19, infrastructure, scope `external`: never refuted from a repository;
  - PR-20, documented procedure;
  - PR-17 (restore) is unchanged.
- **Provisional gates.** FR-03, PR-01 and DX-01 are provisional gates, shown as such everywhere. PR-01 and DX-01 apply with source code.
- **Distribution** is split into public source, public release, published package and internal only. Unknown stays unknown.

**Standard review**

- Ten assessor challenges dispositioned (`docs/calibration/challenge-dispositions-2026-12.md`).
- Eight compound criteria reviewed (`docs/calibration/compound-review-2026-12.md`). These split, with lineage:
  - AI-01 → AI-20, AI-21
  - AI-12 → AI-18, AI-19
  - AR-02 → AR-10, AR-11
  - SE-11 → SE-13, SE-14

**Governance**

- `packet`: deterministic, blinded adjudication packets.
- `adjudication`: validates human, attested-independent records.
- `ledger`: append-only, hash-chained record of calibration events, checked against git.
- `agreement --ground-truth --ledger`, assessor `family`, and independence warnings.

**Engine**

- scope `external`;
- `gate_status`;
- `compound_review`;
- an assessor's evidenced not_applicable settles applicability the rules cannot (2.1 flag);
- new predicates.

**Baselines**

- `tests/fixtures/store-v0.3` (engine 0.3.0, library 2.0.0) replays unchanged.

## 0.3.0: criteria calibration and evaluation validity

Library 2.0.0:
- ownership and lenses, applicability predicates, formal status semantics, outcome criteria, assessor challenges;
- label status (draft / disputed / adjudicated);
- the 2026-12-v2 experiment packet, with the Claude leg.

## 0.2.0: trustworthiness

Evidence provenance, replay, scope reasons, store integrity, the calibration pilot.

## 0.1.0

CLI engine, standard 1.x, seven disciplines, history store.
