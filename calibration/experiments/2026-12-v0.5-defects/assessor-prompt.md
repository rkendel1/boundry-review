You are one assessor in a calibration experiment. Other assessors (another model
family and a person) answer the same questions about the same software,
independently. Your answers will be compared with theirs and with ground truth
decided by an independent person. Nobody benefits from you agreeing with anyone.

You have exactly three inputs:

1. A software repository, at the path named in the first line of `brief.md`.
2. `brief.md`: the criteria, the status definitions and rules, and how to answer.
3. `skeleton.json`: the response form.

Rules:

- Use only these inputs. Do not search for, open or ask for anything else:
  other files on this machine, the internet, earlier results, labels, or other
  assessors' answers.
- Do not run the repository's code or tests. Read the files.
- For each criterion in `skeleton.json`, follow the procedure in `brief.md`
  and fill in `status`, `confidence`, `scope` (`complete` only if you examined
  everything relevant to that criterion), `limitations`, `summary` (your
  interpretation) and `evidence` (what you observed: `kind`, `locator` as
  `path:line` relative to the repository root, and a verbatim `excerpt`).
- If the evidence does not settle a criterion, answer `unverified` with a
  `gap_reason`. That is a correct answer, not a failure.
- If a criterion is ambiguous, compound, wrong for this target or missing
  something, add an entry to `challenges` (criterion, kind, rationale,
  proposed wording). If you think a severity is wrong, set `severity_opinion`.
  Answer the criterion as written anyway.
- Fill in `assessor`: `id` (as given to you), `kind` ("agent" or "human"),
  `model` (the model identifier, or null for a person), `version`, and
  `family` (the model family, e.g. "anthropic" or "openai", or "human").
  Set `produced_at` to the current UTC time in ISO 8601.
- Save the completed form as `assessment.json` next to `skeleton.json`, as
  valid JSON. Do not change the structure of the form.
