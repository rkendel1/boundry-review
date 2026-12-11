# Running the OpenAI leg

This could not be run from the environment that prepared the experiment,
because it has no OpenAI credential. Whoever runs it needs an OpenAI account,
and must not show the model anything beyond the inputs below.

1. Recreate both targets in neutrally named directories (`target-1`, `target-2`) with `tests/detrepo.py`, and check the commits against `README.md`.
2. Use an agent that can read files in a directory and write a file, without network or code execution beyond reading (for example an OpenAI model in an agent harness with filesystem tools restricted to one workspace). If you use a chat interface instead, paste `assessor-prompt.md`, `brief.md`, `skeleton.json` and every file of the target with its path, and save the JSON it returns.
3. For each target, put these in a fresh workspace: `assessor-prompt.md` (this directory, unchanged), `target-N/brief.md`, `target-N/skeleton.json`, and the target directory. Give the model exactly `assessor-prompt.md` as its instruction, plus one line: "Assessor fields: id openai, kind agent, model <the model identifier you used>, family openai."
4. Run each target in a separate session. No memory carries between them, and no other assessor's output is involved.
5. Save the output unedited as `assessments/target-N.openai.json`. Record the exact model identifier, the date and the harness in `assessor.version` or a note beside it. Do not fix JSON by hand. If it does not parse, rerun it and say so.
6. Record each file in the ledger (`README.md`, Isolation) before looking at any comparison.

Check the result, but do not edit it: `boundry-review run production-readiness,security <target-1> --library durable-representation@2.1.0 --assessment assessments/target-1.openai.json --no-save`. Rejected evidence is part of the result.
