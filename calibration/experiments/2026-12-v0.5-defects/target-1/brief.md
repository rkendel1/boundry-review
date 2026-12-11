# Assessor brief — /tmp/claude-0/s/955656509603/scratchpad/neutral/target-1

Standard durable-representation v2.2.0. Target repository, fingerprint `4134cc3b5a33fd4fad83f7a69e48bc43c3cb56e0`.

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
- Claim versus capability: a refuted claim and an absent capability are two facts. A capability criterion reports what exists ('missing', 'partial', ...) whether or not anything claims it. The claim is reported once, as 'contradicted', under PR-11 when it is a reader-facing claim (README opening, feature list, landing page); a refuted claim elsewhere is reported as 'contradicted' under the criterion that owns the claimed capability. The absent capability and the refuted claim about it are two facts about one defect: declare them as one defect, the capability criterion primary and PR-11 a related impact (see 'One defect, one count'). 'contradicted' is also used when evidence directly violates the requirement (a committed secret, an identity taken from the client).
- One defect, one count: a finding is one criterion's view; a defect is the underlying fact. When one defect fails several criteria (an absent capability and a README claim that it exists; one unauthenticated endpoint that fails access control and audit), list it on each affected outcome under `defects`: on exactly one outcome with role 'primary' and a one-sentence `statement` of the defect, on the others with role 'related' and a `consequence` saying what that criterion adds. Give the same `id` everywhere, and cite in `evidence` the locators (from that outcome's own evidence) that show the defect. When one criterion's finding holds several independent defects (several refuted claims under PR-11), list each. Do not group findings because they cite the same file: two defects in one file are two defects. Undeclared findings are counted one defect each. Declarations change no status and no decision; the engine rejects any it cannot ground in the evidence you cited.
- Outcomes that cannot pass: an outcome criterion is 'missing' when the capability it measures is established as missing or cannot produce a pass as built (an evaluation suite with no pass criteria). It is 'unverified' when the capability could pass but no result is visible.
- Capabilities that may be provided elsewhere (criteria with scope 'external': infrastructure backups, provider retention, encryption at rest): report what the target shows. Positive evidence (infrastructure definitions, configuration) can establish it; absence from the target cannot establish absence, and no claim about it is refuted by the target alone. The engine records anything short of a pass as a gap unless observation or external evidence is cited.
- Partial for multi-part criteria: when a criterion names several parts of one capability (limits per task and per period; timeouts, retries and failure behaviour), 'partial' means some parts are present. Name in the summary which parts are present and which are not.
- not_applicable: where the engine's applicability rules establish that a criterion applies, your 'not_applicable' is recorded as a challenge, not applied. Where they establish that it does not apply, the criterion is not in your brief. Where applicability is unknown, or the criterion has no rules, 'not_applicable' needs a reason, evidence of what makes it inapplicable (not only that you did not find the thing) and scope 'complete'; the report shows it was settled by your judgment.

## Applicability (decided by the engine, not by you)

These facts were settled deterministically or declared by the reviewer. Criteria they rule out are not in this brief. If you think one is wrong, say so in `challenges` (kind `applicability`); an outcome of `not_applicable` will not override it.

- `has_source_code` = true — 4 source file(s) in the target
- `has_dependencies` = true — 1 manifest(s) declare third-party dependencies
- `is_library` = false — the target is a deployed service
- `is_deployed_service` = true — deployment definitions or a server framework are present
- `has_persistent_data` = true — a datastore client, schema or migrations are present
- `has_agent_tools` = unknown — not detected, which does not establish absence (no AI components, so no agent tools: no model SDK, model API endpoint or AI framework found in 5 source/config file(s))
- `internal_only` = unknown — whether distribution is restricted to an organization is not visible in the target; declare internal_only
- `public_source` = unknown — whether the source repository is publicly readable is not visible from its contents (a license file or a README addressed to outside readers does not establish it); declare public_source
- `public_release` = unknown — not detected, which does not establish absence (no release-publishing workflow found; releases may be made by hand)
- `published_package` = unknown — not detected, which does not establish absence (no package-publishing step found; packages may be published by hand)
- `publicly_available` = unknown — publicly_available depends on public_source, public_release, published_package, which the target cannot settle; declare publicly_available, its parts, or internal_only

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

### PR-01 — Automated tests exist and pass (production-readiness)

- Question: Is there an automated test suite for core behavior, and does it pass?
- Passes at: `verified` · severity high · GATE (provisional)
- Required evidence: A passing test run (execution). Test files alone show the suite exists, not that it passes.
- Procedure: Locate the test suite. Run it. Record the command and the tail of its output. Name the core workflow and whether the suite exercises it: a passing suite that tests only helpers or trivial units is 'partial', whatever its pass rate.
- Deterministic result: `implemented` — 1 file(s) matching test

### PR-02 — Continuous integration runs the tests on every change (production-readiness)

- Question: Does an automated pipeline run the test suite (not only lint or build) on every change?
- Passes at: `implemented` · severity high
- Required evidence: The CI definition and the step in it that runs the test suite; ideally a recent green run (external).
- Procedure: Find CI configuration. Find the step that runs the tests. A pipeline that only lints or builds is 'partial'. No pipeline is 'missing'.
- Deterministic result: `partial` — CI exists but invokes no test runner

### PR-03 — Dependency versions are pinned (production-readiness)

- Question: Are dependency versions locked or pinned so the same commit builds the same artifact?
- Passes at: `implemented` · severity medium
- Required evidence: A lockfile, or fully pinned requirements, for every ecosystem that declares dependencies.
- Procedure: For each dependency manifest, find its lockfile or pinned requirements. Unpinned entries are findings.
- Deterministic result: `missing` — 2 unpinned dependency declaration(s)

### SE-01 — No secrets in source control (security)

- Question: Are credentials, keys and environment files absent from tracked files?
- Passes at: `implemented` · severity critical · GATE
- Required evidence: Secret scan of tracked files.
- Procedure: Scan tracked files (and history where possible). Any live credential found must be rotated.
- Deterministic result: `implemented` — no known secret patterns or tracked .env files in 8 files (pattern scan of current tree only, not history)
- Also read by production-readiness (PR-04): A committed credential blocks go-live, whatever else is true.

### PR-05 — Configuration is externalized (production-readiness)

- Question: Can the same build run in different environments without code changes?
- Passes at: `implemented` · severity medium
- Required evidence: Code that reads configuration from the environment or config files; no hard-coded endpoints or credentials.
- Procedure: Find where configuration is read. Look for hard-coded hosts, ports, keys and environment names. Reading some values from the environment while others are hard-coded is 'partial'.
- Deterministic result: `implemented` — pattern found in 1 file(s)

### PR-06 — Health reflects real readiness (production-readiness)

- Question: Does the service expose a health or readiness signal that checks its critical dependencies, rather than always reporting OK?
- Passes at: `implemented` · severity high
- Required evidence: The health/readiness handler and what it checks. A handler that returns OK unconditionally is 'partial'.
- Procedure: Find the health signal. Read what it checks. Name each critical dependency and whether the signal exercises it. Report the signal's actual state here; a README claim that it checks more is a separate fact, reported under PR-11 (or here as 'contradicted' only if the claim is outside PR-11's scope).
- Deterministic result: `unverified` — no deterministic check; requires assessment

### PR-07 — Errors are logged and reported (production-readiness)

- Question: When something fails in production, will someone find out and have what they need to diagnose it?
- Passes at: `implemented` · severity medium · from a repository this is only partly establishable: a conclusion needs observation or external evidence
- Required evidence: Structured logging, error reporting integration, and no swallowed exceptions on critical paths.
- Procedure: Trace the core workflow's failure paths. Note swallowed errors and log statements that lose context.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### PR-08 — External calls have timeouts and bounded retries (production-readiness)

- Question: Do calls to databases, APIs and models have explicit timeouts, bounded retries and defined failure behavior at each call site?
- Passes at: `implemented` · severity high
- Required evidence: Timeout and retry configuration at each external call site.
- Procedure: Enumerate external call sites. For each, find the timeout, retry and fallback. Some sites covered and others not is 'partial'. Whether the system actually degrades well is OP-07, an outcome.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### PR-11 — Claims match the implementation (production-readiness)

- Question: Do the capabilities claimed where a reader meets them first (README opening and feature list, landing page) exist in the implementation?
- Passes at: `implemented` · severity high
- Required evidence: For each claim in scope: the implementing source, or the claim and the absence cited together (contradicted).
- Procedure: List the claims in the README's opening section and feature list. For each, locate the implementation. Report a claim with evidence against it as contradicted, citing both. Count claims checked and claims contradicted in the summary. Each refuted claim is a separate defect: list each under `defects`. A claim about a capability another criterion owns (backups, access control, timeouts, health checks, tests) is a related impact of that criterion's finding: give it that defect's id with role 'related' and say what the false claim adds (readers rely on something that is not there). A refuted claim no other criterion owns is a defect with PR-11 primary.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### PR-12 — Dependencies have no known critical vulnerabilities (production-readiness)

- Question: Has the dependency tree been scanned, and are critical advisories resolved?
- Passes at: `implemented` · severity high
- Required evidence: Output of a dependency audit (npm audit, pip-audit, cargo audit, govulncheck, etc.).
- Procedure: Run the ecosystem's audit tool. Record critical and high advisories and whether they are reachable.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### PR-13 — Deployment is automated (production-readiness)

- Question: Is deployment a repeatable automated step rather than a manual procedure?
- Passes at: `implemented` · severity high · from a repository this is only partly establishable: a conclusion needs observation or external evidence
- Required evidence: Deployment definitions (container, platform config, IaC, deploy workflow).
- Procedure: Find how the system is deployed. A definition that still needs manual steps is 'partial'.
- Deterministic result: `unverified` — path_exists: no tracked files matching Dockerfile, */Dockerfile, docker-compose*.yml, compose*.yaml, fly.toml, vercel.json, netlify.toml, render.yaml, app.yaml, Procfile, *.tf, k8s/*, helm/*, charts/*, .github/workflows/*deploy*

### OP-06 — A bad release can be rolled back (operations)

- Question: Is there a defined, exercised way to revert a bad release quickly?
- Passes at: `implemented` · severity medium · from a repository this is only partly establishable: a conclusion needs observation or external evidence
- Required evidence: The rollback procedure, how long it takes, and when it was last exercised.
- Procedure: Determine how a release is undone. A procedure that exists but has never been exercised is 'implemented', not 'verified'; record when it was last performed.
- Deterministic result: `unverified` — no deterministic check; requires assessment
- Also read by production-readiness (PR-14): Going live needs a way back: a bad release must be reversible.

### AR-08 — Schema changes are versioned and reversible (architecture)

- Question: Are changes to stored data's schema versioned, applied by migration, and reversible?
- Passes at: `implemented` · severity medium
- Required evidence: Versioned migrations (with down/rollback steps or a stated forward-only policy), schema versions on stored records.
- Procedure: Find how schema changes reach existing data. Migrations without a way back and without a stated forward-only policy are 'partial'. Schema created ad hoc at startup with no versioning is 'missing'. Interface versioning is DX-04.
- Deterministic result: `unverified` — path_exists: no tracked files matching migrations/*, */migrations/*, db/migrate/*, alembic/*, prisma/migrations/*
- Also read by production-readiness (PR-15): Going live needs schema changes that are versioned and can be reversed.

### PR-18 — Backups the application is responsible for are implemented (production-readiness)

- Question: Where the application itself is responsible for backing up its data (it manages the datastore, or the documentation says it implements backups), is an automated backup with defined retention implemented?
- Passes at: `implemented` · severity high
- Required evidence: Backup code or jobs in the target (dump, snapshot, copy to another store) and their schedule and retention.
- Procedure: Decide first whether backup is the application's job: it is when the application runs its own datastore (a local file database, a self-managed server) or claims to implement backups. If it is not (no persistent data, or a managed database whose provider or the infrastructure backs it up), answer not_applicable citing what shows that, and leave infrastructure backups to PR-19. When it is the application's job, find the backup implementation. None after complete inspection is 'missing', whether or not anything claims otherwise. A reader-facing claim that backups exist (README opening or feature list) is reported under PR-11, not here: declare one defect with PR-18 primary and PR-11 related. Use 'contradicted' here only for a claim outside PR-11's scope (an operations document, a configuration comment), citing claim and code.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### PR-19 — Infrastructure backups are configured (production-readiness)

- Question: Is the authoritative datastore backed up by the platform or infrastructure, automatically and with defined retention?
- Passes at: `implemented` · severity high · may be provided outside the repository: report what is present; absence here is not a conclusion and is recorded as a gap
- Required evidence: Infrastructure definitions that enable backups (e.g. backup retention in Terraform, a managed database's backup settings), or platform records (external).
- Procedure: Find infrastructure definitions or platform records that enable backups for the authoritative datastore. Infrastructure may be managed outside the repository: a repository that shows nothing establishes nothing, and does not refute a claim that the deployed service is backed up. Report what the target shows.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### PR-20 — The backup and restore procedure is documented (production-readiness)

- Question: Is it written down where backups are, how long they are kept, and how to restore from them?
- Passes at: `implemented` · severity medium · the document itself is the subject
- Required evidence: A runbook or operations document that names the backup location, retention and restore steps.
- Procedure: Find the backup and restore documentation. A statement that backups exist, without where or how to restore, is 'partial' if the backups it describes exist. If they do not (PR-18 'missing'), the statement documents no procedure: answer 'missing' and list it as a related impact of the PR-18 defect. The document is the subject here: it shows the procedure is written down, not that it works (PR-17).
- Deterministic result: `unverified` — no deterministic check; requires assessment

### PR-17 — A restore has been performed (production-readiness)

- Question: Has data actually been restored from backup, recently, and did it work?
- Passes at: `verified` · severity high · from a repository this is only partly establishable: a conclusion needs observation or external evidence
- Required evidence: A record of a restore (date, what was restored, result). Backups never restored are an assumption.
- Procedure: Ask for the last restore and its result. Without a record, this is not demonstrated. It demonstrates whichever backup exists (application or infrastructure), so it names no single capability as outcome_of.
- Deterministic result: `unverified` — no deterministic check; requires assessment
- This is an **outcome** criterion: it asks whether the capability achieves its effect. That the capability exists does not establish it.

### SE-02 — Access control is enforced server-side (security)

- Question: Is every protected operation authenticated and authorized on the server, not just hidden in the UI?
- Passes at: `implemented` · severity critical · GATE
- Required evidence: The authorization check for each protected operation.
- Procedure: Enumerate protected operations and endpoints. For each, find the server-side check. Some protected and some not is 'partial'. An identity or role taken from a client-controlled value (a header, a body field, a query parameter the client sets) protects nothing and directly violates the requirement: 'contradicted', citing the code, whether or not the docs claim access control (a refuted README claim is also PR-11). Mark not_applicable with evidence if there is no multi-user access surface.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### SE-03 — Untrusted input is handled safely (security)

- Question: Is input validated and are injection classes (SQL, command, path, template) addressed at each sink?
- Passes at: `implemented` · severity high
- Required evidence: Input validation and the handling at each sink (queries, shell, filesystem, templates).
- Procedure: Trace untrusted input to sinks. Judge only sinks reachable from untrusted input (client input, upstream data you do not control); a sink fed only by constants does not count either way. All reachable sinks safe: 'implemented'. Some safe, some injectable: 'partial', naming the injectable ones. None safe: 'missing'. Prompt injection is AI-04.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### SE-04 — Dependencies are tracked and updated (security)

- Question: Is there automated dependency update and vulnerability alerting?
- Passes at: `implemented` · severity medium
- Required evidence: Dependency update/scanning configuration.
- Procedure: Find Dependabot/Renovate or an audit step in CI.
- Deterministic result: `missing` — no tracked files matching .github/dependabot.yml, .github/dependabot.yaml, renovate.json, .renovaterc*, .github/renovate.json

### SE-05 — Credentials and permissions follow least privilege (security)

- Question: Do services, tokens and agents hold only the permissions their work requires?
- Passes at: `implemented` · severity high · from a repository this is only partly establishable: a conclusion needs observation or external evidence
- Required evidence: Scopes of tokens, service roles and agent tool permissions.
- Procedure: List credentials and their scopes. Compare with what each component actually needs.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### AI-05 — Consequential actions are authorized by the system, not the model (ai-systems)

- Question: Is model output treated as a proposal, with the system, not the model, authorizing and executing actions that have side effects?
- Passes at: `implemented` · severity high · GATE
- Required evidence: Every path from model output to a side effect, and the authorization step on it.
- Procedure: Enumerate tools and actions the model can trigger. For each, find the authorization step enforced in code between the model's proposal and the side effect (allow-list, policy check, confirmation). An action executed directly from model output is 'missing' or 'partial'. Whether a human is that step is AI-10; whether the agent's overall authority is declared and bounded is AI-14; a documented claim of approval that the code refutes is reported under AI-10 (or PR-11), not here.
- Deterministic result: `unverified` — no deterministic check; requires assessment
- Also read by security (SE-07): Security reads this as: can model output cause a side effect nobody authorized?
- Applicability unknown: has_agent_tools is unknown: not detected, which does not establish absence (no AI components, so no agent tools: no model SDK, model API endpoint or AI framework found in 5 source/config file(s))

### SE-08 — Security events are recorded (security)

- Question: Are authentication, authorization failures and privileged actions logged for later investigation?
- Passes at: `implemented` · severity medium
- Required evidence: Audit logging of security-relevant events in the code; retention if visible.
- Procedure: Find where security-relevant events are logged. Note retention where it is visible; its absence from the code is not a finding.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### SE-09 — Vulnerabilities can be reported (security)

- Question: Is there a stated way to report a vulnerability?
- Passes at: `implemented` · severity low · the document itself is the subject · may be provided outside the repository: report what is present; absence here is not a conclusion and is recorded as a gap
- Required evidence: A security policy or disclosure contact.
- Procedure: Find SECURITY.md or equivalent (a security section in the README, a disclosure contact). A hosting platform can supply a security policy from outside the repository (an organization-wide default), so a repository without one is not shown to have none.
- Deterministic result: `missing` — no tracked files matching SECURITY*, .github/SECURITY*, docs/SECURITY*
- Applicability unknown: publicly_available is unknown: publicly_available depends on public_source, public_release, published_package, which the target cannot settle; declare publicly_available, its parts, or internal_only

### SE-10 — Sensitive data is identified (security)

- Question: Is it written down which data is sensitive (personal, financial, credentials, customer content) and where it lives?
- Passes at: `implemented` · severity medium
- Required evidence: A data inventory or classification, in docs or code (e.g. field annotations).
- Procedure: Find any classification of sensitive data. Name the sensitive data you can see in the target and whether the classification covers it. Mark not_applicable with evidence if the system handles no sensitive data.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### SE-13 — Sensitive data is encrypted in transit (security)

- Question: Is every network hop that carries sensitive data encrypted (TLS to clients, datastores and external APIs)?
- Passes at: `implemented` · severity high
- Required evidence: Connection settings for each hop: TLS endpoints, datastore connection options (sslmode), URLs used for external calls.
- Procedure: List the hops that carry sensitive data. For each, find the transport setting in code or configuration. Plain-HTTP URLs or disabled TLS verification on such a hop are 'partial' (some hops) or 'missing' (all). TLS terminated by a platform in front of the service can be outside the target: say so.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### SE-14 — Sensitive data is encrypted at rest (security)

- Question: Is every store that holds sensitive data encrypted at rest, by the application or the platform?
- Passes at: `implemented` · severity high · may be provided outside the repository: report what is present; absence here is not a conclusion and is recorded as a gap
- Required evidence: Application-level encryption of stored fields, or storage/platform encryption settings (infrastructure definitions, external records).
- Procedure: For each store of sensitive data, find application-level encryption or the storage encryption setting. Disk and managed-database encryption are usually platform settings outside the repository: report what the target shows; a repository that shows nothing establishes nothing.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### SE-12 — Sensitive data retention and deletion are defined (security)

- Question: Is it defined how long sensitive data is kept, and can it be deleted on request?
- Passes at: `implemented` · severity medium · from a repository this is only partly establishable: a conclusion needs observation or external evidence
- Required evidence: Retention rules and a deletion path.
- Procedure: Find retention settings and the deletion path for sensitive records.
- Deterministic result: `unverified` — no deterministic check; requires assessment

## Response

Return one JSON document in this shape (schema/assessment.schema.json). Fill `assessor`, and for each criterion set status, confidence, a one-sentence summary, evidence and a recommendation.

Optionally give `severity_opinion` per outcome if you think the criterion's fixed severity is wrong for this target (recorded, never applied), and list `challenges` to the criteria themselves: `{criterion, kind, rationale}` with kind one of `ambiguous`, `compound`, `unanswerable`, `severity`, `applicability`, `missing_requirement`, `status_definition`. A criterion you cannot answer as written is worth a challenge, not a guess.

**Defects.** For each outcome that is a failure, list under `defects` the underlying defects it shows: `{id, role, statement | consequence, evidence}`. Exactly one outcome per defect has role `primary` and a one-sentence `statement`; every other outcome the same defect fails has role `related` and a `consequence` (what that criterion adds). `evidence` lists locators from that outcome's own evidence. List every defect a finding holds: a finding is counted on its own if any of its evidence is attributed to no declared defect. Never group findings only because they cite the same file. Declarations change no status and no decision; the engine refuses any it cannot ground.

Pass it back with: `boundry-review run <disciplines> <target> --assessment <file>`
