# Criteria review: library v1.1 (draft)

> Superseded for the current library: the owner's decisions on this review
> were applied in library 2.0.0. See `v2.0-changes.md`. Library 1.1.0 is unchanged
> and this document still describes it.

Status: **draft, awaiting the owner's decisions.** Written by the engine's
author (Claude) as a challenge to its own first draft. Nothing in the
"Proposed" column has been applied to the criteria except the scope
declarations (see the end of this document). Severity, gate and wording changes are the
owner's call.

Evidence used: `boundry-review lint`; a full review of this repository
(`run all . --exclude 'calibration/*'`); the `claims-gap` calibration fixture
with its draft expectations; and a pilot agreement run (see
`pilot-2026-12.md`).

## 1. Cross-cutting problems

### 1.1 The same fact is counted more than once

A combined review (`run all`) treats disciplines as independent, so one defect
can produce several findings. That inflates severity counts and lets one issue
block several disciplines.

| Fact | Criteria | Kind of overlap |
|---|---|---|
| Secrets committed | PR-04, SE-01 | Identical check and wording (lint: `duplicate_check`) |
| Tests exist and pass | PR-01, DX-02 | Identical checks (lint) |
| External calls fail safely | PR-08, AR-06, OP-07 | Same evidence, three framings |
| Deploy and rollback | PR-10, OP-06 | Same evidence |
| Schema migrations | PR-09, AR-08 | Identical `path_exists` globs (lint missed it: the glob lists differ slightly) |
| Errors reach a human | PR-07, OP-02 | Same evidence for the code part |
| Claims match implementation | PR-11, AR-09 | AR-09 is the architecture-document subset of PR-11 |
| Value without the model | FR-03, AR-04 | Business framing vs. structural framing |
| Human labor | FR-06, OP-04, CX-05 | One principle, three lenses |
| Authorization separate from execution | AR-02, SE-07 | Partly |

**Proposed:** give each fact one owning criterion, and let other disciplines
*reference* it rather than restate it, for example `uses = "SE-01"` in
production readiness. The engine would evaluate it once and show it in both
disciplines without counting it twice. That needs an engine change (criterion
references) plus a library change. **Decision needed: do you want overlap
removed, or are the lenses deliberate?** Where the question differs
(FR-06 "is labor priced?" vs. OP-04 "is labor measured?"), the overlap may be
intended.

### 1.2 Strong products fail for the wrong reasons

Observed on this repository, which is a reasonable small tool:

| Criterion | What happened | Why it is the wrong reason |
|---|---|---|
| SE-04 Dependabot/Renovate | `missing`, medium | The project has **zero** third-party dependencies. There is nothing to update. |
| OP-09 Bus factor | `partial`, low | Every solo-founder project fails this, permanently. It measures team size, not whether the knowledge is written down. |
| DX-05 License | `missing`, high | Right for open source; wrong for a private, internal product. |
| DX-07 Changelog | `missing`, medium | Continuously deployed services do not have releases. |
| DX-10 CONTRIBUTING | `missing`, low | Irrelevant for a private repository. |
| SE-09 SECURITY.md | `missing`, low | Same. |
| PR-03 Lockfiles | — | Libraries conventionally do not commit lockfiles; the check would flag them. |
| FR-09 Momentum | — | A finished, stable product with no recent commits reads as stalled. |

Observed on the fixture, the other direction (a weak product passing):

| Criterion | What happened |
|---|---|
| PR-02 CI | The path check says `implemented` for a workflow that only runs flake8 while the README claims CI runs the tests. Checks alone produce a **false pass**. |
| PR-03 Lockfiles | `requirements.txt` with unpinned `flask` and `requests` is not recognised as a manifest, so the check returns `unverified` rather than a finding. |
| PR-06 Health | The content check finds `/healthz` and says `implemented`; the endpoint returns `"ok"` unconditionally. |

**Proposed:**
- Add `applies_when` conditions to criteria, evaluated deterministically:
  `has_dependencies` (SE-04, PR-03), `distribution = "public"` (DX-05, DX-10,
  SE-09; declared per review with `--context distribution=private`),
  `release_model = "versioned"` (DX-07), `is_library` (PR-03). When a
  condition is false, the outcome is `not_applicable` with the engine as its
  source, which is visible and auditable, not silently dropped.
- Change OP-09 to "operating knowledge is written down well enough for a
  second person", and drop the author-count check, or keep it as a low-severity
  observation that never becomes a finding.
- Make the CI check look for a test command in the CI file, not just the file.
  Lower its found-status to `partial` when it doesn't find one.
- Recognise `requirements*.txt` as a manifest and treat unpinned entries as unlocked.
- Lower the `/healthz` content check's result to `partial` at most: finding a route
  says nothing about what it checks.

**Decision needed:** approve `applies_when` and the per-review context, or
handle these through assessors marking `not_applicable`. Assessors are weaker
here because the outcome then depends on which assessor ran.

### 1.3 Gates that may not be non-negotiable

| Gate | Effect today | Question for you |
|---|---|---|
| FR-02 Demand evidenced (passes at `verified`) | A proposal that only *claims* demand is `designed`, which is a finding and therefore **BLOCKED: "Do not proceed as is"**. | Is unevidenced demand a reason to stop, or a reason to go and get evidence? If the latter, FR-02 should not be a gate; claimed-but-unevidenced demand should be a high finding and the decision CONDITIONAL. |
| FR-03 Value without the model | Gate. | This is your principle. Is it non-negotiable for *investment*, or only for durability? A wrapper can be a fine short-term business. |
| PR-01 Tests pass (passes at `verified`) | Without `--allow-exec`, every repository is UNDETERMINED on production readiness. | Intended? (I think yes: you cannot call something production-ready without seeing its tests pass.) |
| DX-01 Quickstart works (`verified`) | Needs someone to run the quickstart. Every DX review is UNDETERMINED until then. | Same question. |
| CX-02 Unaided first value (`verified`) | A repository can never satisfy it, so CX on a repository is always UNDETERMINED. | Correct, but say so: CX reviews of repositories are mostly scaffolding until a website/application adapter exists. |
| AR-01 One authoritative home | Gate, high. | Agree. Duplicated sources of truth are the failure your manifesto is built around. |
| OP-02 Failures detected | Gate; partial scope from a repository, so always a gap there. | Agree as a gate. Operations reviews need outside evidence. |

### 1.4 Questions that are hard to answer consistently

These carry no deterministic check and their pass condition is a judgment. They
are where assessor disagreement should be expected; the pilot will show which.

| Criterion | Problem | Proposed operational test |
|---|---|---|
| FR-04 Durable differentiation | "Could not replicate in a quarter" is a forecast. | Name the advantage *and* the mechanism (owned data, embedded workflow, integration, distribution, switching cost) and cite evidence it exists today. No named mechanism with evidence → `designed`. |
| FR-08 Scope proportional | "Speculative" is undefined. | A component is speculative if no criterion-level requirement or user workflow references it. Count them. |
| AR-05 Proportional complexity | Same. | Each component must name the requirement it serves; unnamed means finding. |
| CX-01 Value clear in seconds | The README is not the customer surface for most products. | Restrict to `document` and `website` targets; from a repository use the product's landing copy if present, otherwise `outside_target_scope`. |
| CX-08 Beats the alternative | Needs a named alternative and a side-by-side. | Require both in evidence; without a named alternative → `unverified`. |
| PR-11 Claims match implementation | Unbounded: "every claim". | Bound it: the claims in the README's first screen and feature list. Count contradicted claims; any contradicted claim → finding. |

### 1.5 Requirements that are missing

Given what you build (AI-heavy products, agents, multi-product ecosystem), the
largest gap is that **no discipline evaluates AI behavior itself**:

- Model outputs have a regression/evaluation suite, and it runs on prompt or model change.
- Prompts, models and their versions are recorded with each consequential output (provenance).
- Model cost per unit is measured and capped (runaway-spend protection).
- Behavior on model/provider outage or degraded quality is defined.

Others, by discipline:

- **Production readiness:** performance/capacity tested; rate limiting and abuse controls; idempotent write APIs.
- **Security:** CI/CD supply chain (pinned actions, workflow token permissions); secrets and personal data kept out of logs; SSRF for anything that fetches URLs.
- **Operations:** SLOs defined; a restore has actually been performed (PR-09 asks, OP has no criterion); capacity/cost alerts.
- **Founder:** why now; regulatory/legal exposure; explicit kill criteria.
- **DX:** deprecation and breaking-change policy.
- **Architecture:** testability (seams for replacing dependencies in tests).

**Proposed:** an `ai-systems` discipline rather than scattering these. **Decision
needed.**

### 1.6 Severity

Severity belongs to the criterion, not the assessor. That is deliberate: it
makes severity consistent across assessors by construction, so the pilot
cannot measure "severity disagreement". It can only measure status
disagreement. The open question is whether the fixed severities are right:

- DX-05 License at **high** is right only for distributed software (see 1.2).
- SE-04 at **medium** for a project with dependencies and no update path is arguably high.
- PR-05 Configuration externalized at **medium**: a hard-coded production endpoint is often high.
- FR-09 Momentum at **low**: fine, but it can never matter, so consider removing it.

### 1.7 From the pilot (`pilot-2026-12.md`)

- **PR-09 is two criteria.** Versioned migrations can be settled from a repository;
  backups cannot. Both pilot assessors rated it `contradicted` against a "gap" label.
  **Proposed:** split it into PR-09a "schema changes are versioned and reversible"
  (full scope) and PR-09b "data is backed up and a restore has been performed"
  (partial scope). Look for other compound criteria: PR-10 (deploy + rollback),
  SE-06 (classification + encryption + retention), CX-09 (support + export + cancel).
- **`missing` vs. `partial` decides the class in partial scope.** Same evidence,
  different word, different conclusion (SE-06). **Proposed:** define the boundary
  in the standard: `partial` means some of the required protections or parts exist;
  `missing` means none do. Show the rule in every brief.

## 2. What was applied in v1.1 (scope declarations)

Scope is structural rather than a judgment call, so I applied it. A criterion
marked `scope = { repository = "partial" }` cannot be passed, failed for
absence, or failed for a mere claim from a repository alone. It needs
observation or external evidence. Positive evidence of a weakness
(`contradicted`, `partial`) still produces a finding.

| Discipline | Partial from a repository |
|---|---|
| Production readiness | PR-07 errors reported, PR-09 backups, PR-10 deploy/rollback |
| Founder | FR-02 demand, FR-04 differentiation, FR-05 unit economics, FR-10 path to customers |
| Operations | OP-01 to OP-06 |
| CX | CX-01, CX-04, CX-05, CX-07, CX-08, CX-09 |
| Security | SE-05 least privilege, SE-06 data protection, SE-08 security event logging |

Debatable ones to check: **SE-08** (whether events are *logged* is in the code;
only retention is outside it), **OP-03** (runbooks can be in the repository;
on-call ownership cannot), **CX-01** (see 1.4).

## 3. How to calibrate

For each discipline: go through `boundry-review show <discipline>`, decide on
the questions above, edit the TOML, bump the discipline's version, and when
you accept it, set `calibration = "calibrated"` with your name in a comment.
Reports stay *provisional* until the standard and every discipline in the run
are calibrated. Then re-run the calibration fixtures and the agreement suite to
see what changed.
