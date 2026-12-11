# Adjudication round 2026-12-r2 (library 2.1.0)

Status: **packets issued (ledger entries 9 and 10). No adjudicator has been engaged, and no record exists. There is no ground truth.**

This round supersedes `../2026-12/`, whose packets were issued (ledger entries 5 and 6) but never sent to anyone.

**What is the same as round 2026-12:**

- the library (`durable-representation@2.1.0`);
- the criteria;
- the target files and the criteria text.

Holding these fixed keeps the adjudication comparable with the recorded Claude assessments and with the prepared OpenAI requests, all on 2.1.0.

**What is new in this round:**

- **One more independence attestation.** `not_standards_author`: whoever wrote the criteria cannot adjudicate them.
- **A conflicts-of-interest statement**, which is required.
- **Reasoning for every label**, and evidence for every answer except `undeterminable`, including `applies: no`.
- **An optional question, `same_defect_as`.** It lists the criteria whose failure comes from the same underlying fact. It is the only ground truth that can test the defect grouping introduced in library 2.2.0.

Records written on the old forms lack the new attestation, and `boundry-review adjudication` refuses them.

This README is for whoever runs the adjudication, and it is **not** part of any packet. Send an adjudicator only the contents of `target-1/` or `target-2/`, as an archive of that directory. Never send this file, the repository, the ledger, or anything under `calibration/experiments/`.

| Packet | Fixture (do not tell the adjudicator) | Digest |
|---|---|---|
| `target-1/` | claims-gap (production-readiness, security; 28 criteria) | `c3f96cc86bf98477017f1d892bea347f1a937dfa4080f8e8d3dd05168e6fe63a` |
| `target-2/` | agent-overreach (ai-systems; 18 criteria) | `900df521b0818ac51bf884b060a8c51c783284ff128c5e883c0c45b61e783248` |

## Who may adjudicate

**A person who:**

- did not write the targets, the engine, or the criteria being adjudicated (the standard's owner is excluded);
- has not seen labels, any assessment, any agreement result, the label review, or any report on these targets;
- is not an assessor in the same round. The human assessor and the adjudicator are different people.

**What they record.** Each of these is attested in the form, and the form also records any conflict of interest and any limitation (time, familiarity with the stack). A record with any attestation false or missing is refused as ground truth.

**Two adjudicators are better than one.** Where two disagree, the label becomes *disputed*, and nobody picks between them.

**What would not qualify.** Anyone who has read this repository's calibration documents, including the v0.4 and v0.5 reports, has seen results. That excludes the maintainer and anyone the maintainer has walked through the findings.

## Order of events, which the ledger enforces

1. **The adjudicator works alone** from the packet and returns the form.
2. **Store the form unedited** as `records/target-N.<name>.json`, then validate it:

   ```bash
   boundry-review adjudication calibration/adjudication/2026-12-r2/records/target-1.<name>.json \
     --packet calibration/adjudication/2026-12-r2/target-1 --library durable-representation@2.1.0
   ```

3. **Record it in the ledger before any comparison is run:**

   ```bash
   boundry-review ledger append --kind adjudication_recorded --fixture claims-gap \
     --file calibration/adjudication/2026-12-r2/records/target-1.<name>.json \
     --packet c3f96cc86bf98477017f1d892bea347f1a937dfa4080f8e8d3dd05168e6fe63a \
     --actor-kind human --actor-id <name> --note "received <date>, unedited; conflicts: <as stated>"
   ```

4. **Commit the record and the ledger.** A correction is a new record and a new ledger entry, never an edit.
5. **Only then score.** See `calibration/experiments/2026-12-v0.4/README.md`. `agreement --ground-truth` is refused for a record the ledger does not show as an adjudication of an issued packet, by a person.

## Rebuild check

The packets are deterministic. From the repository root:

```bash
python tests/detrepo.py calibration/targets/claims-gap /tmp/x/target-1
```

```bash
boundry-review packet production-readiness,security /tmp/x/target-1 --name target-1 --out /tmp/x/p1 \
  --library durable-representation@2.1.0
```

The digest must equal the table's. The second target is the same, with `agent-overreach` and `ai-systems`.

On 2026-12-11, both packets were rebuilt from scratch with identical digests, and `verify_packet` reported no problems for either.
