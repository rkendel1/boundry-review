"""Run the OpenAI assessor leg of experiment 2026-12-v0.4 through the API (no file tools).

Inputs, as for every assessor: assessor-prompt.md (verbatim), the target's brief.md and
skeleton.json, and the target's files. A chat-style model has no file access, so the
files are given in the message, each with its path, and line numbers in front of each
line as a file-reading tool shows them (the Claude leg read files with such a tool).
That, the assessor-fields line, and asking for the form as the reply instead of a saved
file, are the only differences from the Claude leg. They are written into the request
and recorded beside the output.

Usage (from the repository root; the key is read from OPENAI_API_KEY, never written):

    python calibration/experiments/2026-12-v0.4/run_openai.py target-1 /path/to/neutral/target-1 MODEL

Writes, next to this file:
    runs/target-N.openai.request.json   the exact request body (no key)
    runs/target-N.openai.response.json  the raw API response, unedited
    assessments/target-N.openai.json    the model's reply text, unedited, if it parses as JSON
Nothing is repaired. A reply that does not parse is kept in runs/ and the leg must be rerun.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
API = "https://api.openai.com/v1/responses"

HARNESS_NOTE = (
    "Harness note: you have no file access in this session. The repository's files are given below in full, "
    "each introduced by a line '=== FILE <path> ===' with the path relative to the repository root. Each line "
    "of a file is shown as '<line number><TAB><text>'; the number and the tab are not part of the file, so "
    "excerpts must not include them. Instead of saving assessment.json, reply with the completed form as one "
    "JSON object and nothing else."
)


def numbered(text: str) -> str:
    return "\n".join(f"{i}\t{line}" for i, line in enumerate(text.splitlines(), 1))


def build_input(name: str, target: Path, model: str) -> str:
    prompt = (HERE / "assessor-prompt.md").read_text()
    brief = (HERE / name / "brief.md").read_text()
    skeleton = (HERE / name / "skeleton.json").read_text()
    files = subprocess.run(["git", "-C", str(target), "ls-files"], capture_output=True, text=True,
                           check=True).stdout.split()
    parts = [prompt.rstrip(), "",
             f"Assessor fields: id openai, kind agent, model {model}, family openai.", "",
             HARNESS_NOTE, "",
             "=== brief.md ===", brief.rstrip(), "",
             "=== skeleton.json ===", skeleton.rstrip(), ""]
    for f in sorted(files):
        parts += [f"=== FILE {f} ===", numbered((target / f).read_text()), ""]
    return "\n".join(parts)


def main() -> int:
    name, target, model = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        print("OPENAI_API_KEY is not set; the leg cannot run here", file=sys.stderr)
        return 2
    body = {"model": model, "input": build_input(name, target, model),
            "reasoning": {"effort": "high"}, "text": {"format": {"type": "json_object"}}}
    runs = HERE / "runs"
    runs.mkdir(exist_ok=True)
    raw_body = json.dumps(body, indent=1, ensure_ascii=False).encode()
    (runs / f"{name}.openai.request.json").write_bytes(raw_body)
    req = urllib.request.Request(API, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=1800) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        err = e.read()
        (runs / f"{name}.openai.error.json").write_bytes(err)
        print(f"API refused the request: HTTP {e.code}: {err.decode(errors='replace')[:300]}", file=sys.stderr)
        return 3
    (runs / f"{name}.openai.response.json").write_bytes(raw)
    data = json.loads(raw)
    text = "".join(c.get("text", "") for item in data.get("output", []) if item.get("type") == "message"
                   for c in item.get("content", []) if c.get("type") == "output_text")
    try:
        json.loads(text)
    except ValueError as e:
        print(f"reply does not parse as JSON ({e}); kept in runs/, not saved as an assessment", file=sys.stderr)
        return 1
    out = HERE / "assessments" / f"{name}.openai.json"
    out.write_text(text)
    print(f"model {data.get('model')} · request sha256 {hashlib.sha256(raw_body).hexdigest()[:16]} · "
          f"saved {out.relative_to(HERE.parent.parent.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
