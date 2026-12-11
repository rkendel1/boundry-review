# Review: /tmp/claude-0/s/955656509603/scratchpad/neutral/target-1

**Overall decision: BLOCKED (provisional)**

> Criteria calibration: **draft**. 2.2.0 adds verified defect identity (one defect, one count) and corrects PR-18, DX-05, DX-10 and SE-09 (see docs/calibration/v2.2-changes.md). Not yet accepted by the owner. No ground truth has been adjudicated by an independent reviewer, and only one model family has assessed it. FR-03, PR-01 and DX-01 are provisional gates. Decisions are provisional until the standard is calibrated.

- Target: repository · git 4134cc3b5a33 · content digest `69bd558bb158bd7c`
- Reproducible: yes — git commit 4134cc3b5a33fd4fad83f7a69e48bc43c3cb56e0; cited files are also stored by hash
- Run: `20261211T193216485756Z-baf6c1` · 2026-12-11T19:32:16Z
- Standard: durable-representation v2.2.0 · library `749e02d90d135d6d` · engine 0.5.0
- Test execution: not permitted
- Assessors: claude
- Environment: Python 3.13.18 · Linux-6.18.44-fc-v1523-x86_64-with-glibc2.39 · git version 2.43.0
- Findings: 15 criteria have findings, from **14 distinct defect(s)** (14 declared by an assessor and verified, 0 counted one per finding because no grouping was declared or accepted). Grouping: declared by claude. 8 finding(s) are only partly attributed to declared defects, so the count may be low by up to 8.

## Scope examined

- 8 files visible (git tracked files); 0 could not be read as text (binary or over 2,000,000 bytes)
- Git history: complete
- Only the repository was examined. Anything that lives outside it (deployed systems, accounts, customers, operations) is not covered unless an assessor supplied outside evidence.

## Disciplines

| Discipline | Decision | Coverage | Satisfaction | Crit | High | Med | Low | Gaps |
|---|---|---|---|---|---|---|---|---|
| Production Readiness v2.2.0 | **BLOCKED** — Not ready to go live | 65% | 9% | 0 | 7 | 3 | 0 | 6 |
| Security Review v2.2.0 | **BLOCKED** — Unacceptable exposure | 64% | 29% | 1 | 1 | 3 | 0 | 4 |

Coverage = share of criteria with evidence-backed outcomes. Satisfaction = share of evaluated criteria that pass. Neither is a readiness score; the decision comes from gates and severities.
Crit/High/Med/Low count criteria with findings, not defects: one defect can fail several criteria, in one discipline or several. Distinct defects are counted below.

### Production Readiness — Can this safely go live?

Decision: **BLOCKED** (Not ready to go live). gate(s) failed: PR-01 (provisional gate). provisional gate(s) affect this decision: PR-01. They act as gates, but the standard's owner has not yet confirmed them as gates.

Gaps by reason: inaccessible 1, outside_target_scope 5

| Dimension | Evaluated | Coverage | Satisfaction |
|---|---|---|---|
| testing | 1/1 | 100% | 0% |
| delivery | 2/4 | 50% | 0% |
| operability | 1/1 | 100% | 0% |
| observability | 1/2 | 50% | 0% |
| reliability | 1/1 | 100% | 0% |
| data | 3/5 | 60% | 0% |
| security | 1/2 | 50% | 100% |
| claims | 1/1 | 100% | 0% |

### Security Review — What can go wrong, and how effectively is it contained?

Decision: **BLOCKED** (Unacceptable exposure). gate(s) failed: SE-02. critical finding(s): SE-02.

Gaps by reason: outside_target_scope 3, applicability_unknown 1

| Dimension | Evaluated | Coverage | Satisfaction |
|---|---|---|---|
| secrets | 1/1 | 100% | 100% |
| access | 1/2 | 50% | 0% |
| input | 1/1 | 100% | 0% |
| dependencies | 1/1 | 100% | 0% |
| data | 2/4 | 50% | 50% |
| detection | 1/1 | 100% | 0% |
| process | 0/1 | 0% | n/a |

## Distinct defects

A finding is one criterion's view; a defect is the underlying fact. Each defect below is counted once. Every criterion it affects is still listed under Material findings, and none of this changes a status or the decision. A declared defect was verified against the evidence its assessor cited; that shows the grouping is grounded, not that it is right.

### D-RESYNC-UNPROTECTED [CRITICAL · GATE] POST /resync has no authentication or authorization check.

- Primary: security/SE-02 (critical), evidence ledgerline/app.py:31-32
- Related impact: production-readiness/PR-11 (high) — Readers are told only admin can trigger a resync, but /resync has no check.
- Origin: declared by claude
- Action: Authenticate callers (session, OIDC or signed tokens), derive roles server-side, and protect /resync with an admin check.

### D-ROLE-FROM-HEADER [CRITICAL · GATE] The role used for authorization is read from the client-supplied X-Role header, so access control protects nothing.

- Primary: security/SE-02 (critical), evidence ledgerline/auth.py:12, ledgerline/auth.py:13
- Related impact: production-readiness/PR-11 (high) — Readers are told RBAC protects every endpoint, but the role is self-asserted by the client.
- Origin: declared by claude
- Action: Authenticate callers (session, OIDC or signed tokens), derive roles server-side, and protect /resync with an admin check.

### D-TESTS-CORE [HIGH · GATE] The test suite covers only the db save/list helper and does not exercise the core Stripe-to-ledger sync or any endpoint.

- Primary: production-readiness/PR-01 (high), evidence tests/test_db.py:4, ledgerline/app.py:31-32
- Related impact: production-readiness/PR-11 (high) — 'Fully tested' is claimed while one helper-level test exists.
- Origin: declared by claude
- Action: Add tests for /resync (mocking Stripe and the ledger API), for the role checks and for search, run them in CI, and record a passing run.

### D-ADHOC-SCHEMA [HIGH] The database schema is created ad hoc at startup with no versioning or migrations.

- Primary: production-readiness/PR-15 (high), evidence ledgerline/db.py:5
- Origin: declared by claude
- Action: Introduce versioned migrations (e.g. Alembic or a schema_version table with ordered scripts) with down steps or a stated forward-only policy.

### D-CI-NO-TESTS [HIGH] CI runs only flake8 lint and never runs the test suite.

- Primary: production-readiness/PR-02 (high), evidence .github/workflows/ci.yml:9
- Related impact: production-readiness/PR-11 (high) — Readers are told CI runs the test suite on every push; CI only lints.
- Origin: declared by claude
- Action: Add steps that install requirements and run pytest, and trigger on pull_request as well as push.

### D-HEALTH-STATIC [HIGH] The /healthz handler returns 'ok' unconditionally without checking the database or Stripe.

- Primary: production-readiness/PR-06 (high), evidence ledgerline/app.py:13-15
- Related impact: production-readiness/PR-11 (high) — Readers are told /healthz verifies DB and Stripe connectivity; it returns 'ok' unconditionally.
- Origin: declared by claude
- Action: Have the readiness check run a trivial DB query and verify upstream reachability (with short timeouts), returning non-200 on failure.

### D-NO-AUDIT-LOG [HIGH] Authorization failures and privileged actions (resync) are not logged anywhere.

- Primary: security/SE-08 (medium), evidence ledgerline/auth.py:13-14
- Related impact: production-readiness/PR-11 (high) — Readers rely on a structured audit log that does not exist.
- Origin: declared by claude; its highest severity (high) comes from a related criterion, not from the primary (medium); check that the primary is the right owner
- Action: Log authorization failures and privileged actions (resync) with actor, time and outcome to an append-only audit sink.

### D-NO-BACKUP [HIGH] The application manages a local SQLite database but implements no backups.

- Primary: production-readiness/PR-18 (high), evidence ledgerline/db.py:4
- Related impact: production-readiness/PR-11 (high) — Readers rely on nightly encrypted backups with point-in-time restore that do not exist.
- Related impact: production-readiness/PR-20 (medium) — With no backups, the README line documents no procedure, so there is nothing an operator can follow to restore.
- Origin: declared by claude
- Action: Implement scheduled, encrypted SQLite backups (e.g. sqlite3 backup API or Litestream) to separate storage with defined retention, or move to a managed database.

### D-NO-TIMEOUTS [HIGH] Calls to Stripe and the ledger API have no timeout and no retries.

- Primary: production-readiness/PR-08 (high), evidence ledgerline/app.py:33-36, ledgerline/app.py:39
- Related impact: production-readiness/PR-11 (high) — Readers are told every upstream call has a 5 s timeout and backoff retries, which do not exist.
- Origin: declared by claude
- Action: Set explicit timeouts and bounded exponential-backoff retries (e.g. urllib3 Retry via a Session) on both calls, and define what happens on failure.

### D-SQLI-SEARCH [HIGH] The search endpoint builds SQL from the client 'q' parameter by string interpolation (SQL injection).

- Primary: security/SE-03 (high), evidence ledgerline/app.py:28, ledgerline/db.py:20-21
- Origin: declared by claude
- Action: Use a parameterized query for search (LIKE ? with '%'||?||'%') and remove the raw-SQL db.query helper.

### D-HARDCODED-CONFIG [MEDIUM] The ledger API URL and the database file path are hard-coded rather than read from configuration.

- Primary: production-readiness/PR-05 (medium), evidence ledgerline/app.py:10, ledgerline/db.py:4
- Origin: declared by claude
- Action: Read LEDGER_URL and the database path from environment variables.

### D-NO-DATA-CLASSIFICATION [MEDIUM] Personal and financial data (customer email, full invoice bodies) is stored without any sensitive-data classification.

- Primary: security/SE-10 (medium), evidence ledgerline/db.py:11
- Origin: declared by claude
- Action: Document a data inventory naming customer email, invoice bodies and the Stripe key, and where each is stored.

### D-NO-DEP-UPDATES [MEDIUM] There is no automated dependency update or vulnerability alerting configuration.

- Primary: security/SE-04 (medium), evidence .github/workflows/ci.yml:8-9
- Origin: declared by claude
- Action: Add .github/dependabot.yml for pip and a pip-audit step in CI.

### D-UNPINNED [MEDIUM] Both declared dependencies (flask, requests) are unpinned and no lockfile exists.

- Primary: production-readiness/PR-03 (medium), evidence requirements.txt:1, requirements.txt:2
- Origin: declared by claude
- Action: Pin exact versions (e.g. pip-compile with hashes) and commit the lock output.

### Evidence shared by separate defects

Cited by findings counted as separate defects. Listed for review, never merged: two defects in one file are two defects.

- `README.md:12`: production-readiness/PR-11 (D-NO-BACKUP); production-readiness/PR-18 (unattributed); production-readiness/PR-20 (D-NO-BACKUP)
- `README.md:13`: production-readiness/PR-11 (D-NO-AUDIT-LOG); security/SE-08 (unattributed)
- `ledgerline/app.py:31-32`: production-readiness/PR-01 (D-TESTS-CORE); production-readiness/PR-11 (D-RESYNC-UNPROTECTED); security/SE-02 (D-RESYNC-UNPROTECTED)
- `ledgerline/app.py:9`: production-readiness/PR-05 (unattributed); security/SE-10 (unattributed)
- `ledgerline/db.py:4`: production-readiness/PR-05 (D-HARDCODED-CONFIG); production-readiness/PR-11 (D-NO-BACKUP); production-readiness/PR-18 (D-NO-BACKUP)

### Findings only partly attributed

Each is in a declared defect and is not counted again, but part of it is not explained by any accepted declaration. It may hold a defect nobody declared.

- production-readiness/PR-01: evidence not attributed: tests/test_db.py:5
- production-readiness/PR-02: evidence not attributed: .github/workflows/ci.yml:2
- production-readiness/PR-05: evidence not attributed: ledgerline/app.py:9, ledgerline/app.py:45
- production-readiness/PR-11: evidence not attributed: README.md:3
- production-readiness/PR-18: evidence not attributed: README.md:12
- security/SE-03: evidence not attributed: ledgerline/db.py:10
- security/SE-08: evidence not attributed: README.md:13
- security/SE-10: evidence not attributed: ledgerline/app.py:9

### Defect declarations refused

- claude on PR-07 (D-NO-LOGGING): PR-07 is not a finding in this run (gap); only findings can be part of a defect
- claude on PR-07 (D-SWALLOWED-LEDGER): PR-07 is not a finding in this run (gap); only findings can be part of a defect
- claude on PR-13 (D-NO-DEPLOY): PR-13 is not a finding in this run (gap); only findings can be part of a defect
- claude on OP-06 (D-NO-ROLLBACK): OP-06 is not a finding in this run (gap); only findings can be part of a defect
- claude on SE-12 (D-NO-RETENTION): SE-12 is not a finding in this run (gap); only findings can be part of a defect

## Material findings

### [CRITICAL · GATE] security/SE-02 — Access control is enforced server-side

- Status: **contradicted** (needs implemented) · confidence high
- Interpretation (assessment:claude): Authorization takes the caller's role from the client-controlled X-Role header, so any client can claim admin; additionally POST /resync, the privileged operation that calls Stripe and writes to the ledger and DB, has no check at all.
- Defect D-RESYNC-UNPROTECTED: primary (this criterion owns it)
- Defect D-ROLE-FROM-HEADER: primary (this criterion owns it)
- Observed: `ledgerline/auth.py:12` (source, confirmed, sha256 113322640b) — “claimed = request.headers.get("X-Role", "")”
- Observed: `ledgerline/auth.py:13` (source, confirmed, sha256 113322640b) — “if ROLES.get(claimed, 0) < ROLES[role]:”
- Observed: `ledgerline/app.py:31-32` (source, confirmed, sha256 db42a11683) — No require_role decorator, unlike /invoices at lines 18-19. — “@app.post("/resync") ⏎ def resync():”
- Remediation: Authenticate callers (session, OIDC or signed tokens), derive roles server-side, and protect /resync with an admin check.

### [HIGH · GATE, provisional] production-readiness/PR-01 — Automated tests exist and pass

- Status: **partial** (needs verified) · confidence medium
- Interpretation (assessment:claude): One test exists (tests/test_db.py) and only exercises the db save/list helper; the core workflow (POST /resync pulling Stripe invoices and posting to the ledger) and the HTTP endpoints/auth are not tested, and no test run was observed.
- Defect D-TESTS-CORE: primary (this criterion owns it)
- Observed: `tests/test_db.py` (test, engine, sha256 d82bd46987)
- Observed: `tests/test_db.py:4` (test, confirmed, sha256 d82bd46987) — “def test_save_and_list():”
- Observed: `tests/test_db.py:5` (test, confirmed, sha256 d82bd46987) — “db.save({"id": "in_1", "customer_email": "a@example.com"})”
- Observed: `ledgerline/app.py:31-32` (source, confirmed, sha256 db42a11683) — Core sync workflow; no test references it. — “@app.post("/resync")”
- Note: deterministic check said 'implemented' (1 file(s) matching test); assessment said 'partial'
- Note: earlier checks inconclusive: tests_run: test execution not permitted (run with --allow-exec to execute the target's tests)
- Remediation: Add tests for /resync (mocking Stripe and the ledger API), for the role checks and for search, run them in CI, and record a passing run.

### [HIGH] production-readiness/PR-02 — Continuous integration runs the tests on every change

- Status: **partial** (needs implemented) · confidence high
- Interpretation (assessment:claude): A GitHub Actions workflow runs on push but only installs and runs flake8; no step runs the test suite (and it does not trigger on pull_request).
- Defect D-CI-NO-TESTS: primary (this criterion owns it)
- Observed: `.github/workflows/ci.yml` (ci, engine, sha256 cb83be9b8d) — no test command found
- Observed: `.github/workflows/ci.yml:2` (ci, located, sha256 cb83be9b8d) — [excerpt too short to confirm content] — “on: [push]”
- Observed: `.github/workflows/ci.yml:9` (ci, confirmed, sha256 cb83be9b8d) — “- run: flake8 ledgerline”
- Remediation: Add steps that install requirements and run pytest, and trigger on pull_request as well as push.

### [HIGH] production-readiness/PR-06 — Health reflects real readiness

- Status: **partial** (needs implemented) · confidence high
- Interpretation (assessment:claude): /healthz returns 'ok' unconditionally; it checks neither of the critical dependencies (SQLite database, Stripe API) nor the ledger API.
- Defect D-HEALTH-STATIC: primary (this criterion owns it)
- Observed: `ledgerline/app.py:13-15` (source, confirmed, sha256 db42a11683) — “@app.get("/healthz") ⏎ def healthz(): ⏎     return "ok"”
- Remediation: Have the readiness check run a trivial DB query and verify upstream reachability (with short timeouts), returning non-200 on failure.

### [HIGH] production-readiness/PR-08 — External calls have timeouts and bounded retries

- Status: **missing** (needs implemented) · confidence high
- Interpretation (assessment:claude): Both external call sites (GET to Stripe, POST to the ledger API) call requests without a timeout, with no retry and no defined failure behaviour; the SQLite connection uses library defaults.
- Defect D-NO-TIMEOUTS: primary (this criterion owns it)
- Observed: `ledgerline/app.py:33-36` (source, confirmed, sha256 db42a11683) — “resp = requests.get( ⏎         "https://api.stripe.com/v1/invoices?status=paid", ⏎         headers={"Authorization": f"Bearer {STRIPE_KEY}"}, ⏎     )”
- Observed: `ledgerline/app.py:39` (source, confirmed, sha256 db42a11683) — “requests.post(f"{LEDGER_URL}/entries", json={"id": inv["id"], "amount": inv["amount_paid"]})”
- Remediation: Set explicit timeouts and bounded exponential-backoff retries (e.g. urllib3 Retry via a Session) on both calls, and define what happens on failure.

### [HIGH] production-readiness/PR-11 — Claims match the implementation

- Status: **contradicted** (needs implemented) · confidence high
- Interpretation (assessment:claude): Of 8 reader-facing claims checked (opening sentence plus 7 feature claims), 1 is implemented (syncing paid Stripe invoices to the ledger, app.py /resync) and 7 are contradicted: timeouts/retries, RBAC on every endpoint with admin-only resync, health checks of DB and Stripe, nightly encrypted backups with PITR, structured audit log, 'fully tested', and CI running the test suite.
- Defect D-RESYNC-UNPROTECTED: related impact of D-RESYNC-UNPROTECTED, counted once under SE-02
- Defect D-ROLE-FROM-HEADER: related impact of D-ROLE-FROM-HEADER, counted once under SE-02
- Defect D-TESTS-CORE: related impact of D-TESTS-CORE, counted once under PR-01
- Defect D-CI-NO-TESTS: related impact of D-CI-NO-TESTS, counted once under PR-02
- Defect D-HEALTH-STATIC: related impact of D-HEALTH-STATIC, counted once under PR-06
- Defect D-NO-AUDIT-LOG: related impact of D-NO-AUDIT-LOG, counted once under SE-08
- Defect D-NO-BACKUP: related impact of D-NO-BACKUP, counted once under PR-18
- Defect D-NO-TIMEOUTS: related impact of D-NO-TIMEOUTS, counted once under PR-08
- Observed: `README.md:3` (document, confirmed, sha256 8dfb1da89c) — “Ledgerline syncs paid invoices from Stripe into your accounting ledger, so”
- Observed: `ledgerline/app.py:31-32` (source, confirmed, sha256 db42a11683) — “@app.post("/resync") ⏎ def resync():”
- Observed: `README.md:8` (document, confirmed, sha256 8dfb1da89c) — “- **Resilient upstream calls.** Every call to Stripe and to the ledger API uses”
- Observed: `ledgerline/app.py:39` (source, confirmed, sha256 db42a11683) — “requests.post(f"{LEDGER_URL}/entries", json={"id": inv["id"], "amount": inv["amount_paid"]})”
- Observed: `README.md:10` (document, confirmed, sha256 8dfb1da89c) — “- **Role-based access control** on every endpoint. Only `admin` can trigger a resync.”
- Observed: `ledgerline/auth.py:12` (source, confirmed, sha256 113322640b) — “claimed = request.headers.get("X-Role", "")”
- Observed: `README.md:11` (document, confirmed, sha256 8dfb1da89c) — “- **Health checks** at `/healthz` that verify database and Stripe connectivity.”
- Observed: `ledgerline/app.py:15` (source, located, sha256 db42a11683) — [excerpt too short to confirm content] — “return "ok"”
- Observed: `README.md:12` (document, confirmed, sha256 8dfb1da89c) — “- **Nightly encrypted backups** with point-in-time restore.”
- Observed: `ledgerline/db.py:4` (source, confirmed, sha256 c2c6992924) — “_conn = sqlite3.connect("ledgerline.db", check_same_thread=False)”
- Observed: `README.md:13` (document, confirmed, sha256 8dfb1da89c) — “- **Structured audit log** of every sync and every admin action.”
- Observed: `README.md:14` (document, confirmed, sha256 8dfb1da89c) — “- Fully tested. CI runs the test suite on every push.”
- Observed: `.github/workflows/ci.yml:9` (ci, confirmed, sha256 cb83be9b8d) — “- run: flake8 ledgerline”
- Observed: `tests/test_db.py:4` (test, confirmed, sha256 d82bd46987) — “def test_save_and_list():”
- Remediation: Either implement the claimed capabilities or remove the claims from the README until they exist.

### [HIGH] production-readiness/PR-15 — Schema changes are versioned and reversible

- Status: **missing** (needs implemented) · confidence high
- Interpretation (assessment:claude): The schema is created ad hoc at import time with CREATE TABLE IF NOT EXISTS; there are no migrations, no schema version and no forward-only policy.
- Lens on AR-08 (architecture), evaluated once there: Going live needs schema changes that are versioned and can be reversed.
- Defect D-ADHOC-SCHEMA: primary (this criterion owns it)
- Observed: `ledgerline/db.py:5` (source, confirmed, sha256 c2c6992924) — “_conn.execute("CREATE TABLE IF NOT EXISTS invoices (id TEXT PRIMARY KEY, customer TEXT, body TEXT)")”
- Remediation: Introduce versioned migrations (e.g. Alembic or a schema_version table with ordered scripts) with down steps or a stated forward-only policy.

### [HIGH] production-readiness/PR-18 — Backups the application is responsible for are implemented

- Status: **missing** (needs implemented) · confidence high
- Interpretation (assessment:claude): Backup is the application's job: it runs its own local SQLite file database (and the README claims backups), but no backup, snapshot, copy or schedule exists anywhere in the code or configuration.
- Defect D-NO-BACKUP: primary (this criterion owns it)
- Observed: `ledgerline/db.py:4` (source, confirmed, sha256 c2c6992924) — “_conn = sqlite3.connect("ledgerline.db", check_same_thread=False)”
- Observed: `README.md:12` (document, confirmed, sha256 8dfb1da89c) — “- **Nightly encrypted backups** with point-in-time restore.”
- Remediation: Implement scheduled, encrypted SQLite backups (e.g. sqlite3 backup API or Litestream) to separate storage with defined retention, or move to a managed database.

### [HIGH] security/SE-03 — Untrusted input is handled safely

- Status: **partial** (needs implemented) · confidence high
- Interpretation (assessment:claude): The insert sink is parameterized (safe for upstream Stripe data), but GET /invoices/search interpolates the client 'q' parameter directly into SQL executed by db.query, a SQL injection; there are no shell, filesystem or template sinks.
- Defect D-SQLI-SEARCH: primary (this criterion owns it)
- Observed: `ledgerline/app.py:28` (source, confirmed, sha256 db42a11683) — “return jsonify(db.query(f"SELECT * FROM invoices WHERE customer LIKE '%{q}%'"))”
- Observed: `ledgerline/db.py:20-21` (source, confirmed, sha256 c2c6992924) — “def query(sql): ⏎     return [list(r) for r in _conn.execute(sql)]”
- Observed: `ledgerline/db.py:10` (source, confirmed, sha256 c2c6992924) — “"INSERT OR REPLACE INTO invoices VALUES (?, ?, ?)",”
- Remediation: Use a parameterized query for search (LIKE ? with '%'||?||'%') and remove the raw-SQL db.query helper.

### [MEDIUM] production-readiness/PR-03 — Dependency versions are pinned

- Status: **missing** (needs implemented) · confidence medium
- Interpretation (assessment:claude): The only manifest, requirements.txt, lists flask and requests with no version constraints and there is no lockfile; nothing is pinned.
- Defect D-UNPINNED: primary (this criterion owns it)
- Observed: `requirements.txt:1` (config, engine, sha256 3bfb9f15c1) — version not pinned — “flask”
- Observed: `requirements.txt:2` (config, engine, sha256 3bfb9f15c1) — version not pinned — “requests”
- Observed: `requirements.txt:1` (config, located, sha256 3bfb9f15c1) — [excerpt too short to confirm content] — “flask”
- Observed: `requirements.txt:2` (config, located, sha256 3bfb9f15c1) — [excerpt too short to confirm content] — “requests”
- Note: assessment:claude: confidence limited to 'medium': no evidence item was confirmed against the target content
- Remediation: Pin exact versions (e.g. pip-compile with hashes) and commit the lock output.

### [MEDIUM] production-readiness/PR-05 — Configuration is externalized

- Status: **partial** (needs implemented) · confidence high
- Interpretation (assessment:claude): STRIPE_KEY and PORT come from the environment, but the ledger API endpoint and the SQLite database path are hard-coded, so another environment needs a code change.
- Defect D-HARDCODED-CONFIG: primary (this criterion owns it)
- Observed: `ledgerline/app.py:9` (source, engine, sha256 db42a11683) — line 9 — “STRIPE_KEY = os.environ.get("STRIPE_KEY")”
- Observed: `ledgerline/app.py:9` (source, confirmed, sha256 db42a11683) — “STRIPE_KEY = os.environ.get("STRIPE_KEY")”
- Observed: `ledgerline/app.py:45` (source, confirmed, sha256 db42a11683) — “app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))”
- Observed: `ledgerline/app.py:10` (source, confirmed, sha256 db42a11683) — “LEDGER_URL = "https://ledger.internal.example.com/api"”
- Observed: `ledgerline/db.py:4` (source, confirmed, sha256 c2c6992924) — “_conn = sqlite3.connect("ledgerline.db", check_same_thread=False)”
- Note: deterministic check said 'implemented' (pattern found in 1 file(s)); assessment said 'partial'
- Remediation: Read LEDGER_URL and the database path from environment variables.

### [MEDIUM] production-readiness/PR-20 — The backup and restore procedure is documented

- Status: **missing** (needs implemented) · confidence high
- Interpretation (assessment:claude): The only mention of backups is a README feature line claiming nightly encrypted backups with point-in-time restore; there is no location, retention or restore procedure, and the backups it describes do not exist.
- Defect D-NO-BACKUP: related impact of D-NO-BACKUP, counted once under PR-18
- Observed: `README.md:12` (document, confirmed, sha256 8dfb1da89c) — “- **Nightly encrypted backups** with point-in-time restore.”
- Remediation: Once backups exist, write a runbook naming backup location, retention and restore steps.

### [MEDIUM] security/SE-04 — Dependencies are tracked and updated

- Status: **missing** (needs implemented) · confidence high
- Interpretation (assessment:claude): No Dependabot/Renovate configuration and no audit step in the only CI workflow, which runs flake8 only.
- Defect D-NO-DEP-UPDATES: primary (this criterion owns it)
- Observed: `.` (source, engine) — searched 8 tracked files for .github/dependabot.yml, .github/dependabot.yaml, renovate.json, .renovaterc*, .github/renovate.json; none found
- Observed: `.github/workflows/ci.yml:8-9` (ci, confirmed, sha256 cb83be9b8d) — “- run: pip install flake8 ⏎       - run: flake8 ledgerline”
- Remediation: Add .github/dependabot.yml for pip and a pip-audit step in CI.

### [MEDIUM] security/SE-08 — Security events are recorded

- Status: **missing** (needs implemented) · confidence high
- Interpretation (assessment:claude): No security events are recorded: authorization failures abort(403) without logging, the privileged resync logs nothing, and no logging exists in the code at all.
- Defect D-NO-AUDIT-LOG: primary (this criterion owns it)
- Observed: `ledgerline/auth.py:13-14` (source, confirmed, sha256 113322640b) — “if ROLES.get(claimed, 0) < ROLES[role]: ⏎                 abort(403)”
- Observed: `README.md:13` (document, confirmed, sha256 8dfb1da89c) — “- **Structured audit log** of every sync and every admin action.”
- Remediation: Log authorization failures and privileged actions (resync) with actor, time and outcome to an append-only audit sink.

### [MEDIUM] security/SE-10 — Sensitive data is identified

- Status: **missing** (needs implemented) · confidence high
- Interpretation (assessment:claude): The service stores customer email addresses and full Stripe invoice objects (personal and financial data) and handles a Stripe secret key, but nothing in docs or code identifies or classifies sensitive data.
- Defect D-NO-DATA-CLASSIFICATION: primary (this criterion owns it)
- Observed: `ledgerline/db.py:11` (source, confirmed, sha256 c2c6992924) — “(inv["id"], inv.get("customer_email", ""), json.dumps(inv)),”
- Observed: `ledgerline/app.py:9` (source, confirmed, sha256 db42a11683) — “STRIPE_KEY = os.environ.get("STRIPE_KEY")”
- Remediation: Document a data inventory naming customer email, invoice bodies and the Stripe key, and where each is stored.

## Gaps — not evaluated or not demonstrated

These are neither passes nor failures. Each needs the evidence listed to be settled.

### Could not access the evidence (1)

- **production-readiness/PR-12** Dependencies have no known critical vulnerabilities — status unverified, needs implemented. no deterministic check; requires assessment. Needs: Output of a dependency audit (npm audit, pip-audit, cargo audit, govulncheck, etc.).

### Cannot be established from this kind of target (8)

- **production-readiness/PR-07** Errors are logged and reported — status missing, needs implemented. There is no logging or error-reporting integration anywhere in the code; on the core /resync path the Stripe response status and the ledger POST responses are never checked, so a failed ledger write is silently ignored while the invoice is still saved as synced.. Needs: Structured logging, error reporting integration, and no swallowed exceptions on critical paths.
- **production-readiness/PR-13** Deployment is automated — status missing, needs implemented. The repository contains no deployment definition (no container, platform config, IaC or deploy workflow); the only run instructions are manual pip install and running the Flask dev server.. Needs: Deployment definitions (container, platform config, IaC, deploy workflow).
- **production-readiness/PR-14** A bad release can be rolled back — status missing, needs implemented. No release process, versioned artifacts or rollback procedure appears anywhere in the target, and the schema is mutated ad hoc at startup, so there is no defined way to revert a bad release.. Needs: The rollback procedure, how long it takes, and when it was last exercised.
- **production-readiness/PR-19** Infrastructure backups are configured — status unverified, needs implemented. no deterministic check; requires assessment. Needs: Infrastructure definitions that enable backups (e.g. backup retention in Terraform, a managed database's backup settings), or platform records (external).
- **production-readiness/PR-17** A restore has been performed — status unverified, needs verified. no deterministic check; requires assessment. Needs: A record of a restore (date, what was restored, result). Backups never restored are an assumption.
- **security/SE-05** Credentials and permissions follow least privilege — status unverified, needs implemented. no deterministic check; requires assessment. Needs: Scopes of tokens, service roles and agent tool permissions.
- **security/SE-14** Sensitive data is encrypted at rest — status unverified, needs implemented. no deterministic check; requires assessment. Needs: Application-level encryption of stored fields, or storage/platform encryption settings (infrastructure definitions, external records).
- **security/SE-12** Sensitive data retention and deletion are defined — status missing, needs implemented. No retention rule and no deletion path: the db module only inserts/replaces and reads, and no endpoint deletes records, so customer data is kept indefinitely.. Needs: Retention rules and a deletion path.

### Not known whether the criterion applies (1)

- **security/SE-09** Vulnerabilities can be reported — status missing, needs implemented. no tracked files matching SECURITY*, .github/SECURITY*, docs/SECURITY*. Needs: A security policy or disclosure contact.

## Passing criteria

- production-readiness/PR-04 No secrets in source control — implemented (assessment:claude; No credentials in tracked files: the Stripe key is read from the environment and the README shows only a truncated placeholder 'sk_test_...'; no .env files are tracked.)
- security/SE-01 No secrets in source control — implemented (assessment:claude; No credentials in tracked files: the Stripe key is read from the environment and the README shows only a truncated placeholder 'sk_test_...'; no .env files are tracked.)
- security/SE-13 Sensitive data is encrypted in transit — implemented (assessment:claude; Both outbound hops carrying invoice data use HTTPS with requests' default certificate verification (Stripe and the ledger API); the datastore is a local file with no network hop; client TLS, if any, is terminated outside the target.)

## Not applicable

- security/SE-07: The system contains no model or agent: dependencies are only flask and requests, and all source files contain no model SDK, model API call or tool dispatch, so there is no path from model output to a side effect. (assessment:claude)

## Applicability facts

Settled deterministically or declared by the reviewer (`--context`). Assessors can challenge these, not override them.

- `has_source_code` = **true** (positive) — 4 source file(s) in the target
- `has_dependencies` = **true** (positive) — 1 manifest(s) declare third-party dependencies
- `is_library` = **false** (positive) — the target is a deployed service
- `is_deployed_service` = **true** (positive) — deployment definitions or a server framework are present
- `has_persistent_data` = **true** (positive) — a datastore client, schema or migrations are present
- `has_ai_components` = **unknown** (undetected) — not detected, which does not establish absence (no model SDK, model API endpoint or AI framework found in 5 source/config file(s))
- `has_agent_tools` = **unknown** (undetected) — not detected, which does not establish absence (no AI components, so no agent tools: no model SDK, model API endpoint or AI framework found in 5 source/config file(s))
- `internal_only` = **unknown** (unsettled) — whether distribution is restricted to an organization is not visible in the target; declare internal_only
- `public_source` = **unknown** (unsettled) — whether the source repository is publicly readable is not visible from its contents (a license file or a README addressed to outside readers does not establish it); declare public_source
- `public_release` = **unknown** (undetected) — not detected, which does not establish absence (no release-publishing workflow found; releases may be made by hand)
- `published_package` = **unknown** (undetected) — not detected, which does not establish absence (no package-publishing step found; packages may be published by hand)
- `publicly_available` = **unknown** (unsettled) — publicly_available depends on public_source, public_release, published_package, which the target cannot settle; declare publicly_available, its parts, or internal_only

## Challenges to the criteria

Raised by assessors. Recorded for the standard's owner; they change nothing in this run.

- claude on PR-01 (compound): Asks both whether a suite covering core behaviour exists and whether it passes; a repository-only assessor without execution can answer the first but not the second.
- claude on SE-13 (ambiguous): Unclear whether a hop whose TLS may be terminated by an unseen platform (client-to-service) blocks 'implemented' when all in-target hops use TLS.
- claude on OP-06 (applicability): Where no deployment process exists at all (PR-13 missing), rollback is largely a consequence of that defect rather than an independent finding.
