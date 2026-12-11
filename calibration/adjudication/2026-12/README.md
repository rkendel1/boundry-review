# Adjudication round 2026-12 (library 2.1.0)

> **Superseded on 2026-12-11 by `../2026-12-r2/`. Do not send these packets.**
>
> - They were issued (ledger entries 5 and 6) but never sent to an adjudicator.
> - Their form lacks the `not_standards_author` attestation and the conflicts-of-interest statement that v0.5 requires.
> - They are kept unchanged as part of the record. The text below is the original.

Status: **packets issued (ledger entries 5 and 6). No adjudicator has been
engaged, and no record exists.** There is no ground truth yet.

This README is for whoever runs the adjudication. It is **not** part of any
packet. Send an adjudicator only the contents of `target-1/` or `target-2/`,
for example as an archive of that directory. Never send this file, the
repository, or the ledger.

| Packet | Fixture (do not tell the adjudicator) | Digest |
|---|---|---|
| `target-1/` | claims-gap | `c5bd743c0b811dfae8d9ce1285e6d292a9bfbbaffa2ae7f086c6d3d045f11e7e` |
| `target-2/` | agent-overreach | `8e590dfbabd09ec97c3cb3fc0e52f4fbb1b2bdb9810b5931244f9f88c44c2737` |

## Who may adjudicate

The adjudicator must be a person who:

- did not write the targets, the engine or the labels;
- has not seen the labels, any assessment, any agreement result or the label review;
- is not an assessor in the same round.

They attest to each of these in the form (`adjudicator.independence`). A
record with any attestation false or missing is refused as ground truth. Two
independent adjudicators are better than one. Where they disagree, the label
becomes *disputed*, and nobody picks between them.

## What the packet contains

- `target/`: the repository files;
- `criteria.md` and `criteria.json`: the definitions, status definitions and rules;
- `INSTRUCTIONS.md`: the adjudication questions;
- `adjudication-form.json`;
- `MANIFEST.json`: per-file hashes.

It contains no labels, no assessor output, no engine results, and no
internal fixture names. `boundry-review packet` builds it from the target and
the library alone, so these cannot get in.

## When a record comes back

Run these from the repository root:

```bash
boundry-review adjudication records/target-1.<name>.json --packet calibration/adjudication/2026-12/target-1 \
  --library durable-representation@2.1.0
```

```bash
boundry-review ledger append --kind adjudication_recorded --fixture claims-gap \
  --file calibration/adjudication/2026-12/records/target-1.<name>.json \
  --packet c5bd743c0b811dfae8d9ce1285e6d292a9bfbbaffa2ae7f086c6d3d045f11e7e \
  --actor-kind human --actor-id <name> --note "received <date>, unedited"
```

Commit the record unedited. A correction is a new record and a new ledger
entry, never an edit. Then score: see `calibration/experiments/2026-12-v0.4/README.md`.

## Rebuild check

The packets are deterministic. Rebuilding from the same commit and library
must give the same digest:

```bash
python tests/detrepo.py calibration/targets/claims-gap /tmp/x/target-1
```

```bash
boundry-review packet production-readiness,security /tmp/x/target-1 --name target-1 --out /tmp/x/p1 \
  --library durable-representation@2.1.0
```

Rebuilding gives the same digest only while library 2.1.0 is unchanged.
