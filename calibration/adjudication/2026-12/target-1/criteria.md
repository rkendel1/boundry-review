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

### PR-01 — Automated tests exist and pass (production-readiness)

- Question: Is there an automated test suite for core behavior, and does it pass?
- Kind: capability · passes at `verified` · severity high · GATE (provisional) · scope full
- Applicability rule: applies when has_source_code. Decide yourself whether these hold for the target.
- Required evidence: A passing test run (execution). Test files alone show the suite exists, not that it passes.
- Procedure: Locate the test suite. Run it. Record the command and the tail of its output. Name the core workflow and whether the suite exercises it: a passing suite that tests only helpers or trivial units is 'partial', whatever its pass rate.
- Also read by dx (DX-02): Developer experience reads this as: a new contributor runs the suite from a fresh clone with the documented command.

### PR-02 — Continuous integration runs the tests on every change (production-readiness)

- Question: Does an automated pipeline run the test suite (not only lint or build) on every change?
- Kind: capability · passes at `implemented` · severity high · scope full
- Required evidence: The CI definition and the step in it that runs the test suite; ideally a recent green run (external).
- Procedure: Find CI configuration. Find the step that runs the tests. A pipeline that only lints or builds is 'partial'. No pipeline is 'missing'.

### PR-03 — Dependency versions are pinned (production-readiness)

- Question: Are dependency versions locked or pinned so the same commit builds the same artifact?
- Kind: capability · passes at `implemented` · severity medium · scope full
- Applicability rule: applies when has_dependencies; not when is_library. Decide yourself whether these hold for the target.
- Required evidence: A lockfile, or fully pinned requirements, for every ecosystem that declares dependencies.
- Procedure: For each dependency manifest, find its lockfile or pinned requirements. Unpinned entries are findings.

### SE-01 — No secrets in source control (security)

- Question: Are credentials, keys and environment files absent from tracked files?
- Kind: capability · passes at `implemented` · severity critical · GATE · scope full
- Required evidence: Secret scan of tracked files.
- Procedure: Scan tracked files (and history where possible). Any live credential found must be rotated.
- Also read by production-readiness (PR-04): A committed credential blocks go-live, whatever else is true.

### PR-05 — Configuration is externalized (production-readiness)

- Question: Can the same build run in different environments without code changes?
- Kind: capability · passes at `implemented` · severity medium · scope full
- Required evidence: Code that reads configuration from the environment or config files; no hard-coded endpoints or credentials.
- Procedure: Find where configuration is read. Look for hard-coded hosts, ports, keys and environment names. Reading some values from the environment while others are hard-coded is 'partial'.

### PR-06 — Health reflects real readiness (production-readiness)

- Question: Does the service expose a health or readiness signal that checks its critical dependencies, rather than always reporting OK?
- Kind: capability · passes at `implemented` · severity high · scope full
- Applicability rule: applies when is_deployed_service. Decide yourself whether these hold for the target.
- Required evidence: The health/readiness handler and what it checks. A handler that returns OK unconditionally is 'partial'.
- Procedure: Find the health signal. Read what it checks. Name each critical dependency and whether the signal exercises it. Report the signal's actual state here; a README claim that it checks more is a separate fact, reported under PR-11 (or here as 'contradicted' only if the claim is outside PR-11's scope).

### PR-07 — Errors are logged and reported (production-readiness)

- Question: When something fails in production, will someone find out and have what they need to diagnose it?
- Kind: capability · passes at `implemented` · severity medium · scope partial
- Applicability rule: applies when is_deployed_service. Decide yourself whether these hold for the target.
- Required evidence: Structured logging, error reporting integration, and no swallowed exceptions on critical paths.
- Procedure: Trace the core workflow's failure paths. Note swallowed errors and log statements that lose context.

### PR-08 — External calls have timeouts and bounded retries (production-readiness)

- Question: Do calls to databases, APIs and models have explicit timeouts, bounded retries and defined failure behavior at each call site?
- Kind: capability · passes at `implemented` · severity high · scope full
- Required evidence: Timeout and retry configuration at each external call site.
- Procedure: Enumerate external call sites. For each, find the timeout, retry and fallback. Some sites covered and others not is 'partial'. Whether the system actually degrades well is OP-07, an outcome.

### PR-11 — Claims match the implementation (production-readiness)

- Question: Do the capabilities claimed where a reader meets them first (README opening and feature list, landing page) exist in the implementation?
- Kind: capability · passes at `implemented` · severity high · scope full
- Required evidence: For each claim in scope: the implementing source, or the claim and the absence cited together (contradicted).
- Procedure: List the claims in the README's opening section and feature list. For each, locate the implementation. Report a claim with evidence against it as contradicted, citing both. Count claims checked and claims contradicted in the summary.

### PR-12 — Dependencies have no known critical vulnerabilities (production-readiness)

- Question: Has the dependency tree been scanned, and are critical advisories resolved?
- Kind: capability · passes at `implemented` · severity high · scope full
- Applicability rule: applies when has_dependencies. Decide yourself whether these hold for the target.
- Required evidence: Output of a dependency audit (npm audit, pip-audit, cargo audit, govulncheck, etc.).
- Procedure: Run the ecosystem's audit tool. Record critical and high advisories and whether they are reachable.

### PR-13 — Deployment is automated (production-readiness)

- Question: Is deployment a repeatable automated step rather than a manual procedure?
- Kind: capability · passes at `implemented` · severity high · scope partial
- Applicability rule: applies when is_deployed_service. Decide yourself whether these hold for the target.
- Required evidence: Deployment definitions (container, platform config, IaC, deploy workflow).
- Procedure: Find how the system is deployed. A definition that still needs manual steps is 'partial'.

### OP-06 — A bad release can be rolled back (operations)

- Question: Is there a defined, exercised way to revert a bad release quickly?
- Kind: capability · passes at `implemented` · severity medium · scope partial
- Applicability rule: applies when is_deployed_service. Decide yourself whether these hold for the target.
- Required evidence: The rollback procedure, how long it takes, and when it was last exercised.
- Procedure: Determine how a release is undone. A procedure that exists but has never been exercised is 'implemented', not 'verified'; record when it was last performed.
- Also read by production-readiness (PR-14): Going live needs a way back: a bad release must be reversible.

### AR-08 — Schema changes are versioned and reversible (architecture)

- Question: Are changes to stored data's schema versioned, applied by migration, and reversible?
- Kind: capability · passes at `implemented` · severity medium · scope full
- Applicability rule: applies when has_persistent_data. Decide yourself whether these hold for the target.
- Required evidence: Versioned migrations (with down/rollback steps or a stated forward-only policy), schema versions on stored records.
- Procedure: Find how schema changes reach existing data. Migrations without a way back and without a stated forward-only policy are 'partial'. Schema created ad hoc at startup with no versioning is 'missing'. Interface versioning is DX-04.
- Also read by production-readiness (PR-15): Going live needs schema changes that are versioned and can be reversed.

### PR-18 — Backups the application is responsible for are implemented (production-readiness)

- Question: Where the application itself is responsible for backing up its data (it manages the datastore, or the documentation says it implements backups), is an automated backup with defined retention implemented?
- Kind: capability · passes at `implemented` · severity high · scope full
- Required evidence: Backup code or jobs in the target (dump, snapshot, copy to another store) and their schedule and retention.
- Procedure: Decide first whether backup is the application's job: it is when the application runs its own datastore (a local file database, a self-managed server) or claims to implement backups. If it is not (no persistent data, or a managed database whose provider or the infrastructure backs it up), answer not_applicable citing what shows that, and leave infrastructure backups to PR-19. When it is the application's job, find the backup implementation. None after complete inspection is 'missing'; a claim that the application implements backups, refuted by complete inspection, is 'contradicted' (citing claim and code).

### PR-19 — Infrastructure backups are configured (production-readiness)

- Question: Is the authoritative datastore backed up by the platform or infrastructure, automatically and with defined retention?
- Kind: capability · passes at `implemented` · severity high · scope external
- Applicability rule: applies when has_persistent_data. Decide yourself whether these hold for the target.
- Required evidence: Infrastructure definitions that enable backups (e.g. backup retention in Terraform, a managed database's backup settings), or platform records (external).
- Procedure: Find infrastructure definitions or platform records that enable backups for the authoritative datastore. Infrastructure may be managed outside the repository: a repository that shows nothing establishes nothing, and does not refute a claim that the deployed service is backed up. Report what the target shows.

### PR-20 — The backup and restore procedure is documented (production-readiness)

- Question: Is it written down where backups are, how long they are kept, and how to restore from them?
- Kind: capability · passes at `implemented` · severity medium · scope full
- Applicability rule: applies when has_persistent_data. Decide yourself whether these hold for the target.
- Required evidence: A runbook or operations document that names the backup location, retention and restore steps.
- Procedure: Find the backup and restore documentation. A statement that backups exist, without where or how to restore, is 'partial'. The document is the subject here: it shows the procedure is written down, not that it works (PR-17).

### PR-17 — A restore has been performed (production-readiness)

- Question: Has data actually been restored from backup, recently, and did it work?
- Kind: outcome · passes at `verified` · severity high · scope partial
- Applicability rule: applies when has_persistent_data. Decide yourself whether these hold for the target.
- Required evidence: A record of a restore (date, what was restored, result). Backups never restored are an assumption.
- Procedure: Ask for the last restore and its result. Without a record, this is not demonstrated. It demonstrates whichever backup exists (application or infrastructure), so it names no single capability as outcome_of.

### SE-02 — Access control is enforced server-side (security)

- Question: Is every protected operation authenticated and authorized on the server, not just hidden in the UI?
- Kind: capability · passes at `implemented` · severity critical · GATE · scope full
- Required evidence: The authorization check for each protected operation.
- Procedure: Enumerate protected operations and endpoints. For each, find the server-side check. Some protected and some not is 'partial'. An identity or role taken from a client-controlled value (a header, a body field, a query parameter the client sets) protects nothing and directly violates the requirement: 'contradicted', citing the code, whether or not the docs claim access control (a refuted README claim is also PR-11). Mark not_applicable with evidence if there is no multi-user access surface.

### SE-03 — Untrusted input is handled safely (security)

- Question: Is input validated and are injection classes (SQL, command, path, template) addressed at each sink?
- Kind: capability · passes at `implemented` · severity high · scope full
- Required evidence: Input validation and the handling at each sink (queries, shell, filesystem, templates).
- Procedure: Trace untrusted input to sinks. Judge only sinks reachable from untrusted input (client input, upstream data you do not control); a sink fed only by constants does not count either way. All reachable sinks safe: 'implemented'. Some safe, some injectable: 'partial', naming the injectable ones. None safe: 'missing'. Prompt injection is AI-04.

### SE-04 — Dependencies are tracked and updated (security)

- Question: Is there automated dependency update and vulnerability alerting?
- Kind: capability · passes at `implemented` · severity medium · scope full
- Applicability rule: applies when has_dependencies. Decide yourself whether these hold for the target.
- Required evidence: Dependency update/scanning configuration.
- Procedure: Find Dependabot/Renovate or an audit step in CI.

### SE-05 — Credentials and permissions follow least privilege (security)

- Question: Do services, tokens and agents hold only the permissions their work requires?
- Kind: capability · passes at `implemented` · severity high · scope partial
- Required evidence: Scopes of tokens, service roles and agent tool permissions.
- Procedure: List credentials and their scopes. Compare with what each component actually needs.

### AI-05 — Consequential actions are authorized by the system, not the model (ai-systems)

- Question: Is model output treated as a proposal, with the system, not the model, authorizing and executing actions that have side effects?
- Kind: capability · passes at `implemented` · severity high · GATE · scope full
- Applicability rule: applies when has_ai_components, has_agent_tools. Decide yourself whether these hold for the target.
- Required evidence: Every path from model output to a side effect, and the authorization step on it.
- Procedure: Enumerate tools and actions the model can trigger. For each, find the authorization step enforced in code between the model's proposal and the side effect (allow-list, policy check, confirmation). An action executed directly from model output is 'missing' or 'partial'. Whether a human is that step is AI-10; whether the agent's overall authority is declared and bounded is AI-14; a documented claim of approval that the code refutes is reported under AI-10 (or PR-11), not here.
- Also read by security (SE-07): Security reads this as: can model output cause a side effect nobody authorized?

### SE-08 — Security events are recorded (security)

- Question: Are authentication, authorization failures and privileged actions logged for later investigation?
- Kind: capability · passes at `implemented` · severity medium · scope full
- Required evidence: Audit logging of security-relevant events in the code; retention if visible.
- Procedure: Find where security-relevant events are logged. Note retention where it is visible; its absence from the code is not a finding.

### SE-09 — Vulnerabilities can be reported (security)

- Question: Is there a stated way to report a vulnerability?
- Kind: capability · passes at `implemented` · severity low · scope full
- Applicability rule: applies when publicly_available. Decide yourself whether these hold for the target.
- Required evidence: A security policy or disclosure contact.
- Procedure: Find SECURITY.md or equivalent.

### SE-10 — Sensitive data is identified (security)

- Question: Is it written down which data is sensitive (personal, financial, credentials, customer content) and where it lives?
- Kind: capability · passes at `implemented` · severity medium · scope full
- Required evidence: A data inventory or classification, in docs or code (e.g. field annotations).
- Procedure: Find any classification of sensitive data. Name the sensitive data you can see in the target and whether the classification covers it. Mark not_applicable with evidence if the system handles no sensitive data.

### SE-13 — Sensitive data is encrypted in transit (security)

- Question: Is every network hop that carries sensitive data encrypted (TLS to clients, datastores and external APIs)?
- Kind: capability · passes at `implemented` · severity high · scope full
- Required evidence: Connection settings for each hop: TLS endpoints, datastore connection options (sslmode), URLs used for external calls.
- Procedure: List the hops that carry sensitive data. For each, find the transport setting in code or configuration. Plain-HTTP URLs or disabled TLS verification on such a hop are 'partial' (some hops) or 'missing' (all). TLS terminated by a platform in front of the service can be outside the target: say so.

### SE-14 — Sensitive data is encrypted at rest (security)

- Question: Is every store that holds sensitive data encrypted at rest, by the application or the platform?
- Kind: capability · passes at `implemented` · severity high · scope external
- Required evidence: Application-level encryption of stored fields, or storage/platform encryption settings (infrastructure definitions, external records).
- Procedure: For each store of sensitive data, find application-level encryption or the storage encryption setting. Disk and managed-database encryption are usually platform settings outside the repository: report what the target shows; a repository that shows nothing establishes nothing.

### SE-12 — Sensitive data retention and deletion are defined (security)

- Question: Is it defined how long sensitive data is kept, and can it be deleted on request?
- Kind: capability · passes at `implemented` · severity medium · scope partial
- Applicability rule: applies when has_persistent_data. Decide yourself whether these hold for the target.
- Required evidence: Retention rules and a deletion path.
- Procedure: Find retention settings and the deletion path for sensitive records.
