# Claude assessments, 2026-12-11 (1 of 3 assessors)

Produced by isolated Claude subagents given only the target, `brief.md` and
`skeleton.json` in a scratch directory (blindness by instruction, not by
sandbox). Recorded unedited in `assessments/`; machine-readable figures in
`claude-results.json`. Library 2.0.0, no execution, no context.

## What the engine did with them

| | claims-gap | agent-overreach |
|---|---|---|
| Outcomes submitted | 24 | 16 |
| Evidence items submitted | 52 | 52 |
| Evidence rejected by verification | 0 (0%) | 0 (0%) |
| Statuses capped by evidence kind | 0 | 0 |
| Downgraded by 2.0 status rules | 0 | 0 |
| Outcomes rejected | 0 | 1 (AI-06, see below) |
| Stale | no | no |
| Classes (pass/finding/gap/n.a.) | 2/14/9/1 | 0/12/4/0 |
| Decision | blocked (PR, SE) | blocked (AI) |

## Accuracy

**Against adjudicated labels: none exists.** No label is adjudicated, so
there is nothing to score against. This is the honest figure.

Against the author's draft labels (provisional, not validation): every
class matched (24/24 scored on claims-gap, 14/14 on agent-overreach;
disputed labels excluded). Do not read this as accuracy:

- the labels were written by the same model family that assessed, so
  shared blind spots would agree;
- many labels accept two classes (e.g. gap or finding), which makes a
  match easy;
- one assessor is not an agreement study. The OpenAI and human
  assessments are what can show disagreement.

On disputed labels (not scored): PR-16 → gap/unverified; AI-03 →
finding/missing; AR-04 (AI-08 lens) → finding/missing.

## What it found wrong with the standard (the useful part)

Challenges filed, verbatim kinds:

| Criterion | Kind | Point |
|---|---|---|
| PR-01 | compound | suite exists + covers core + passes; a trivial passing test satisfies "exists and passes" |
| PR-06 | status_definition | README claims health checks verify DB and Stripe; procedure says `partial`, but that is a claim contradicted by code |
| SE-02 | status_definition | client-controlled identity is `contradicted` only if docs claim access control; otherwise no clear status |
| SE-03 | ambiguous | one safe sink plus one injectable sink: `partial` or `missing`? |
| SE-11 | compound | transit and rest are independent controls with different visibility |
| SE-09 | applicability | README addresses an external reader, hinting public distribution the predicate cannot see |
| AI-01 | compound | cases, pass criteria, and trigger on change are separable |
| AI-02 | status_definition | no status for "cannot pass as designed" (no pass criteria) |
| AI-05 | ambiguous | overlaps AI-10 and AI-14 on the same code path; one-fact-one-finding hard to honour |
| AI-12 | compound | rules, enforcement and provider retention; the last is outside any repository |

Severity opinion: AI-08 (lens on AR-04) should be medium, not high.

**Library defect found:** the assessor marked AI-06 (delegation) `not_applicable`
because nothing is delegated, which is exactly what AI-06's procedure tells
it to do. The engine rejected that answer because AI-06 carries
`applies_when = ["has_agent_tools"]`, and that predicate holds. Having agent
tools does not mean work is delegated. The rule is wrong, and it turned a
correct assessor answer into a challenge. To fix in 2.0.1: remove the
predicate from AI-06 (leave applicability to the assessor), or add a
`delegates_work` predicate. Not changed in 2.0.0, because the experiment's
inputs are frozen.
