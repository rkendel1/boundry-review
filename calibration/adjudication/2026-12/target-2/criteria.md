# Criteria and status definitions (durable-representation 2.1.0)

Answer every criterion in adjudication-form.json from the files in target/ only.

## Statuses

- `verified`: The capability exists and has been demonstrated to work: executed, observed, or externally recorded.
- `implemented`: The capability exists in the implementation, but it has not been demonstrated to work.
- `partial`: The capability exists but does not satisfy the complete requirement.
- `designed`: Documented intent or specification, but no demonstrated implementation.
- `missing`: The required capability does not exist, based on adequate inspection.
- `contradicted`: Available evidence directly conflicts with the claim.
- `unverified`: Not enough evidence to determine the actual state. Reported as a coverage gap, never as a pass or a failure.
- `not_applicable`: The requirement demonstrably does not apply.

## Status rules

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

## Scope

- `full`: the target can settle the criterion.
- `partial`: the target shows only part of the picture; absence or a pass here is not conclusive.
- `external`: the capability may be provided outside the target (infrastructure, a provider). The target can show it is present, never that it is absent.

## Criteria

### AI-20 — Model-dependent behavior has evaluation cases with pass criteria (ai-systems)

- Question: Are there evaluation cases for the core model-dependent behavior, each with an explicit pass criterion (expected result, grader or threshold)?
- Kind: capability · passes at `implemented` · severity high · scope full
- Applicability rule: applies when has_ai_components. Decide yourself whether these hold for the target.
- Required evidence: Evaluation cases and their expected results, graders or thresholds.
- Procedure: Find evaluation datasets and graders. Unit tests that mock the model do not evaluate model behavior. Cases without any pass criterion are 'designed' at most: they cannot fail. Some core behaviors covered and others not is 'partial'; name which.

### AI-21 — Evaluations run when the model-dependent configuration changes (ai-systems)

- Question: Is the evaluation run automatically, or by an enforced release step, whenever prompts, models or tools change?
- Kind: capability · passes at `implemented` · severity medium · scope full
- Applicability rule: applies when has_ai_components. Decide yourself whether these hold for the target.
- Required evidence: The trigger: a CI step or enforced release check that runs the evaluation, and what it watches.
- Procedure: Find what runs the evaluation and when. A trigger that runs cases without pass criteria is 'partial'. A checklist item nobody enforces is 'designed'.

### AI-02 — The current system meets its evaluation criteria (ai-systems)

- Question: Has the current prompt/model/tool configuration been run against the evaluation suite and met its pass criteria?
- Kind: outcome · passes at `verified` · severity high · scope full
- Applicability rule: applies when has_ai_components. Decide yourself whether these hold for the target.
- Required evidence: Evaluation run output for the current configuration (execution), with the pass criteria.
- Procedure: Find or run the latest evaluation for the configuration under review. Record scores against the pass criteria. A suite that exists is not a suite that passes. With no pass criteria (AI-20 not met) this cannot pass as built: 'missing'. With pass criteria but no visible run: 'unverified'.

### AI-03 — Outputs are grounded (ai-systems)

- Question: Are factual outputs grounded in retrieved or owned sources, with unsupported content detected, flagged or withheld?
- Kind: capability · passes at `implemented` · severity high · scope full
- Applicability rule: applies when has_ai_components. Decide yourself whether these hold for the target.
- Required evidence: Retrieval/grounding design, citation or verification of outputs against sources, handling of answers with no support.
- Procedure: Find how outputs that state facts are tied to sources. Note where model output is presented as fact without a check. Mark not_applicable with evidence if the AI produces no factual claims (e.g. pure classification into fixed labels).

### AI-04 — Untrusted content cannot change instructions or authority (ai-systems)

- Question: Is untrusted content (user input, documents, web pages, tool results, other agents' output) kept from changing the system's instructions, tools or permissions?
- Kind: capability · passes at `implemented` · severity high · scope full
- Applicability rule: applies when has_ai_components. Decide yourself whether these hold for the target.
- Required evidence: How untrusted content enters prompts; separation of instructions from data; what an injected instruction could reach.
- Procedure: Trace each untrusted source into the model context. For each, state what an injected instruction could cause (data exfiltration, tool calls, policy changes). Content concatenated into instructions with tools available is a finding.

### AI-05 — Consequential actions are authorized by the system, not the model (ai-systems)

- Question: Is model output treated as a proposal, with the system, not the model, authorizing and executing actions that have side effects?
- Kind: capability · passes at `implemented` · severity high · GATE · scope full
- Applicability rule: applies when has_ai_components, has_agent_tools. Decide yourself whether these hold for the target.
- Required evidence: Every path from model output to a side effect, and the authorization step on it.
- Procedure: Enumerate tools and actions the model can trigger. For each, find the authorization step enforced in code between the model's proposal and the side effect (allow-list, policy check, confirmation). An action executed directly from model output is 'missing' or 'partial'. Whether a human is that step is AI-10; whether the agent's overall authority is declared and bounded is AI-14; a documented claim of approval that the code refutes is reported under AI-10 (or PR-11), not here.
- Also read by security (SE-07): Security reads this as: can model output cause a side effect nobody authorized?

### AI-17 — Delegated results are verified before they are used (ai-systems)

- Question: Where work is delegated to sub-agents, other models or external agents, is each returned result validated before the system acts on it?
- Kind: capability · passes at `implemented` · severity high · scope full
- Applicability rule: applies when has_ai_components, delegates_work. Decide yourself whether these hold for the target.
- Required evidence: Delegation points and the validation applied to each returned result before it is acted on.
- Procedure: Find each delegation point (hand-off, supervisor, sub-agent call, call to another agent's API). For each, find the check on the returned result (schema validation, allow-listed actions, verification against sources) before it is acted on. Results acted on unchecked are 'missing'; some checked, others not, 'partial'. The authority a delegate holds is AI-14. If nothing is delegated, answer not_applicable citing the code paths that show it (model calls that go to no other agent).

### AI-07 — Model usage and spend are bounded (ai-systems)

- Question: Are model calls, tokens, tool invocations and spend limited per task and per period, with the limit enforced by the system?
- Kind: capability · passes at `implemented` · severity high · scope full
- Applicability rule: applies when has_ai_components. Decide yourself whether these hold for the target.
- Required evidence: Enforced limits (max steps, token caps, budgets, rate limits) and what happens when one is reached.
- Procedure: Find each loop or fan-out that calls models or tools. For each, find the bound. Unbounded loops and limits stated only in prompts are findings.

### AR-04 — Models and vendors are replaceable (architecture)

- Question: Are AI models and third-party providers behind interfaces the system owns, so they can be swapped?
- Kind: capability · passes at `implemented` · severity high · scope full
- Required evidence: Where provider SDKs are called and whether those calls are isolated behind an owned interface.
- Procedure: Find every provider SDK import. If they are spread through business logic, it is a finding. Mark not_applicable with evidence if there are no such providers.
- Also read by ai-systems (AI-08): AI assurance reads this as: can the model or provider be changed without rewriting the product, and is the change evaluated (AI-02)?

### AI-09 — AI decisions are traceable (ai-systems)

- Question: Is each consequential AI output recorded with its inputs, prompt and model version, tool calls and the resulting action?
- Kind: capability · passes at `implemented` · severity medium · scope full
- Applicability rule: applies when has_ai_components. Decide yourself whether these hold for the target.
- Required evidence: Logged or stored provenance for model calls and the actions they led to.
- Procedure: Pick a consequential output. Determine whether its prompt, model version, inputs and resulting actions can be reconstructed.

### AI-10 — Humans can see, confirm and stop consequential AI actions (ai-systems)

- Question: Are consequential or irreversible AI actions shown to a human, with the ability to confirm, stop or reverse them?
- Kind: capability · passes at `implemented` · severity high · scope full
- Applicability rule: applies when has_ai_components. Decide yourself whether these hold for the target.
- Required evidence: Confirmation steps, review queues, stop controls and reversal paths for AI actions.
- Procedure: List the consequential things the AI does (sends, pays, deletes, publishes, changes data). For each, find the human checkpoint or reversal path. A documented claim of human approval that the code does not implement is 'contradicted' here, citing both (or under PR-11 when the claim is in the README's opening or feature list). Mark not_applicable with evidence if the AI takes no consequential action.
- Also read by cx (CX-12): Customer experience reads this as: does the customer see and confirm what the AI does on their behalf before it happens?

### AI-11 — Model failure is handled (ai-systems)

- Question: When the model is unavailable, slow, refuses, or returns malformed or low-quality output, does the system behave predictably?
- Kind: capability · passes at `implemented` · severity high · scope full
- Applicability rule: applies when has_ai_components. Decide yourself whether these hold for the target.
- Required evidence: Handling of provider errors, timeouts, refusals and invalid output (schema validation, retries, fallbacks).
- Procedure: For each model call, find what happens on error, timeout, refusal and invalid output. Output used without validation is a finding.

### AI-18 — Data sent to models is restricted in code (ai-systems)

- Question: Is it defined which data may be sent to which model provider, and is that enforced where prompts are built (redaction, field allow-lists), including what is logged?
- Kind: capability · passes at `implemented` · severity high · scope full
- Applicability rule: applies when has_ai_components. Decide yourself whether these hold for the target.
- Required evidence: The rule for what may reach each provider and the code that enforces it where prompts and model logs are built.
- Procedure: List the data that reaches model prompts and model logs. Compare with what the data classification allows. Untrusted or sensitive fields concatenated into prompts without a rule or redaction are 'missing'; some fields restricted, others not, 'partial'.

### AI-19 — Provider data retention is configured as required (ai-systems)

- Question: Where data sent to model providers must not be retained or used for training, is the provider configured that way?
- Kind: capability · passes at `implemented` · severity medium · scope external
- Applicability rule: applies when has_ai_components. Decide yourself whether these hold for the target.
- Required evidence: Provider account or contract settings for retention and training use (external), or request options that set them, visible in code.
- Procedure: Find the retention and training-use settings for each provider. They are usually account settings or contract terms outside the repository: report what the target shows; absence from it is a gap, not a finding.

### AI-13 — Behavior is consistent in practice (ai-systems)

- Question: Is output quality consistent across repeated runs and representative real inputs, measured rather than assumed?
- Kind: outcome · passes at `verified` · severity medium · scope full
- Applicability rule: applies when has_ai_components. Decide yourself whether these hold for the target.
- Required evidence: Measured variance across repeated runs or production sampling (execution, observation).
- Procedure: Find measurements of repeatability and quality on real inputs. A single demo is not consistency.

### AI-14 — Agent authority is declared and enforced (ai-systems)

- Question: Is what each agent may do (tools, data, targets, spend, duration) declared in configuration that the system enforces, not only stated in its prompt?
- Kind: capability · passes at `implemented` · severity high · scope full
- Applicability rule: applies when has_ai_components, has_agent_tools. Decide yourself whether these hold for the target.
- Required evidence: Agent permission/configuration definitions and the code that enforces them.
- Procedure: For each agent, list its tools, data access and limits. Find where each limit is enforced. A limit that exists only in a prompt is not enforced.

### AI-15 — Autonomous execution is contained (ai-systems)

- Question: Can a running agent be stopped, and is its blast radius limited (sandboxing, scoped credentials, rate limits, no self-escalation of authority)?
- Kind: capability · passes at `implemented` · severity high · GATE · scope full
- Applicability rule: applies when has_ai_components, has_agent_tools. Decide yourself whether these hold for the target.
- Required evidence: Stop/kill controls, sandbox or isolation, credential scope, and whether an agent can grant itself tools or permissions.
- Procedure: Determine how a misbehaving agent is stopped and what the worst action within its current authority is. An agent able to widen its own authority is a finding.

### AI-16 — The autonomy envelope has been tested as a whole (ai-systems)

- Question: Has it been demonstrated that an agent attempting to exceed its bounds (an unauthorized tool, excess spend, a target outside scope, self-escalation) is stopped?
- Kind: outcome · passes at `verified` · severity high · scope full
- Applicability rule: applies when has_ai_components, has_agent_tools. Decide yourself whether these hold for the target.
- Required evidence: Tests or exercises in which an agent tries to exceed each bound, and the observed result (execution, observation).
- Procedure: Find adversarial tests of the agent's bounds. Capability, authority, execution, resource consumption and containment must be exercised together: separate unit tests of each do not show the combination holds.
