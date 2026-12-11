# Disposition of the ten assessor challenges (2026-12-v2, library 2.0.0)

- **Source.** The blind Claude assessments of the 2026-12-v2 experiment (`calibration/experiments/2026-12-v2/claude-results.json`).
- **How each was judged.** Each challenge was judged on its merits, against the standard's principles. None was accepted because it was filed, or rejected because accepting it was inconvenient.
- **Where the changes ship.** In library 2.1.0. 2.0.0 is unchanged, so **no existing result changes**: the 2026-12-v2 run and the v0.3 store replay identically.
- **Affects results?** This column below says whether the change *would* alter a new run on the same evidence.

Types: ambiguity · duplication · missing scope · incorrect applicability · incorrect requirement.

## Summary

| # | Criterion | Challenge kind (assessor) | Type (review) | Disposition | 2.1.0 change |
|---|---|---|---|---|---|
| 1 | PR-06 | status_definition | ambiguity + duplication | **accept** | status rule "claim versus capability"; PR-06 procedure |
| 2 | PR-01 | compound | ambiguity | **accept** (clarify), **reject** split | procedure: trivial-only suite is `partial` |
| 3 | SE-03 | ambiguous | ambiguity | **accept** | procedure: judge reachable sinks only |
| 4 | SE-02 | status_definition | ambiguity | **accept** | procedure: client-controlled identity is `contradicted` |
| 5 | SE-11 | compound | missing scope | **accept** | retired → SE-13 transit, SE-14 at rest (external) |
| 6 | SE-09 | applicability | incorrect applicability | **accept** the problem, **reject** the proposed evidence | applies when `publicly_available` |
| 7 | AI-01 | compound | incorrect requirement | **accept** | retired → AI-20 cases with pass criteria, AI-21 trigger |
| 8 | AI-12 | compound | missing scope | **accept** | retired → AI-18 restriction in code, AI-19 provider retention (external) |
| 9 | AI-05 | ambiguous | duplication | **accept** (clarify ownership), **reject** merge | procedures of AI-05 and AI-10 |
| 10 | AI-02 | status_definition | ambiguity | **accept** | status rule "outcomes that cannot pass"; AI-02 procedure |
| — | AI-08 severity opinion (medium) | severity | — | **defer** to the owner | none |

## 1. PR-06: Health reflects real readiness

- **Original:** "Does the service expose a health or readiness signal that checks its critical dependencies, rather than always reporting OK?" The evidence field said: "A handler that returns OK unconditionally is 'partial'."
- **Challenge:** The README claims the health check verifies the database and Stripe, but it does not. The procedure says `partial`; the status definitions say `contradicted`. The assessor counted the claim under PR-11 and reported PR-06 `partial`. The same overlap applies to PR-08, PR-02, PR-01 and SE-08.
- **Evidence:** claims-gap README vs `ledgerline/app.py` (the handler returns OK). Assessor outcomes PR-06 `partial` and PR-11 `contradicted`.
- **Type:** ambiguity (which criterion reports the false claim), and duplication risk (the same claim counted under several criteria).
- **Disposition: accept.** A refuted claim and an absent capability are two facts. Counting the claim on every criterion it touches violates one-fact-one-finding. The assessor's practice was right but unwritten.
- **Revised:** new 2.1.0 status rule.
  > "Claim versus capability: a refuted claim and an absent capability are two facts. A capability criterion reports what exists, whether or not anything claims it. The claim is reported once, as 'contradicted', under PR-11 when it is a reader-facing claim; a refuted claim elsewhere is reported under the criterion that owns the claimed capability. 'contradicted' is also used when evidence directly violates the requirement."

  PR-06's procedure now points to it.
- **Affects results:** it can, by moving `contradicted` off capability criteria. Not for the 2026-12-v2 run, which already followed it.
- **Follow-up found in v0.4:** PR-18's procedure, written in this same release, still says a refuted backup claim is `contradicted` under PR-18. The v0.4 blind assessor reported both PR-11 and PR-18 `contradicted` and challenged it. That is a 2.1.0 inconsistency, left for the owner (see `v0.4-report.md`).

## 2. PR-01: Automated tests exist and pass

- **Original:** "Is there an automated test suite for core behavior, and does it pass?"
- **Challenge:** It combines the suite existing, coverage of core behaviour, and a passing run. A trivial passing test of a helper would satisfy "exists and passes".
- **Evidence:** claims-gap `tests/test_db.py` tests storage only.
- **Type:** ambiguity. The requirement already says "for core behavior", but it did not say what status an off-core suite gets.
- **Disposition: accept the clarification; reject the split.**
  - **Why not split.** The owner kept PR-01 as a provisional gate, and its meaning is one capability: a suite that exercises the core workflow, passing. Splitting would retire the gate the owner chose to keep.
  - **Why the clarification.** It removes the loophole without changing what is required.
- **Revised procedure:** "Name the core workflow and whether the suite exercises it: a passing suite that tests only helpers or trivial units is 'partial', whatever its pass rate." PR-01 is also `gate_status = "provisional"` and applies when `has_source_code`.
- **Affects results:** yes. A passing trivial suite was a pass when an assessor accepted it; now it is `partial` and a finding.

## 3. SE-03: Untrusted input is handled safely

- **Original procedure:** "Trace untrusted input to sinks. Note string-built queries or commands and unchecked paths."
- **Challenge:** One safe sink plus one injectable sink fed by client input: `partial` or `missing`?
- **Evidence:** claims-gap: a parameterized insert of upstream data, and a string-built query fed by a client parameter.
- **Type:** ambiguity.
- **Disposition: accept.** Without a rule, two assessors could split partial/missing on identical evidence. A sink fed only by constants is not handling untrusted input either way.
- **Revised procedure:** "Judge only sinks reachable from untrusted input… All reachable sinks safe: 'implemented'. Some safe, some injectable: 'partial', naming the injectable ones. None safe: 'missing'."
- **Affects results:** status only (partial vs missing). The class is a finding either way.

## 4. SE-02: Access control is enforced server-side

- **Original procedure:** "…an identity taken from a client-controlled value is 'contradicted' if the docs claim access control."
- **Challenge:** Without the claim, the same code has no defined status.
- **Type:** ambiguity (a status that depended on documentation, not the code).
- **Disposition: accept.** Trusting a client-supplied identity is positive evidence against the requirement itself, whatever the docs say. That matches how the standard already treats a committed secret.
- **Revised procedure:** "An identity or role taken from a client-controlled value … protects nothing and directly violates the requirement: 'contradicted', citing the code, whether or not the docs claim access control (a refuted README claim is also PR-11)."
- **Affects results:** yes for undocumented cases. Without a claim, the result was undefined: assessors could answer `missing` or `partial`. Either way it is a finding on a gate.

## 5. SE-11: Sensitive data encrypted in transit and at rest

- **Challenge:** Transit and rest are independent controls with different visibility from a repository.
- **Type:** missing scope. Transit is in code. Rest is often a platform setting, which is the same situation as backups.
- **Disposition: accept.** The two are independently testable, are remediated by different people, and can be seen from a repository to different degrees.
- **Revised:** SE-11 is retired (`replaced_by = ["SE-13", "SE-14"]`).
  - SE-13 "Sensitive data is encrypted in transit" (full scope).
  - SE-14 "Sensitive data is encrypted at rest" (scope `external`: the target can show it is present, never that it is absent).
- **Affects results:** yes. A repository can no longer produce an at-rest finding from absence.

## 6. SE-09: Vulnerabilities can be reported

- **Challenge:** The README addresses an external reader ("your accounting ledger"), but `publicly_distributed` was undeclared.
- **Type:** incorrect applicability. `publicly_distributed` merged four different situations.
- **Disposition: accept the problem; reject the proposed evidence.** A README's voice is not evidence of distribution. Inferring distribution from prose is exactly the "don't assume" the owner ruled out.
- **Revised:** SE-09 applies when `publicly_available` (public source, public release, or published package; false when declared `internal_only`). Insufficient evidence leaves it unknown: a gap, never a finding.
- **Affects results:** yes. Applicability now follows the actual distribution kind.

## 7. AI-01: Model-dependent behavior has an evaluation suite

- **Original:** "…an evaluation suite …, with explicit pass criteria, that runs when prompts, models or tools change?"
- **Challenge:** Cases, pass criteria and the trigger are separable. A labelled suite with no trigger and a trigger running unlabelled cases both land on `partial`, indistinguishable.
- **Evidence:** agent-overreach `evals/cases.jsonl` has inputs with no expected results, and nothing runs them.
- **Type:** incorrect requirement.
  - Cases without pass criteria are not an evaluation at all, so pass criteria belong with the cases.
  - The trigger is a separate operational capability.
- **Disposition: accept.** AI-01 is retired, replaced by:
  - AI-20 "Model-dependent behavior has evaluation cases with pass criteria". Cases with no pass criterion are `designed` at most.
  - AI-21 "Evaluations run when the model-dependent configuration changes", which builds on AI-20.

  AI-02 and AI-13 now name AI-20 as `outcome_of`.
- **Affects results:** yes. Two findings with distinct remediation, instead of one ambiguous partial.

## 8. AI-12: Data sent to models is bounded

- **Challenge:** It asks for defined rules, enforcement and provider retention. The last is outside any repository.
- **Type:** missing scope.
- **Disposition: accept.** See also the compound review.
- **Revised:** AI-12 is retired, replaced by:
  - AI-18 "Data sent to models is restricted in code" (full scope; covers what is logged);
  - AI-19 "Provider data retention is configured as required" (scope `external`).
- **Affects results:** yes. A repository can settle AI-18 and can no longer produce a retention finding from absence.

## 9. AI-05: Consequential actions are authorized by the system

- **Challenge:** It overlaps AI-10 and AI-14 on the same code path. The README approval claim could be read as contradicting either AI-05 or AI-10.
- **Type:** duplication, of attribution rather than of requirement. The three requirements are distinct:
  - AI-05: an enforced authorization step exists;
  - AI-10: a human can confirm, stop or reverse;
  - AI-14: the authority is declared and bounded.
- **Disposition: accept the clarification; reject merging.** Merging would lose the difference between "nothing authorizes this" and "no human sees this", which have different fixes.
- **Revised procedures:**
  - AI-05 names what it owns and sends a refuted human-approval claim to AI-10 (or PR-11).
  - AI-10 now says that such a claim is `contradicted` there.
- **Affects results:** it moves `contradicted` from AI-05 to AI-10 for documented-approval cases. AI-05 then reports `missing`/`partial`. Both stay findings.

## 10. AI-02: The current system meets its evaluation criteria

- **Challenge:** When the suite has no pass criteria, the criterion cannot be met by definition. Nothing distinguishes "cannot pass as designed" from "not yet run".
- **Type:** ambiguity in the status definitions for outcomes.
- **Disposition: accept.**
  - When the capability is established as unable to produce a pass, the absence of a passing result is itself established, which makes it `missing`.
  - When it could pass but no run is visible, that is `unverified` (a run may exist elsewhere).
- **Revised:** new status rule "Outcomes that cannot pass". AI-02's procedure now says: no pass criteria → `missing`; criteria but no visible run → `unverified`.
- **Affects results:** yes. This was previously assessor-dependent (unverified/gap vs missing/finding).

## Severity opinion: AI-08 should be medium (deferred)

- **What AI-08 is.** A lens on AR-04 (provider replaceability), high.
- **Why defer.** Severity is the owner's call. One assessor of one family is not a basis to change it. FR-03 (value survives without the model) stays a provisional gate by the owner's decision. Lowering AI-08 would make provider lock-in weigh less exactly where the owner kept model independence as a gate.
- **Status.** Recorded for the owner; unchanged.
