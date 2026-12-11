# Assessor brief — /tmp/claude-0/s/955656509603/scratchpad/pilot/ledgerline

Standard durable-representation v1.1.0. Target repository, fingerprint `63c659c4ff1d3d65caf7a2cde930cf81178b3328`.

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

## Statuses

- `verified` — Directly demonstrated by evidence: executed, observed or externally recorded.
- `implemented` — Exists in the implementation, but has not been demonstrated to work.
- `partial` — Some of the capability exists; material parts are absent or failing.
- `designed` — Specified, documented or claimed, but not implemented.
- `missing` — The required capability does not exist.
- `contradicted` — Evidence conflicts with the claim or requirement.
- `unverified` — Insufficient evidence to classify. Reported as a coverage gap, never as a pass or a failure.
- `not_applicable` — The criterion does not apply to this target. Requires evidence and a reason, like any other status.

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
- `verification_required` — The capability exists but the criterion requires it to be demonstrated.

Your `summary` is your interpretation; `evidence` is what you observed. Keep them separate: do not put conclusions in evidence notes, and do not cite evidence you did not look at.

## Criteria to assess

### PR-01 — Automated tests exist and pass (production-readiness)

- Question: Is there an automated test suite for core behavior, and does it pass?
- Passes at: `verified` · severity high · GATE
- Required evidence: A passing test run (execution). Test files alone show the suite exists, not that it passes.
- Procedure: Locate the test suite. Run it. Record the command and the tail of its output. Note whether it exercises the core workflow or only trivial units.
- Deterministic result: `implemented` — 1 file(s) matching test

### PR-02 — Continuous integration runs on change (production-readiness)

- Question: Does an automated pipeline build and test every change?
- Passes at: `implemented` · severity high
- Required evidence: CI definition that runs the tests; ideally a recent green run.
- Procedure: Find CI configuration. Confirm it runs the test suite, not only lint or build.
- Deterministic result: `implemented` — 1 file(s) matching ci

### PR-03 — Builds are reproducible (production-readiness)

- Question: Are dependency versions locked so the same commit builds the same artifact?
- Passes at: `implemented` · severity medium
- Required evidence: A lockfile for every ecosystem that declares dependencies.
- Procedure: For each package manifest, find its lockfile and confirm it is committed.
- Deterministic result: `unverified` — dependency_lock: no recognised dependency manifest

### PR-04 — No secrets in source control (production-readiness)

- Question: Are credentials, keys and environment files kept out of the repository?
- Passes at: `implemented` · severity critical · GATE
- Required evidence: A secret scan of tracked files. Absence of matches is supporting, not conclusive.
- Procedure: Scan tracked files and history for keys, tokens and committed .env files. Rotate anything found.
- Deterministic result: `implemented` — no known secret patterns or tracked .env files in 8 files (pattern scan of current tree only, not history)

### PR-05 — Configuration is externalized (production-readiness)

- Question: Can the same build run in different environments without code changes?
- Passes at: `implemented` · severity medium
- Required evidence: Code that reads configuration from the environment or config files; no hard-coded endpoints or credentials.
- Procedure: Find where configuration is read. Look for hard-coded hosts, ports, keys and environment names.
- Deterministic result: `implemented` — pattern found in 1 file(s)

### PR-06 — Health and readiness are observable (production-readiness)

- Question: Can an operator or orchestrator tell whether the service is up and ready?
- Passes at: `implemented` · severity high
- Required evidence: A health/readiness endpoint or equivalent signal, wired to the deployment platform.
- Procedure: Find the health signal. Confirm it checks real dependencies rather than always returning OK. Mark not_applicable with evidence if this is not a service.
- Deterministic result: `implemented` — pattern found in 1 file(s)

### PR-07 — Errors are logged and reported (production-readiness)

- Question: When something fails in production, will someone find out and have what they need to diagnose it?
- Passes at: `implemented` · severity medium · from a repository this is only partly establishable: a conclusion needs observation or external evidence
- Required evidence: Structured logging, error reporting integration, and no swallowed exceptions on critical paths.
- Procedure: Trace the core workflow's failure paths. Note swallowed errors and log statements that lose context.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### PR-08 — External calls fail safely (production-readiness)

- Question: Do calls to databases, APIs and models have timeouts, bounded retries and defined failure behavior?
- Passes at: `implemented` · severity high
- Required evidence: Timeout and retry configuration at each external call site; behavior when the dependency is down.
- Procedure: Enumerate external dependencies. For each, find the timeout, retry and fallback behavior.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### PR-09 — Data is durable and migrations are controlled (production-readiness)

- Question: Is persistent data backed up, and are schema changes versioned and reversible?
- Passes at: `implemented` · severity high · from a repository this is only partly establishable: a conclusion needs observation or external evidence
- Required evidence: Versioned migrations; backup and restore configuration; a tested restore.
- Procedure: Find the authoritative datastore. Find migrations and backup configuration. Ask whether a restore has ever been performed.
- Deterministic result: `unverified` — path_exists: no tracked files matching migrations/*, */migrations/*, db/migrate/*, alembic/*, prisma/migrations/*, */schema.sql

### PR-10 — Deployment is automated and reversible (production-readiness)

- Question: Is deployment a repeatable automated step with a defined rollback?
- Passes at: `implemented` · severity high · from a repository this is only partly establishable: a conclusion needs observation or external evidence
- Required evidence: Deployment definitions (container, platform config, IaC, deploy workflow) and a rollback procedure.
- Procedure: Find how the system is deployed. Determine how a bad release is rolled back and how long it takes.
- Deterministic result: `unverified` — path_exists: no tracked files matching Dockerfile, */Dockerfile, docker-compose*.yml, compose*.yaml, fly.toml, vercel.json, netlify.toml, render.yaml, app.yaml, Procfile, *.tf, k8s/*, helm/*, charts/*, .github/workflows/*deploy*

### PR-11 — Claims match the implementation (production-readiness)

- Question: Does every capability claimed in the README and docs exist in the code?
- Passes at: `implemented` · severity high
- Required evidence: For each claimed capability: the implementing source, or a statement that it is absent (contradicted).
- Procedure: List each capability the README/docs claim. For each, locate the implementation. Report claims with no implementation as contradicted, citing both the claim and the absence.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### PR-12 — Dependencies have no known critical vulnerabilities (production-readiness)

- Question: Has the dependency tree been scanned, and are critical advisories resolved?
- Passes at: `implemented` · severity high
- Required evidence: Output of a dependency audit (npm audit, pip-audit, cargo audit, govulncheck, etc.).
- Procedure: Run the ecosystem's audit tool. Record critical and high advisories and whether they are reachable.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### SE-01 — No secrets in source control (security)

- Question: Are credentials, keys and environment files absent from tracked files?
- Passes at: `implemented` · severity critical · GATE
- Required evidence: Secret scan of tracked files.
- Procedure: Scan tracked files (and history where possible). Any live credential found must be rotated.
- Deterministic result: `implemented` — no known secret patterns or tracked .env files in 8 files (pattern scan of current tree only, not history)

### SE-02 — Access control is enforced server-side (security)

- Question: Is every protected operation authenticated and authorized on the server, not just hidden in the UI?
- Passes at: `implemented` · severity critical · GATE
- Required evidence: The authorization check for each protected operation.
- Procedure: Enumerate protected operations and endpoints. For each, find the server-side check. Missing checks are findings. Mark not_applicable with evidence if there is no multi-user access surface.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### SE-03 — Untrusted input is handled safely (security)

- Question: Is input validated and are injection classes (SQL, command, path, template, prompt injection) addressed?
- Passes at: `implemented` · severity high
- Required evidence: Input validation and the handling at each sink (queries, shell, filesystem, templates, model prompts).
- Procedure: Trace untrusted input to sinks. Note string-built queries or commands, unchecked paths, and model output used as instructions.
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

### SE-06 — Sensitive data is protected (security)

- Question: Is sensitive data identified, encrypted in transit and at rest, and retained only as long as needed?
- Passes at: `implemented` · severity high · from a repository this is only partly establishable: a conclusion needs observation or external evidence
- Required evidence: Data classification, encryption configuration, retention rules.
- Procedure: Identify sensitive data. Find how it is stored, transmitted and deleted.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### SE-07 — AI and agent actions are authorization-gated (security)

- Question: Is model output treated as a proposal, with the system, not the model, authorizing and executing consequential actions?
- Passes at: `implemented` · severity high
- Required evidence: Where model output leads to actions and the authorization step in between.
- Procedure: Find every path from model output to an action with side effects. Each without an explicit authorization step is a finding. Mark not_applicable with evidence if no model output drives actions.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### SE-08 — Security events are recorded (security)

- Question: Are authentication, authorization failures and privileged actions logged for later investigation?
- Passes at: `implemented` · severity medium · from a repository this is only partly establishable: a conclusion needs observation or external evidence
- Required evidence: Audit logging of security-relevant events.
- Procedure: Find where security-relevant events are logged and how long logs are kept.
- Deterministic result: `unverified` — no deterministic check; requires assessment

### SE-09 — Vulnerabilities can be reported (security)

- Question: Is there a stated way to report a vulnerability?
- Passes at: `implemented` · severity low · the document itself is the subject
- Required evidence: A security policy or disclosure contact.
- Procedure: Find SECURITY.md or equivalent.
- Deterministic result: `missing` — no tracked files matching SECURITY*, .github/SECURITY*, docs/SECURITY*

## Response

Return one JSON document in this shape (schema/assessment.schema.json). Fill `assessor`, and for each criterion set status, confidence, a one-sentence summary, evidence and a recommendation.

Pass it back with: `boundry-review run <disciplines> <target> --assessment <file>`
