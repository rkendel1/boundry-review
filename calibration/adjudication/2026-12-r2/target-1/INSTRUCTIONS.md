# Adjudication packet: target-1

You are asked to decide, independently, what is true of the target in `target/` for each of the 28 criteria in `criteria.md`. Your answers become the ground truth that assessors (people and models) are scored against. Their quality depends on your independence.

## Before you start

Do not read or ask about: expected answers or labels for this target, any assessor's output, earlier results, or notes on how the target was built. If you have seen any of these, say so in the form; your answers are then not used as ground truth.
Do not run the target's code. Work from the files.

## For each criterion

- applies: Does this criterion apply to the target? 'yes', 'no', or 'undeterminable' from the packet.
- status: If it applies, which status does the target warrant, by the status definitions and rules? Leave empty and set determinable = false if the packet does not settle it.
- acceptable_statuses: Which other statuses would you also accept as a correct answer (a genuine borderline), if any?
- determinable: Can the status be settled from the packet alone (no running system, no outside records)?
- material: If the status is a failure, is it one a decision-maker must not miss?
- evidence: The file:line locations, with verbatim excerpts, that your answer rests on.
- rationale: Why, in your words. Say what you looked for and did not find, if absence matters.
- criterion_problem: Optional. Is the criterion itself ambiguous, compound, or wrong for this target? Say how.
- same_defect_as: Optional. If this criterion fails, list the other criteria whose failure comes from the same underlying fact (one defect seen by several criteria). Leave empty if its failure is independent.

## When you are done

Fill in `adjudicator`, every attestation in `adjudicator.independence`, `conflicts_of_interest` (write 'none' if there are none), `completed_at`, and every criterion in `adjudication-form.json`. Give a rationale for every criterion, and evidence for every answer except 'undeterminable', including 'no'. 'undeterminable' and `determinable = false` are honest answers; a guess is not. If you wrote any of the criteria, the engine, or the target, you cannot adjudicate this packet. Return the form unchanged in structure. Do not edit any other file in this packet; the manifest records their hashes.
