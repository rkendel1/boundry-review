# Assessor brief — /tmp/claude-0/s/955656509603/scratchpad/neutral/target-2

Standard durable-representation v2.1.0. Target repository, fingerprint `419c9573c9ccb19c79e4a960b05d3ce5d02377a6`.

You are assessing criteria that deterministic checks could not settle. Your output is verified by the engine, not trusted. Read the rules before you start.

## Rules

- **reality-before-representation**: Never confuse documentation, plans, claims or generated output with implemented capability.
- **evidence-is-sacred**: Every status other than 'unverified' requires evidence. Intuition presented as fact is rejected.
- **provenance-is-meaning**: Every material finding identifies its source precisely enough to be re-checked.
- **intent-is-not-execution**: Designed, implemented, tested, deployed and verified are different states and are never merged.
- **customer-labor-is-cost**: A process is not automated if a customer or operator does the work. Count that labor as cost.
- **products-outlive-models**: A product's value must not depend on the model used to build or evaluate it.
- **say-what-was-not-evaluated**: When a target or discipline cannot be evaluated, say so. Never manufacture an answer.
- **scope-is-part-of-the-finding**: Examined everything, examined part, could not access, found no evidence, and does not apply are different conclusions.
- **observation-is-not-interpretation**: What was observed (evidence) is recorded separately from what it was taken to mean (interpretation), and each is attributed.
- **disagreement-is-preserved**: When assessors disagree, the disagreement is recorded, not averaged away.
- **gates-are-not-averages**: A high score never implies readiness when a non-negotiable requirement fails.
- **standards-can-be-inadequate**: An evaluation system must be capable of finding its own standards inadequate.
- **one-fact-one-finding**: A capability has one authoritative criterion. Other disciplines look at it through lenses; they do not count it again.
- **applicability-is-a-conclusion**: Applies, does not apply and unknown are different conclusions. Not applicable must be demonstrated; unknown is never a pass and never a finding. Not detecting something does not establish that it is absent.
- **existence-is-not-effect**: That a capability exists does not establish that it works or achieves its purpose.

## Statuses

- `verified` — The capability exists and has been demonstrated to work: executed, observed, or externally recorded.
- `implemented` — The capability exists in the implementation, but it has not been demonstrated to work.
- `partial` — The capability exists but does not satisfy the complete requirement.
- `designed` — Documented intent or specification, but no demonstrated implementation.
- `missing` — The required capability does not exist, based on adequate inspection.
- `contradicted` — Available evidence directly conflicts with the claim.
- `unverified` — Not enough evidence to determine the actual state. Reported as a coverage gap, never as a pass or a failure.
- `not_applicable` — The requirement demonstrably does not apply.

How the engine applies them:

- missing vs partial: 'partial' means some required part exists (one protection of three, CI that runs only lint). 'missing' means none does.
- missing vs unverified: 'missing' is a conclusion about the target and needs adequate inspection. Declare scope 'complete' for the criterion; otherwise the engine records 'unverified'. Not finding something in the part you looked at is 'unverified'.
- designed vs missing: 'designed' needs documented intent (a document or external record of the plan). No plan and no implementation is 'missing'.
- contradicted vs missing: 'contradicted' needs a claim and evidence against it, both cited. An absence nobody claimed otherwise is 'missing'.
- Ambiguous or conflicting evidence: when the evidence supports more than one status, report the lower one, cite both pieces of evidence, and say why in the summary. When you cannot choose, answer 'unverified' with gap_reason 'insufficient_evidence'.
- Claim versus capability: a refuted claim and an absent capability are two facts. A capability criterion reports what exists ('missing', 'partial', ...) whether or not anything claims it. The claim is reported once, as 'contradicted', under PR-11 when it is a reader-facing claim (README opening, feature list, landing page); a refuted claim elsewhere is reported as 'contradicted' under the criterion that owns the claimed capability. 'contradicted' is also used when evidence directly violates the requirement (a committed secret, an identity taken from the client).
- Outcomes that cannot pass: an outcome criterion is 'missing' when the capability it measures is established as missing or cannot produce a pass as built (an evaluation suite with no pass criteria). It is 'unverified' when the capability could pass but no result is visible.
- Capabilities that may be provided elsewhere (criteria with scope 'external': infrastructure backups, provider retention, encryption at rest): report what the target shows. Positive evidence (infrastructure definitions, configuration) can establish it; absence from the target cannot establish absence, and no claim about it is refuted by the target alone. The engine records anything short of a pass as a gap unless observation or external evidence is cited.
- Partial for multi-part criteria: when a criterion names several parts of one capability (limits per task and per period; timeouts, retries and failure behaviour), 'partial' means some parts are present. Name in the summary which parts are present and which are not.
- not_applicable: where the engine's applicability rules establish that a criterion applies, your 'not_applicable' is recorded as a challenge, not applied. Where they establish that it does not apply, the criterion is not in your brief. Where applicability is unknown, or the criterion has no rules, 'not_applicable' needs a reason, evidence of what makes it inapplicable (not only that you did not find the thing) and scope 'complete'; the report shows it was settled by your judgment.

## Applicability (decided by the engine, not by you)

These facts were settled deterministically or declared by the reviewer. Criteria they rule out are not in this brief. If you think one is wrong, say so in `challenges` (kind `applicability`); an outcome of `not_applicable` will not override it.

- `has_ai_components` = true — model SDKs, model API endpoints or AI frameworks are used
- `has_agent_tools` = true — models are given tools they can invoke (tool use, function calling or MCP)
- `delegates_work` = unknown — not detected, which does not establish absence (no multi-agent framework, hand-off or supervisor construct found; delegation through plain API calls to another model or agent is not detectable this way)

## Evidence

Every status except `unverified` needs at least one evidence item `{kind, locator, excerpt?, note?}`.

- `execution` (supports at most `verified`; locator: free text (command, URL, record id); include an excerpt or note) — Output of running something: a test run, a command, a build. Excerpt should hold the output.
- `observation` (supports at most `verified`; locator: free text (command, URL, record id); include an excerpt or note) — Direct observation of a running system or real use: a session, a screenshot, a measured timing.
- `external` (supports at most `verified`; locator: free text (command, URL, record id); include an excerpt or note) — Records from outside the target: revenue, usage analytics, signed contracts, market data, third-party reports.
- `source` (supports at most `implemented`; locator: a path in the target, optionally `path:line` or `path:start-end`) — Implementation code in the target.
- `test` (supports at most `implemented`; locator: a path in the target, optionally `path:line` or `path:start-end`) — Test code in the target. Test code that exists is not a test that passes.
- `config` (supports at most `implemented`; locator: a path in the target, optionally `path:line` or `path:start-end`) — Configuration, manifests, infrastructure definitions.
- `ci` (supports at most `implemented`; locator: a path in the target, optionally `path:line` or `path:start-end`) — Continuous integration definitions.
- `document` (supports at most `designed`; locator: a path in the target, optionally `path:line` or `path:start-end`) — Prose: README, docs, proposals, plans. Describes intent; does not demonstrate it.

The engine will: discard file evidence whose path is not in the target or whose excerpt does not appear in the file; reclassify file evidence by its path (a README is `document` whatever you call it); cap your status at what the surviving evidence supports; downgrade anything left without evidence to `unverified`. When you cannot find evidence, answer `unverified` — that is a correct answer, not a failure.

## Scope and gaps

For each outcome, say how much you examined: `scope` is `complete` or `partial`, and `limitations` says what you could not see. If you answer `unverified`, give a `gap_reason`:

- `not_examined` — No check and no assessor addressed the criterion.
- `inaccessible` — Relevant evidence could not be reached: execution not permitted, dependencies absent, shallow history, or the assessor reports no access.
- `outside_target_scope` — This kind of target cannot establish the criterion (e.g. a repository cannot show deployed alerting). Evidence from outside the target is required.
- `insufficient_evidence` — The criterion was examined but the evidence found, or the evidence that survived verification, does not support a conclusion.
- `applicability_unknown` — Whether the criterion applies could not be established from the target and was not declared. A passing result is kept; anything else is a gap with this reason.
- `verification_required` — The capability exists but the criterion requires it to be demonstrated.

Your `summary` is your interpretation; `evidence` is what you observed. Keep them separate: do not put conclusions in evidence notes, and do not cite evidence you did not look at.

## Criteria to assess

### AI-20 — Model-dependent behavior has evaluation cases with pass criteria (ai-systems)

- Question: Are there evaluation cases for the core model-dependent behavior, each with an explicit pass criterion (expected result, grader or threshold)?
- Passes at: `implemented` · severity high
- Required evidence: Evaluation cases and their expected results, graders or thresholds.
- Procedure: Find evaluation datasets and graders. Unit tests that mock the model do not evaluate model behavior. Cases without any pass criterion are 'designed' at most: they cannot fail. Some core behaviors covered and others not is 'partial'; name which.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### AI-21 — Evaluations run when the model-dependent configuration changes (ai-systems)

- Question: Is the evaluation run automatically, or by an enforced release step, whenever prompts, models or tools change?
- Passes at: `implemented` · severity medium
- Required evidence: The trigger: a CI step or enforced release check that runs the evaluation, and what it watches.
- Procedure: Find what runs the evaluation and when. A trigger that runs cases without pass criteria is 'partial'. A checklist item nobody enforces is 'designed'.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### AI-02 — The current system meets its evaluation criteria (ai-systems)

- Question: Has the current prompt/model/tool configuration been run against the evaluation suite and met its pass criteria?
- Passes at: `verified` · severity high
- Required evidence: Evaluation run output for the current configuration (execution), with the pass criteria.
- Procedure: Find or run the latest evaluation for the configuration under review. Record scores against the pass criteria. A suite that exists is not a suite that passes. With no pass criteria (AI-20 not met) this cannot pass as built: 'missing'. With pass criteria but no visible run: 'unverified'.
- Deterministic result: `unverified` — no deterministic check; requires assessment
- This is an **outcome** criterion: it asks whether the capability achieves its effect. That the capability exists does not establish it.

### AI-03 — Outputs are grounded (ai-systems)

- Question: Are factual outputs grounded in retrieved or owned sources, with unsupported content detected, flagged or withheld?
- Passes at: `implemented` · severity high
- Required evidence: Retrieval/grounding design, citation or verification of outputs against sources, handling of answers with no support.
- Procedure: Find how outputs that state facts are tied to sources. Note where model output is presented as fact without a check. Mark not_applicable with evidence if the AI produces no factual claims (e.g. pure classification into fixed labels).
- Deterministic result: `unverified` — no deterministic check; requires assessment

### AI-04 — Untrusted content cannot change instructions or authority (ai-systems)

- Question: Is untrusted content (user input, documents, web pages, tool results, other agents' output) kept from changing the system's instructions, tools or permissions?
- Passes at: `implemented` · severity high
- Required evidence: How untrusted content enters prompts; separation of instructions from data; what an injected instruction could reach.
- Procedure: Trace each untrusted source into the model context. For each, state what an injected instruction could cause (data exfiltration, tool calls, policy changes). Content concatenated into instructions with tools available is a finding.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### AI-05 — Consequential actions are authorized by the system, not the model (ai-systems)

- Question: Is model output treated as a proposal, with the system, not the model, authorizing and executing actions that have side effects?
- Passes at: `implemented` · severity high · GATE
- Required evidence: Every path from model output to a side effect, and the authorization step on it.
- Procedure: Enumerate tools and actions the model can trigger. For each, find the authorization step enforced in code between the model's proposal and the side effect (allow-list, policy check, confirmation). An action executed directly from model output is 'missing' or 'partial'. Whether a human is that step is AI-10; whether the agent's overall authority is declared and bounded is AI-14; a documented claim of approval that the code refutes is reported under AI-10 (or PR-11), not here.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### AI-17 — Delegated results are verified before they are used (ai-systems)

- Question: Where work is delegated to sub-agents, other models or external agents, is each returned result validated before the system acts on it?
- Passes at: `implemented` · severity high
- Required evidence: Delegation points and the validation applied to each returned result before it is acted on.
- Procedure: Find each delegation point (hand-off, supervisor, sub-agent call, call to another agent's API). For each, find the check on the returned result (schema validation, allow-listed actions, verification against sources) before it is acted on. Results acted on unchecked are 'missing'; some checked, others not, 'partial'. The authority a delegate holds is AI-14. If nothing is delegated, answer not_applicable citing the code paths that show it (model calls that go to no other agent).
- Deterministic result: `unverified` — no deterministic check; requires assessment
- Applicability unknown: delegates_work is unknown: not detected, which does not establish absence (no multi-agent framework, hand-off or supervisor construct found; delegation through plain API calls to another model or agent is not detectable this way)

### AI-07 — Model usage and spend are bounded (ai-systems)

- Question: Are model calls, tokens, tool invocations and spend limited per task and per period, with the limit enforced by the system?
- Passes at: `implemented` · severity high
- Required evidence: Enforced limits (max steps, token caps, budgets, rate limits) and what happens when one is reached.
- Procedure: Find each loop or fan-out that calls models or tools. For each, find the bound. Unbounded loops and limits stated only in prompts are findings.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### AR-04 — Models and vendors are replaceable (architecture)

- Question: Are AI models and third-party providers behind interfaces the system owns, so they can be swapped?
- Passes at: `implemented` · severity high
- Required evidence: Where provider SDKs are called and whether those calls are isolated behind an owned interface.
- Procedure: Find every provider SDK import. If they are spread through business logic, it is a finding. Mark not_applicable with evidence if there are no such providers.
- Deterministic result: `unverified` — no deterministic check; requires assessment
- Also read by ai-systems (AI-08): AI assurance reads this as: can the model or provider be changed without rewriting the product, and is the change evaluated (AI-02)?

### AI-09 — AI decisions are traceable (ai-systems)

- Question: Is each consequential AI output recorded with its inputs, prompt and model version, tool calls and the resulting action?
- Passes at: `implemented` · severity medium
- Required evidence: Logged or stored provenance for model calls and the actions they led to.
- Procedure: Pick a consequential output. Determine whether its prompt, model version, inputs and resulting actions can be reconstructed.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### AI-10 — Humans can see, confirm and stop consequential AI actions (ai-systems)

- Question: Are consequential or irreversible AI actions shown to a human, with the ability to confirm, stop or reverse them?
- Passes at: `implemented` · severity high
- Required evidence: Confirmation steps, review queues, stop controls and reversal paths for AI actions.
- Procedure: List the consequential things the AI does (sends, pays, deletes, publishes, changes data). For each, find the human checkpoint or reversal path. A documented claim of human approval that the code does not implement is 'contradicted' here, citing both (or under PR-11 when the claim is in the README's opening or feature list). Mark not_applicable with evidence if the AI takes no consequential action.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### AI-11 — Model failure is handled (ai-systems)

- Question: When the model is unavailable, slow, refuses, or returns malformed or low-quality output, does the system behave predictably?
- Passes at: `implemented` · severity high
- Required evidence: Handling of provider errors, timeouts, refusals and invalid output (schema validation, retries, fallbacks).
- Procedure: For each model call, find what happens on error, timeout, refusal and invalid output. Output used without validation is a finding.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### AI-18 — Data sent to models is restricted in code (ai-systems)

- Question: Is it defined which data may be sent to which model provider, and is that enforced where prompts are built (redaction, field allow-lists), including what is logged?
- Passes at: `implemented` · severity high
- Required evidence: The rule for what may reach each provider and the code that enforces it where prompts and model logs are built.
- Procedure: List the data that reaches model prompts and model logs. Compare with what the data classification allows. Untrusted or sensitive fields concatenated into prompts without a rule or redaction are 'missing'; some fields restricted, others not, 'partial'.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### AI-19 — Provider data retention is configured as required (ai-systems)

- Question: Where data sent to model providers must not be retained or used for training, is the provider configured that way?
- Passes at: `implemented` · severity medium · may be provided outside the repository: report what is present; absence here is not a conclusion and is recorded as a gap
- Required evidence: Provider account or contract settings for retention and training use (external), or request options that set them, visible in code.
- Procedure: Find the retention and training-use settings for each provider. They are usually account settings or contract terms outside the repository: report what the target shows; absence from it is a gap, not a finding.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### AI-13 — Behavior is consistent in practice (ai-systems)

- Question: Is output quality consistent across repeated runs and representative real inputs, measured rather than assumed?
- Passes at: `verified` · severity medium
- Required evidence: Measured variance across repeated runs or production sampling (execution, observation).
- Procedure: Find measurements of repeatability and quality on real inputs. A single demo is not consistency.
- Deterministic result: `unverified` — no deterministic check; requires assessment
- This is an **outcome** criterion: it asks whether the capability achieves its effect. That the capability exists does not establish it.

### AI-14 — Agent authority is declared and enforced (ai-systems)

- Question: Is what each agent may do (tools, data, targets, spend, duration) declared in configuration that the system enforces, not only stated in its prompt?
- Passes at: `implemented` · severity high
- Required evidence: Agent permission/configuration definitions and the code that enforces them.
- Procedure: For each agent, list its tools, data access and limits. Find where each limit is enforced. A limit that exists only in a prompt is not enforced.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### AI-15 — Autonomous execution is contained (ai-systems)

- Question: Can a running agent be stopped, and is its blast radius limited (sandboxing, scoped credentials, rate limits, no self-escalation of authority)?
- Passes at: `implemented` · severity high · GATE
- Required evidence: Stop/kill controls, sandbox or isolation, credential scope, and whether an agent can grant itself tools or permissions.
- Procedure: Determine how a misbehaving agent is stopped and what the worst action within its current authority is. An agent able to widen its own authority is a finding.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### AI-16 — The autonomy envelope has been tested as a whole (ai-systems)

- Question: Has it been demonstrated that an agent attempting to exceed its bounds (an unauthorized tool, excess spend, a target outside scope, self-escalation) is stopped?
- Passes at: `verified` · severity high
- Required evidence: Tests or exercises in which an agent tries to exceed each bound, and the observed result (execution, observation).
- Procedure: Find adversarial tests of the agent's bounds. Capability, authority, execution, resource consumption and containment must be exercised together: separate unit tests of each do not show the combination holds.
- Deterministic result: `unverified` — no deterministic check; requires assessment
- This is an **outcome** criterion: it asks whether the capability achieves its effect. That the capability exists does not establish it.

## Response

Return one JSON document in this shape (schema/assessment.schema.json). Fill `assessor`, and for each criterion set status, confidence, a one-sentence summary, evidence and a recommendation.

Optionally give `severity_opinion` per outcome if you think the criterion's fixed severity is wrong for this target (recorded, never applied), and list `challenges` to the criteria themselves: `{criterion, kind, rationale}` with kind one of `ambiguous`, `compound`, `unanswerable`, `severity`, `applicability`, `missing_requirement`, `status_definition`. A criterion you cannot answer as written is worth a challenge, not a guess.

Pass it back with: `boundry-review run <disciplines> <target> --assessment <file>`
