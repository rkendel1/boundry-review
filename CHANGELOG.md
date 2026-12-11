# Changelog

## 0.5.0: finding integrity and independent validation

Library `durable-representation@2.2.0` (default). 2.1.0, 2.0.0 and 1.1.0 are unchanged beside it.

**Fixed**

- **PR-18 / PR-11 double count.** One false backup claim was two findings (PR-18 `contradicted` and PR-11 `contradicted`), because PR-18's procedure contradicted the standard's own claim-versus-capability rule. 2.2.0 reports the capability under PR-18 and the claim under PR-11, declared as one defect.
- **DX-05** concluded `missing` from a missing LICENSE file alone. It now also reads manifest license fields and the README, and asks whether terms are stated, not whether use is legal.
- **DX-10 and SE-09** treated absence from the repository as absence. A platform can supply both, so their scope is `external`.

**Added**

- **Defect identity** (`[semantics] defect_identity`, `src/boundry_review/defects.py`).
  - Assessors declare which findings are one underlying defect.
  - The engine verifies each declaration against the cited evidence and refuses any it cannot ground.
  - Reports count defects once, list every affected criterion, and list evidence shared across separate defects without merging.
  - No status, class, gate or decision changes.
- **Adjudication.**
  - New attestation `not_standards_author`.
  - Required `conflicts_of_interest`.
  - A rationale for every label, and evidence for every answer except `undeterminable`.
  - Optional `same_defect_as`.
- **Round 2026-12-r2 packets** (ledger entries 9 and 10) supersede round 2026-12, which was never sent.
- **`calibration/experiments/2026-12-v0.4/run_openai.py`:** the OpenAI leg as an exact, deterministic API request. Attempted; refused for lack of credits.
- **Replay compares defect groupings** for runs that record them.

**Tests**

- `test_v22_finding_integrity.py`: the five adversarial cases, the ways a declaration is refused, version isolation, and CI coverage of every shipped library.
- `test_v22_distribution.py`: public source, public package, internal software, explicit license.
- `test_v04_reproducibility.py`: a store recorded by engine 0.4.0 with 2.1.0 replays unchanged.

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
