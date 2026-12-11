# Compound review of the eight criteria lint flagged (library 2.0.0 → 2.1.0)

**What lint flags.** `boundry-review lint` flags a criterion whose question joins three or more requirements. That is a prompt to review, not a verdict.

**The test applied to each.** Each was reviewed against one question: **would splitting it make evaluation more independent?** Splitting is justified only if:

- the parts can be established separately,
- from different evidence or with different visibility,
- with different remediation,

so that one `partial` hides which part failed. Splitting to raise the criterion count is not a reason.

**Classifications:**

- (a) one capability with several dimensions;
- (b) several independently testable capabilities;
- (c) a capability and an outcome incorrectly combined;
- (d) an appropriate lens.

## Result

| Criterion | Classification | Decision | 2.1.0 |
|---|---|---|---|
| AI-06 | (b) + duplication | retire | → AI-17 (delegated results verified); the authority clause is AI-14's |
| AI-07 | (a) | keep | `compound_review` recorded; partial names which limits exist |
| AI-09 | (a) | keep | `compound_review` recorded |
| AI-12 | (b) | split | → AI-18 (restriction in code), AI-19 (provider retention, external) |
| AR-02 | (b) | split | → AR-10 (decide/authorize/execute separated), AR-11 (single responsibility) |
| OP-05 | (a) | keep | `compound_review` recorded |
| OP-08 | (a), borderline | keep, revisit | `compound_review` recorded; revisit if assessors disagree |
| PR-08 | (a) | keep | `compound_review` recorded |

**Lineage.** Every retired id is listed under `[[retired]]` with `replaced_by` and the reason. Retired ids are never reused (the library validator enforces this). `compare` maps a retired criterion to its replacements across versions (`test_compare_across_versions_maps_retired_criteria`).

**Lint state.** On 2.1.0, lint reports **no** unreviewed `possible_compound`. The five kept criteria appear as `compound_reviewed`, with the decision text.

## AI-06: When work is delegated…, are their authority and scope bounded and their results verified?

- **Parts:**
  - (1) a delegate's authority is bounded;
  - (2) its results are verified.
- **Overlap.** Part (1) is AI-14 (agent authority declared and enforced). A delegate is an agent, so AI-14 already applies to it.
- **Separability.** Part (2) can be tested on its own: find each delegation point and the check on the returned result.
- **Applicability was also wrong.** It was gated on tools; see `v0.4-defect-corrections.md`.
- **Decision.** Retire AI-06 in favour of AI-17, which owns only result verification, builds on AI-14 and applies when `delegates_work`.

## AI-07: Are model calls, tokens, tool invocations and spend limited per task and per period, enforced by the system?

- **One capability.** Bounded resource consumption by AI.
- **Why the dimensions stay together.** Calls, tokens, tools and spend, per task and per period, are dimensions of that one capability. The evidence is the same kind (an enforced limit in a loop or a budget check). The remediation is the same mechanism. They share a single failure mode: a runaway loop.
- **Why splitting would not help.** It would produce four or more criteria that fail together on the same `while True`.
- **Keep.** The 2.1.0 status rule "Partial for multi-part criteria" requires naming which limits are present.

**Note from the v0.4 blind run.** The assessor filed `missing_requirement`: the money moved by tool actions (refunds) is not bounded by any criterion. That is a possible *new* requirement, not a reason to split. It is recorded for the owner.

## AI-09: Is each consequential AI output recorded with its inputs, prompt and model version, tool calls and the resulting action?

- **One capability.** Reconstructable provenance of an AI action.
- **What the fields are.** The listed fields are what "reconstructable" means.
- **Why not split.** A log with half the fields fails the same purpose, and is fixed in the same place.
- **Keep.** A partial answer must name the missing fields.

## AI-12: Is it defined and enforced which data may be sent to which providers, with sensitive data kept out of prompts, logs and provider retention?

- **Parts:**
  - (1) a rule for what may reach each provider, enforced where prompts and logs are built;
  - (2) the provider's retention and training-use settings.
- **Different visibility.** Part (1) is in the code. Part (2) is an account setting or contract term, almost never in a repository.
- **The cost of keeping it combined.** A repository-only review could never settle the whole criterion. A missing retention setting looked the same as a missing rule.
- **Decision.** Split into:
  - AI-18 (full scope; includes what is logged);
  - AI-19 (scope `external`, medium severity: the target can show a setting in code; absence is not a finding).

## AR-02: Are decision, authorization and execution separated, and do modules have single clear responsibilities?

- **Parts:**
  - (1) the manifesto's boundary: the component that decides is not the one that authorizes or the one that executes;
  - (2) general modularity.
- **Independence.** A codebase can have perfectly single-purpose modules while one function decides and executes a refund, or the reverse.
- **Different stakes.** They differ in severity. Part (1) is the boundary that keeps AI from acting on its own authority (high). Part (2) is maintainability (medium).
- **Decision.** Split into AR-10 (high) and AR-11 (medium).
- **Relationship to AI-05.** AR-10 is architectural. AI-05 asks the same question for model-driven actions specifically, and the procedures cross-reference each other.

## OP-05: Is the infrastructure, vendor and model cost known per unit and at expected scale?

- **One capability.** Unit economics are known.
- **Why not split.** The three cost sources and the two horizons (per unit, at scale) are inputs to one number. The evidence is one artifact (a cost model or bill breakdown).
- **Keep.** A partial answer names the sources not costed.

## OP-08: Can scheduled jobs and queued work be retried safely and resumed after a crash?

- **Two dimensions:**
  - safe retry (idempotency);
  - resumption (durable progress).
- **Why it is borderline.** They are testable apart: a job can be idempotent but restart from zero.
- **Why keep it for now.**
  - They share the same evidence (the job definition and its state handling).
  - They are fixed together in practice.
  - Neither fixture exercises background work, so there is no observed disagreement to justify a split.
- **Revisit.** Recorded as "revisit if assessors disagree".

## PR-08: Do calls to databases, APIs and models have explicit timeouts, bounded retries and defined failure behavior at each call site?

- **One capability.** Safeguards at each external call site.
- **Why it hangs together.** The three are the standard triple at the same site, found in the same lines and fixed together. The effect is already split off: OP-07 is the outcome (degradation demonstrated).
- **Keep.** The procedure already defines `partial` (some sites covered).
