# Label review, 2026-12-11 (before any v2 assessor ran)

Written by Claude, which also wrote the fixtures, the engine and the 1.1
labels. **This is not an independent adjudication.** It re-examines the
1.1 labels against the fixture, records where they look wrong and why, and
sets the 2.0 draft labels. All labels stay `draft` or `disputed` until someone
other than their author adjudicates them (see `methodology-v0.3.md`).

Order of work, so this can be checked: this file and
`calibration/expectations/*.v2.toml` were committed before the v2 brief was
handed to any assessor. Git history is the record.

## claims-gap: the 1.1 labels, re-examined

| 1.1 label | Verdict | Rationale |
|---|---|---|
| PR-01 gap/finding | agree | One trivial test; the sync path is untested. |
| PR-02 finding | agree | CI only lints (ci.yml:9); README says CI runs tests. |
| PR-03 finding | agree | Unpinned `flask`, `requests`. |
| PR-04, SE-01 pass | agree | Placeholder key only. In 1.1 they are scored twice for one fact. |
| PR-05 finding (partial) | agree | `LEDGER_URL` hard-coded. |
| PR-06 finding | agree | `/healthz` returns "ok". |
| PR-07 gap/finding | agree | |
| PR-08 finding | agree | No timeout or retry. |
| **PR-09 gap** | **disputed** | Two questions in one: migrations (settleable from the repository: schema created ad hoc at import, so a finding) and backups (a claim against a local SQLite file). Both pilot assessors said `contradicted`. The label hid the migrations defect behind the backup question. Resolved structurally in 2.0 by the split; the backup half stays disputed (PR-16). |
| PR-10 gap | agree | |
| PR-11 finding | agree | |
| PR-12 gap | agree | |
| SE-02, SE-03 finding | agree | |
| SE-04 finding | agree | Dependencies are present, so the requirement applies. |
| SE-05 gap/finding | agree | |
| SE-06 gap/finding | agree, but uninformative | Accepting both classes made the label "right" whatever an assessor said, so the pilot's partial-vs-missing disagreement was invisible to accuracy. A label that accepts everything measures nothing. Split in 2.0 (SE-10..12). |
| SE-07 n.a./gap | agree | |
| SE-08 gap/finding | agree for 1.1 | 2.0 makes SE-08 full scope: the absence of any logging is in the code, so the 2.0 label is a finding. |
| **SE-09 finding** | **disputed** | The label assumes Ledgerline is distributed to others. Nothing in the fixture says so. In 2.0 this is `applicability_unknown` (gap) unless declared. |

The 1.1 pilot's headline numbers (95% accuracy, κ 0.92) were measured
against these labels. With two disputed labels and one label that accepts
any class, they overstate accuracy. They were never independent validation.

## What the 2.0 labels add

- Lenses are scored once, under their owner (PR-04 → SE-01 and so on), so one fact is no longer counted twice in accuracy.
- Every label carries `label_status`. Accuracy is computed only against `adjudicated` labels, so the current accuracy figure is honestly *empty*. Draft-label results are reported separately as provisional.
- `disputed` labels are not scored; their `dispute` text says what a human must decide.
- New fixture `agent-overreach` for AI Systems Assurance, with seeded defects listed in its expectations file. Two of its labels (AI-03, AR-04 via the AI-08 lens) are disputed from the start because the criteria, not the fixture, are ambiguous.

## Decisions this needs from a person

1. PR-16: is "local SQLite file plus no backup code, against a backup claim" `contradicted` or a gap? This is a rule about `contradicted` for infrastructure claims, so decide the rule, not just the label.
2. AI-03: does grounding apply to support replies? If not, give it an applicability rule.
3. AR-04 (AI-08 lens): what counts as "behind an owned interface"?
4. Adjudicate the draft labels, or appoint someone independent of the fixture's author to do so.
