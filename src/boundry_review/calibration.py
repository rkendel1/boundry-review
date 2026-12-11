"""Calibration governance: blinded adjudication packets, adjudication records, and a ledger.

Why this exists. Agreement between assessors says nothing about whether they
are right, and labels written by the author of a fixture validate that
author's assumptions. Ground truth has to come from someone independent, who
decides without seeing the expected answers or any assessor's conclusions, and
its history has to be checkable afterwards. Three pieces:

Packet (`boundry-review packet`)
    What an independent adjudicator receives: the target's files, the
    criterion definitions, the status definitions and rules, the adjudication
    questions and a form. Deterministic: the same target, library and
    selection give the same packet digest. Built only from the target and the
    library, so it cannot contain labels, assessments, label reviews or engine
    results; the manifest states those exclusions.

Adjudication record (the completed form)
    Accepted only from a person (`adjudicator.kind = "human"`) who attests
    independence (not the author of the target or of the engine, has not seen labels,
    assessments or results), for the packet digest it names. Each criterion:
    applies?, status, other acceptable statuses, determinable?, material?,
    rationale, evidence. `ground_truth()` turns records into adjudicated
    labels for `agreement`; criteria on which several adjudicators disagree
    become disputed labels, never a silent choice.

Ledger (`calibration/ledger.jsonl`, `boundry-review ledger`)
    Append-only, hash-chained. Records when labels were frozen, packets
    issued, assessments recorded, adjudications recorded and labels revised,
    with the sha256 of each file. `verify` checks the chain and the order:
    assessments after labels were frozen; adjudications only from a person
    and only for an issued packet; label revisions after any result was seen
    are marked post-observation. Entries can cite a git commit; verify then
    checks the recorded hashes against the file contents at that commit.

Nothing here makes a judgment. It records who decided what, on what, and when.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import subprocess
from pathlib import Path

from . import __version__
from .engine import classify

PACKET_SCHEMA = "boundry-review/adjudication-packet@1"
ADJUDICATION_SCHEMA = "boundry-review/adjudication@1"
LEDGER_SCHEMA = "boundry-review/ledger-entry@1"

EXCLUDED = [
    "expected labels (calibration expectations), draft or adjudicated",
    "any assessor's assessment, brief responses, challenges or severity opinions",
    "label reviews, disagreement reports, agreement results",
    "engine results: deterministic check outcomes, applicability facts, reports",
    "notes on how the target was constructed, and its internal name (names can hint at answers)",
]

INDEPENDENCE = ("not_target_author", "not_engine_author", "not_standards_author", "has_not_seen_labels",
                "has_not_seen_assessments", "has_not_seen_results")
# v0.5: an author of the criteria being adjudicated validates their own assumptions, as a fixture author
# would. Records for forms issued before v0.5 lack this attestation and are refused until it is given.

QUESTIONS = [
    "applies: Does this criterion apply to the target? 'yes', 'no', or 'undeterminable' from the packet.",
    "status: If it applies, which status does the target warrant, by the status definitions and rules? "
    "Leave empty and set determinable = false if the packet does not settle it.",
    "acceptable_statuses: Which other statuses would you also accept as a correct answer (a genuine borderline), "
    "if any?",
    "determinable: Can the status be settled from the packet alone (no running system, no outside records)?",
    "material: If the status is a failure, is it one a decision-maker must not miss?",
    "evidence: The file:line locations, with verbatim excerpts, that your answer rests on.",
    "rationale: Why, in your words. Say what you looked for and did not find, if absence matters.",
    "criterion_problem: Optional. Is the criterion itself ambiguous, compound, or wrong for this target? Say how.",
    "same_defect_as: Optional. If this criterion fails, list the other criteria whose failure comes from the same "
    "underlying fact (one defect seen by several criteria). Leave empty if its failure is independent.",
]


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


# --- packet -----------------------------------------------------------------------

def _criteria(library, disciplines, target_kind: str) -> list[dict]:
    out, seen = [], set()
    for d in disciplines:
        if target_kind not in d.targets:
            continue
        for c in d.criteria:
            if target_kind not in c.targets:
                continue
            o = library.owner(c)
            if o.id in seen:
                continue
            seen.add(o.id)
            od = library.disciplines.get(o.discipline)
            out.append({
                "criterion": o.id, "discipline": o.discipline, "title": o.title, "question": o.question,
                "kind": o.kind, "pass_at": o.pass_at, "severity": o.severity, "gate": o.gate,
                "gate_status": o.gate_status if o.gate else None, "scope": o.scope_for(target_kind),
                "applies_when": list(dict.fromkeys((*(od.applies_when if od else ()), *o.applies_when))),
                "applies_unless": list(o.applies_unless),
                "required_evidence": o.evidence, "procedure": o.procedure,
                "also_read_by": [{"criterion": x.id, "discipline": x.discipline, "lens": x.lens}
                                 for x in library.lenses(o.id)],
            })
    return out


def _criteria_md(std, crits: list[dict]) -> str:
    L = [f"# Criteria and status definitions ({std.id} {std.version})", "",
         "Answer every criterion in adjudication-form.json from the files in target/ only.", "",
         "## Statuses", ""]
    for s in std.raw.get("statuses", []):
        L.append(f"- `{s['id']}`: {s.get('definition') or s.get('meaning', '')}")
    if std.raw.get("status_rules"):
        L += ["", "## Status rules", ""] + [f"- {r['text']}" for r in std.raw["status_rules"]]
    L += ["", "## Scope", "",
          "- `full`: the target can settle the criterion.",
          "- `partial`: the target shows only part of the picture; absence or a pass here is not conclusive.",
          "- `external`: the capability may be provided outside the target (infrastructure, a provider). The target "
          "can show it is present, never that it is absent.", "",
          "## Criteria", ""]
    for c in crits:
        gate = (" · GATE" + (" (provisional)" if c["gate_status"] == "provisional" else "")) if c["gate"] else ""
        L += [f"### {c['criterion']} — {c['title']} ({c['discipline']})", "",
              f"- Question: {c['question']}",
              f"- Kind: {c['kind']} · passes at `{c['pass_at']}` · severity {c['severity']}{gate} · scope {c['scope']}"]
        if c["applies_when"] or c["applies_unless"]:
            L.append("- Applicability rule: applies when " + (", ".join(c["applies_when"]) or "always")
                     + (f"; not when {', '.join(c['applies_unless'])}" if c["applies_unless"] else "")
                     + ". Decide yourself whether these hold for the target.")
        L += [f"- Required evidence: {c['required_evidence']}", f"- Procedure: {c['procedure']}"]
        for ln in c["also_read_by"]:
            L.append(f"- Also read by {ln['discipline']} ({ln['criterion']}): {ln['lens']}")
        L.append("")
    return "\n".join(L)


def _instructions(fixture: str, n: int) -> str:
    return "\n".join([
        f"# Adjudication packet: {fixture}", "",
        "You are asked to decide, independently, what is true of the target in `target/` for each of the "
        f"{n} criteria in `criteria.md`. Your answers become the ground truth that assessors (people and models) "
        "are scored against. Their quality depends on your independence.", "",
        "## Before you start", "",
        "Do not read or ask about: expected answers or labels for this target, any assessor's output, earlier "
        "results, or notes on how the target was built. If you have seen any of these, say so in the form; your "
        "answers are then not used as ground truth.",
        "Do not run the target's code. Work from the files.", "",
        "## For each criterion", ""] + [f"- {q}" for q in QUESTIONS] + [
        "", "## When you are done", "",
        "Fill in `adjudicator`, every attestation in `adjudicator.independence`, `conflicts_of_interest` (write "
        "'none' if there are none), `completed_at`, and every criterion in `adjudication-form.json`. Give a "
        "rationale for every criterion, and evidence for every answer except 'undeterminable', including 'no'. "
        "'undeterminable' and `determinable = false` are honest answers; a guess is not. If you wrote any of the "
        "criteria, the engine, or the target, you cannot adjudicate this packet. Return the form unchanged in structure. Do not edit any other file in this packet; the "
        "manifest records their hashes.", ""])


def build_packet(library, disciplines, target, out: Path, name: str) -> dict:
    """Write a blinded adjudication packet to `out` (which must be empty or absent). Returns the manifest.

    `name` is the only name the adjudicator sees. Use a neutral one ("target-1"): a fixture's
    internal name can hint at the answer. The ledger's packet_issued entry links name and fixture."""
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise ValueError(f"{out} is not empty")
    std = library.standard
    target.path_kinds = std.path_kinds
    files: dict[str, bytes] = {}
    for f in target.files:
        data = target.read_bytes(f)
        if data is not None:
            files[f"target/{f}"] = data
    crits = _criteria(library, disciplines, target.kind)
    form = {"schema": ADJUDICATION_SCHEMA, "name": name, "packet": None,
            "standard": {"id": std.id, "version": std.version}, "library_digest": library.digest,
            "adjudicator": {"name": "", "kind": "human", "affiliation": "", "contact": "",
                            "independence": {k: None for k in INDEPENDENCE}, "conflicts_of_interest": "",
                            "limitations": "", "statement": "", "time_spent_minutes": None},
            "completed_at": "",
            "criteria": [{"criterion": c["criterion"], "applies": "", "status": "", "acceptable_statuses": [],
                          "determinable": None, "material": None, "evidence": [], "rationale": "",
                          "criterion_problem": "", "same_defect_as": []} for c in crits]}
    fp = target.fingerprint
    content_digest = target.content_digest()
    files["TARGET.json"] = json.dumps({"kind": target.kind, "commit": fp.get("commit"),
                                       "content_digest": content_digest,
                                       "files": len([k for k in files if k.startswith("target/")])},
                                      indent=2).encode() + b"\n"
    files["criteria.md"] = _criteria_md(std, crits).encode()
    files["criteria.json"] = json.dumps(crits, indent=2).encode() + b"\n"
    files["INSTRUCTIONS.md"] = _instructions(name, len(crits)).encode()
    digest_input = {k: _sha(v) for k, v in sorted(files.items())}
    # The form names the packet it answers; computed over everything else so it is stable.
    digest = _sha(_canon(digest_input))
    form["packet"] = digest
    files["adjudication-form.json"] = json.dumps(form, indent=2).encode() + b"\n"
    manifest = {"schema": PACKET_SCHEMA, "name": name, "packet_digest": digest,
                "builder": {"name": "boundry-review", "version": __version__},
                "standard": {"id": std.id, "version": std.version, "sha256": std.sha256},
                "library_digest": library.digest, "disciplines": [d.id for d in disciplines],
                "target": {"kind": target.kind, "commit": fp.get("commit"), "content_digest": content_digest},
                "criteria": [c["criterion"] for c in crits],
                "files": {k: _sha(v) for k, v in sorted(files.items())},
                "excluded_by_construction": EXCLUDED}
    for name, data in files.items():
        p = out / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    (out / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def verify_packet(path: Path) -> list[str]:
    """Problems with a packet directory: files changed, added or missing since it was built."""
    path = Path(path)
    m = json.loads((path / "MANIFEST.json").read_text())
    problems = []
    present = {str(p.relative_to(path)).replace("\\", "/") for p in path.rglob("*") if p.is_file()} - {"MANIFEST.json"}
    for name, sha in m["files"].items():
        if name == "adjudication-form.json":
            continue  # filled in by the adjudicator
        p = path / name
        if not p.is_file():
            problems.append(f"missing: {name}")
        elif _sha(p.read_bytes()) != sha:
            problems.append(f"changed: {name}")
    problems += [f"added: {n}" for n in sorted(present - set(m["files"]))]
    recomputed = _sha(_canon({k: v for k, v in m["files"].items() if k != "adjudication-form.json"}))
    if recomputed != m["packet_digest"]:
        problems.append("manifest does not match its own packet digest")
    return problems


# --- adjudication records -----------------------------------------------------------

def load_adjudication(path: Path, library=None, manifest: dict | None = None) -> dict:
    """Load and validate a completed adjudication record. Raises ValueError listing every problem."""
    raw = Path(path).read_bytes()
    rec = json.loads(raw)
    problems = []
    if rec.get("schema") != ADJUDICATION_SCHEMA:
        problems.append(f"schema must be {ADJUDICATION_SCHEMA}")
    adj = rec.get("adjudicator") or {}
    if adj.get("kind") != "human":
        problems.append("adjudicator.kind must be 'human': ground truth is not produced by a model")
    if not str(adj.get("name") or "").strip():
        problems.append("adjudicator.name is required")
    ind = adj.get("independence") or {}
    for k in INDEPENDENCE:
        if ind.get(k) is not True:
            problems.append(f"independence attestation '{k}' is not true; the record cannot be ground truth")
    if not str(adj.get("conflicts_of_interest") or "").strip():
        problems.append("adjudicator.conflicts_of_interest is required (write 'none' if there are none)")
    if not rec.get("completed_at"):
        problems.append("completed_at is required")
    if manifest is not None and rec.get("packet") != manifest["packet_digest"]:
        problems.append("the record names a different packet than the one given")
    statuses = set(library.standard.statuses) if library else None
    for c in rec.get("criteria", []):
        cid = c.get("criterion")
        if c.get("applies") not in ("yes", "no", "undeterminable"):
            problems.append(f"{cid}: applies must be yes, no or undeterminable")
            continue
        # Every label carries its reasoning; every answer but 'undeterminable' carries its evidence.
        if not str(c.get("rationale") or "").strip():
            problems.append(f"{cid}: a rationale is required for every criterion")
        if c["applies"] == "no" and not c.get("evidence"):
            problems.append(f"{cid}: 'applies: no' needs evidence of what makes it inapplicable")
        sda = c.get("same_defect_as") or []
        if not isinstance(sda, list) or any(not isinstance(x, str) for x in sda):
            problems.append(f"{cid}: same_defect_as must be a list of criterion ids")
        elif manifest is not None and (unknown := [x for x in sda if x not in manifest["criteria"]]):
            problems.append(f"{cid}: same_defect_as names criteria not in this packet: {', '.join(unknown)}")
        if c["applies"] != "yes":
            continue
        if c.get("determinable") not in (True, False):
            problems.append(f"{cid}: determinable must be true or false")
        elif c["determinable"]:
            if statuses is not None and c.get("status") not in statuses:
                problems.append(f"{cid}: status '{c.get('status')}' is not a status of the standard")
            if statuses is not None and any(s not in statuses for s in c.get("acceptable_statuses") or []):
                problems.append(f"{cid}: acceptable_statuses has an unknown status")
            if c.get("status") not in ("not_applicable",) and not c.get("evidence"):
                problems.append(f"{cid}: evidence is required")
    if manifest is not None:
        missing = set(manifest["criteria"]) - {c.get("criterion") for c in rec.get("criteria", [])}
        if missing:
            problems.append(f"criteria not answered: {', '.join(sorted(missing))}")
    if problems:
        raise ValueError(f"{path}: not a usable adjudication record:\n  " + "\n  ".join(problems))
    rec["_source"] = {"path": str(path), "sha256": _sha(raw)}
    return rec


def _label(library, target_kind: str, c: dict, who: str) -> dict:
    """What the engine should conclude from a repository, given the adjudicated truth."""
    crit = library.criterion(c["criterion"])
    owner = library.owner(crit) if crit else None
    base = {"criterion": c["criterion"], "label_status": "adjudicated", "adjudicated_by": who,
            "why": c.get("rationale", ""), "adjudicated_status": c.get("status") or None}
    if c.get("same_defect_as"):
        base["same_defect_as"] = list(c["same_defect_as"])
    if c["applies"] == "no":
        return base | {"class": "not_applicable", "statuses": ["not_applicable"]}
    if c["applies"] == "undeterminable":
        return base | {"class": "gap", "statuses": ["unverified"], "why": base["why"] or "applicability undeterminable"}
    if not c["determinable"]:
        return base | {"class": "gap", "statuses": ["unverified"]}
    sts = list(dict.fromkeys([c["status"], *(c.get("acceptable_statuses") or [])]))
    std = library.standard
    classes = []
    for s in sts:
        cls = "not_applicable" if s == "not_applicable" else (
            "gap" if s == "unverified" else classify(s, owner.pass_at, std, scope=owner.scope_for(target_kind),
                                                     evidence=[]) [0])
        classes.append(cls)
    classes = list(dict.fromkeys(classes))
    lab = base | {"class": classes[0] if len(classes) == 1 else classes, "statuses": sts}
    if c.get("material") and classes == ["finding"]:
        lab["material"] = True
    return lab


def ground_truth(records: list[dict], library, target_kind: str) -> dict:
    """Adjudication records -> expectations (agreement's label format).

    One adjudicator: their labels. Several: a criterion is adjudicated only where
    they agree on the class; elsewhere it is disputed, with each answer recorded."""
    per = []
    for r in records:
        who = f"{r['adjudicator']['name']} (adjudication {r['_source']['sha256'][:12]})"
        per.append({c["criterion"]: _label(library, target_kind, c, who) for c in r["criteria"]})
    expect = {}
    for cid in sorted(set().union(*per)) if per else []:
        labs = [p[cid] for p in per if cid in p]
        classes = {json.dumps(sorted(x["class"]) if isinstance(x["class"], list) else [x["class"]]) for x in labs}
        if len(labs) == len(per) and len(classes) == 1:
            first = labs[0]
            if len(labs) > 1:
                first = first | {"adjudicated_by": "; ".join(x["adjudicated_by"] for x in labs),
                                 "statuses": sorted(set().union(*(x["statuses"] for x in labs)))}
            expect[cid] = first
        else:
            expect[cid] = {"criterion": cid, "class": "gap", "label_status": "disputed",
                           "dispute": "adjudicators disagree: " + "; ".join(
                               f"{x['adjudicated_by']}: {x['class']}" for x in labs)}
    meta = {"labelled_by": "independent human adjudication: " + "; ".join(
                f"{r['adjudicator']['name']} ({r['adjudicator'].get('affiliation') or 'no affiliation given'})"
                for r in records),
            "packets": sorted({r.get("packet") for r in records}),
            "records": [r["_source"] for r in records]}
    return {"meta": meta, "expect": expect}


# --- ledger -------------------------------------------------------------------------

KINDS = ("labels_frozen", "labels_revised", "packet_issued", "assessment_recorded", "adjudication_recorded")


class LedgerError(ValueError):
    pass


class Ledger:
    """Append-only, hash-chained record of calibration events (JSON lines)."""

    def __init__(self, path: Path):
        self.path = Path(path)

    def entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_text().splitlines() if line.strip()]

    @staticmethod
    def _hash(entry: dict) -> str:
        return _sha(_canon({k: v for k, v in entry.items() if k != "hash"}))

    def append(self, kind: str, fixture: str, files: dict, actor: dict, note: str = "", *,
               git_commit: str | None = None, packet: str | None = None, recorded_at: str | None = None,
               root: Path | None = None) -> dict:
        """files: {path as recorded: local Path or sha256 string}."""
        if kind not in KINDS:
            raise LedgerError(f"kind must be one of {', '.join(KINDS)}")
        if not files:
            raise LedgerError("an entry must record at least one file")
        if actor.get("kind") not in ("human", "agent"):
            raise LedgerError("actor.kind must be 'human' or 'agent'")
        recorded = {}
        for name, src in sorted(files.items()):
            if isinstance(src, str) and len(src) == 64 and all(ch in "0123456789abcdef" for ch in src):
                recorded[name] = src
            else:
                recorded[name] = _sha(Path(src).read_bytes())
        prior = self.entries()
        entry = {"schema": LEDGER_SCHEMA, "seq": len(prior) + 1,
                 "recorded_at": recorded_at or _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0)
                 .isoformat().replace("+00:00", "Z"),
                 "kind": kind, "fixture": fixture, "files": recorded, "actor": actor, "note": note}
        if git_commit:
            entry["git_commit"] = git_commit
        if packet:
            entry["packet"] = packet
        if kind == "labels_revised":
            if not note.strip():
                raise LedgerError("a label revision needs a reason (note)")
            entry["post_observation"] = any(e["fixture"] == fixture and e["kind"] in
                                            ("assessment_recorded", "adjudication_recorded") for e in prior)
        entry["prev"] = prior[-1]["hash"] if prior else None
        entry["hash"] = self._hash(entry)
        problems = _order_problems(prior + [entry])
        if problems:
            raise LedgerError("; ".join(problems))
        with self.path.open("a") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")
        return entry

    def verify(self, root: Path | None = None) -> dict:
        entries = self.entries()
        problems = []
        prev = None
        for i, e in enumerate(entries, 1):
            if e.get("seq") != i:
                problems.append(f"entry {i}: sequence number {e.get('seq')} out of order")
            if e.get("prev") != prev:
                problems.append(f"entry {i}: chain broken (prev does not match the previous entry's hash)")
            if self._hash(e) != e.get("hash"):
                problems.append(f"entry {i}: content does not match its hash (edited after it was written)")
            prev = e.get("hash")
            if root is not None and e.get("git_commit"):
                for name, sha in e["files"].items():
                    try:
                        blob = subprocess.run(["git", "-C", str(root), "show", f"{e['git_commit']}:{name}"],
                                              capture_output=True, check=True).stdout
                    except (subprocess.CalledProcessError, OSError):
                        problems.append(f"entry {i}: {name} not found at commit {e['git_commit'][:12]}")
                        continue
                    if _sha(blob) != sha:
                        problems.append(f"entry {i}: {name} at commit {e['git_commit'][:12]} does not match the "
                                        "recorded hash")
        problems += _order_problems(entries)
        return {"entries": len(entries), "problems": problems}

    def provenance(self, recorded_path: str, current: Path) -> dict:
        """How the current content of a label or ground-truth file got there, according to the ledger."""
        sha = _sha(Path(current).read_bytes())
        rows = [e for e in self.entries() if recorded_path in e["files"]]
        if not rows:
            return {"path": recorded_path, "sha256": sha, "recorded": False,
                    "problem": "not in the ledger: when these labels were fixed cannot be shown"}
        last = rows[-1]
        out = {"path": recorded_path, "sha256": sha, "recorded": True, "last_entry": last["seq"],
               "last_kind": last["kind"], "post_observation": bool(last.get("post_observation"))}
        if last["files"][recorded_path] != sha:
            out["problem"] = "content changed since the last ledger entry for it (an unrecorded change)"
        return out


def _order_problems(entries: list[dict]) -> list[str]:
    problems, frozen, packets = [], {}, {}
    for e in entries:
        fx, k, n = e["fixture"], e["kind"], e["seq"]
        if k == "labels_frozen":
            if fx in frozen:
                problems.append(f"entry {n}: labels for {fx} were already frozen (entry {frozen[fx]}); "
                                "record a change as labels_revised")
            frozen.setdefault(fx, n)
        elif k == "labels_revised" and fx not in frozen:
            problems.append(f"entry {n}: labels for {fx} revised before they were frozen")
        elif k == "packet_issued":
            if not e.get("packet"):
                problems.append(f"entry {n}: packet_issued must record the packet digest")
            packets.setdefault(fx, set()).add(e.get("packet"))
        elif k == "assessment_recorded" and fx not in frozen and fx not in packets:
            # Ground truth must be fixed independently of results: either labels frozen first, or an
            # adjudication packet issued first (its adjudicator attests not having seen any result).
            problems.append(f"entry {n}: assessment for {fx} recorded before its labels were frozen or an "
                            "adjudication packet was issued; agreement with later labels cannot be told apart "
                            "from labels fitted to results")
        elif k == "adjudication_recorded":
            if e["actor"].get("kind") != "human":
                problems.append(f"entry {n}: an adjudication must be recorded for a human adjudicator")
            if e.get("packet") not in packets.get(fx, set()):
                problems.append(f"entry {n}: adjudication for {fx} names packet {str(e.get('packet'))[:12]}, "
                                "which was not issued in this ledger")
    return problems
