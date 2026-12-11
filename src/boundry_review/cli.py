"""boundry-review command line.

  boundry-review disciplines
  boundry-review show <discipline>
  boundry-review validate [--library DIR]
  boundry-review run <discipline[,discipline]|all> <target> [--assessment FILE ...] [--allow-exec]
  boundry-review brief <discipline[,discipline]|all> <target> [--skeleton FILE]
  boundry-review history [<target>]
  boundry-review compare [<old-run> <new-run> | --target <target>]
  boundry-review report <run> [--format md|json]
  boundry-review verify                      check every stored run and the evidence it relied on
  boundry-review replay <run> [--source DIR] re-run a recorded review from its stored artifacts
  boundry-review agreement <disciplines> <target> --assessment A --assessment B [--expected F]
  boundry-review lint                        structural warnings about the criteria
  boundry-review packet <disciplines> <target> --name NEUTRAL-NAME --out DIR
                                             blinded adjudication packet (no labels, no assessments, no results)
  boundry-review adjudication <record> [--packet DIR]   validate a completed adjudication record
  boundry-review ledger verify|show|append   the calibration ledger (append-only, hash-chained)

Exit codes for `run`: 0 ready, 1 conditional, 2 blocked, 3 undetermined, 64 usage/input error.
`verify` and `replay` exit 0 when clean/reproduced, 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, assessment, brief, engine, mapping, render
from . import calibration
from .agreement import agreement, load_expectations
from .applicability import parse_context
from .library import LibraryError, available_libraries, library_path, load_library
from .lint import lint
from .replay import ReplayError, replay
from .store import Store, StoreProblem, compare, store_path
from .targets import TargetError, key_for, resolve

EXIT = {"ready": 0, "conditional": 1, "blocked": 2, "undetermined": 3}
USAGE = 64


def _lib(args):
    return load_library(library_path(args.library))


def _disciplines(lib, spec: str):
    return lib.select([s.strip() for s in spec.split(",") if s.strip()])


def _emit(text: str, out: str | None):
    if out:
        Path(out).write_text(text if text.endswith("\n") else text + "\n")
        print(f"wrote {out}", file=sys.stderr)
    else:
        print(text)


def _warn_unreadable(store: Store) -> None:
    for line in store.problems:
        print(f"warning: run excluded from history: {line}", file=sys.stderr)


def cmd_disciplines(args):
    lib = _lib(args)
    std = lib.standard
    print(f"Standard: {std.id} v{std.version} — {std.title}\n")
    for d in lib.disciplines.values():
        gates = sum(c.gate for c in d.criteria)
        checked = sum(bool(c.checks) for c in d.criteria)
        print(f"  {d.id:<22} v{d.version:<7} {d.question}")
        print(f"  {'':<22} {len(d.criteria)} criteria · {gates} gates · {checked} with deterministic checks · targets: {', '.join(d.targets)}")
    return 0


def cmd_show(args):
    lib = _lib(args)
    for d in _disciplines(lib, args.discipline):
        print(f"# {d.title} v{d.version} — {d.question}\n")
        for c in d.criteria:
            flags = [c.severity, f"passes at {c.pass_at}"] + (["GATE"] if c.gate else [])
            checks = ", ".join(ch["type"] for ch in c.checks) or "judgment only"
            print(f"{c.id}  {c.title}  [{' · '.join(flags)}]")
            print(f"      {c.question}")
            print(f"      evidence: {c.evidence}")
            print(f"      checks: {checks}\n")
    return 0


def cmd_validate(args):
    lib = _lib(args)
    n = sum(len(d.criteria) for d in lib.disciplines.values())
    print(f"ok: {lib.root} — standard v{lib.standard.version}, {len(lib.disciplines)} disciplines, {n} criteria")
    return 0


def _target(args, store):
    t = resolve(args.target, store.cache)
    t.exclude = tuple(getattr(args, "exclude", None) or ())
    return t


def cmd_run(args):
    lib = _lib(args)
    ds = _disciplines(lib, args.disciplines)
    store = Store(store_path(args.store))
    target = _target(args, store)
    assessments = [assessment.load(Path(p)) for p in args.assessment or []]
    report = engine.evaluate(lib, ds, target, engine.Inputs(assessments=assessments, allow_exec=args.allow_exec,
                                                            context=parse_context(args.context)))
    prev = store.latest(target.key)
    _warn_unreadable(store)
    report["previous_run"] = prev["run_id"] if prev else None
    if not args.no_save:
        path = store.save(report, target=target, assessments=assessments, library=lib)
        print(f"saved run {report['run_id']} -> {path}", file=sys.stderr)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2) + "\n")
        print(f"wrote {args.json_out}", file=sys.stderr)
    text = json.dumps(report, indent=2) if args.format == "json" else render.report_md(report)
    _emit(text, args.out)
    return EXIT[report["overall"]["decision"]]


def cmd_brief(args):
    lib = _lib(args)
    ds = _disciplines(lib, args.disciplines)
    store = Store(store_path(args.store))
    target = _target(args, store)
    b = brief.build(lib, ds, target, args.allow_exec, parse_context(args.context))
    if args.skeleton:
        Path(args.skeleton).write_text(json.dumps(b["response_skeleton"], indent=2) + "\n")
        print(f"wrote response skeleton {args.skeleton}", file=sys.stderr)
    _emit(json.dumps(b, indent=2) if args.format == "json" else brief.to_markdown(b), args.out)
    return 0


def cmd_history(args):
    store = Store(store_path(args.store))
    runs = store.all()
    _warn_unreadable(store)
    if args.target:
        key = key_for(args.target)
        runs = [r for r in runs if r["target"]["key"] in (key, args.target)]
    if not runs:
        print("no runs recorded" + (f" for {args.target}" if args.target else "") + f" in {store.runs}")
        return 0
    for r in runs:
        ds = ",".join(d["id"] for d in r["disciplines"])
        fp = render._fp(r["target"]["fingerprint"])
        print(f"{r['run_id']}  {r['overall']['decision']:<12} {len(r['findings']):>3} findings  {len(r['gaps']):>3} gaps  "
              f"{r['target']['ref']}  [{fp}]  {ds}")
    return 0


def cmd_compare(args):
    store = Store(store_path(args.store))
    if args.target:
        runs = store.for_target(key_for(args.target))
        _warn_unreadable(store)
        if len(runs) < 2:
            print(f"need two runs for {args.target}; found {len(runs)}", file=sys.stderr)
            return USAGE
        old, new = runs[-2], runs[-1]
    elif len(args.runs) == 2:
        old, new = store.get(args.runs[0]), store.get(args.runs[1])
    else:
        print("give two run ids, or --target", file=sys.stderr)
        return USAGE
    c = compare(old, new)
    _emit(json.dumps(c, indent=2) if args.format == "json" else render.compare_md(c), args.out)
    return 0


def cmd_report(args):
    store = Store(store_path(args.store))
    r = store.get(args.run)
    _emit(json.dumps(r, indent=2) if args.format == "json" else render.report_md(r), args.out)
    return 0


def cmd_verify(args):
    store = Store(store_path(args.store))
    v = store.verify()
    if args.format == "json":
        print(json.dumps(v, indent=2))
    else:
        print(f"{v['runs']} run(s) readable ({v['legacy_runs']} legacy), {v['blobs_checked']} artifact reference(s) checked")
        for p in v["problems"]:
            print(f"PROBLEM  {p}")
        for t in v["interrupted_writes"]:
            print(f"NOTE     interrupted write left {t} (not a run; safe to delete)")
        print("ok" if not v["problems"] else f"{len(v['problems'])} problem(s)")
    return 0 if not v["problems"] else 1


def cmd_replay(args):
    store = Store(store_path(args.store))
    r = replay(store, args.run, source=args.source, allow_exec=args.allow_exec)
    _emit(json.dumps(r, indent=2) if args.format == "json" else render.replay_md(r), args.out)
    return 0 if r["reproduced"] else 1


def cmd_agreement(args):
    lib = _lib(args)
    ds = _disciplines(lib, args.disciplines)
    store = Store(store_path(args.store))
    target = _target(args, store)
    if not args.assessment or len(args.assessment) < 2:
        print("error: agreement needs at least two --assessment files", file=sys.stderr)
        return USAGE
    assessments = [assessment.load(Path(p)) for p in args.assessment]
    exp = load_expectations(Path(args.expected)) if args.expected else None
    provenance = []
    ledger = calibration.Ledger(Path(args.ledger)) if args.ledger else None
    if args.ground_truth:
        if ledger is None:
            print("error: --ground-truth needs --ledger: ground truth is used only if its record is in the ledger",
                  file=sys.stderr)
            return USAGE
        records = []
        for g in args.ground_truth:
            pv = ledger.provenance(g, Path(g))
            if pv.get("problem") or pv.get("last_kind") != "adjudication_recorded":
                print(f"error: {g}: {pv.get('problem') or 'last ledger entry is not an adjudication'}", file=sys.stderr)
                return USAGE
            provenance.append(pv)
            records.append(calibration.load_adjudication(Path(g), lib))
        gt = calibration.ground_truth(records, lib, target.kind)
        exp = {"meta": (exp or {}).get("meta", {}) | {"ground_truth": gt["meta"]},
               "expect": ((exp or {}).get("expect", {})) | gt["expect"]}
    if args.expected and ledger is not None:
        provenance.append(ledger.provenance(args.expected, Path(args.expected)))
    a = agreement(lib, ds, target, assessments, exp, parse_context(args.context), provenance)
    _emit(json.dumps(a, indent=2) if args.format == "json" else render.agreement_md(a), args.out)
    return 0


def cmd_packet(args):
    lib = _lib(args)
    ds = _disciplines(lib, args.disciplines)
    target = _target(args, Store(store_path(args.store)))
    m = calibration.build_packet(lib, ds, target, Path(args.out), args.name)
    print(f"packet {m['packet_digest']} ({len(m['criteria'])} criteria, {len(m['files'])} files) -> {args.out}")
    return 0


def cmd_adjudication(args):
    lib = _lib(args)
    manifest = None
    if args.packet:
        problems = calibration.verify_packet(Path(args.packet))
        if problems:
            print("packet altered:\n  " + "\n  ".join(problems), file=sys.stderr)
            return 1
        manifest = json.loads((Path(args.packet) / "MANIFEST.json").read_text())
    rec = calibration.load_adjudication(Path(args.record), lib, manifest)
    n = len(rec["criteria"])
    det = sum(c.get("applies") == "yes" and c.get("determinable") for c in rec["criteria"])
    print(f"ok: {rec['adjudicator']['name']}, packet {rec['packet'][:12]}, {n} criteria ({det} determinable)")
    return 0


def cmd_ledger(args):
    led = calibration.Ledger(Path(args.ledger))
    if args.action == "verify":
        v = led.verify(Path(args.root) if args.root else None)
        for p in v["problems"]:
            print(f"problem: {p}")
        print(f"{v['entries']} entries, {len(v['problems'])} problem(s)")
        return 0 if not v["problems"] else 1
    if args.action == "show":
        for e in led.entries():
            extra = " post-observation" if e.get("post_observation") else ""
            print(f"{e['seq']:>3} {e['recorded_at']} {e['kind']:<22} {e['fixture']:<18} "
                  f"{e['actor'].get('kind')}:{e['actor'].get('id')}{extra}  {', '.join(e['files'])}")
        return 0
    if not (args.kind and args.fixture and args.file and args.actor_id):
        print("error: append needs --kind, --fixture, --file and --actor-id", file=sys.stderr)
        return USAGE
    e = led.append(args.kind, args.fixture, {f: Path(f) for f in args.file},
                   {"kind": args.actor_kind, "id": args.actor_id}, args.note or "",
                   git_commit=args.git_commit, packet=args.packet)
    print(f"entry {e['seq']} {e['kind']} {e['hash'][:12]}")
    return 0


def cmd_map(args):
    m = mapping.build(_lib(args))
    _emit(json.dumps(m, indent=2) if args.format == "json" else mapping.to_markdown(m), args.out)
    return 0


def cmd_libraries(args):
    for name, version, path in available_libraries():
        print(f"{name}@{version}  {path}")
    return 0


def cmd_lint(args):
    lib = _lib(args)
    items = lint(lib)
    if args.format == "json":
        print(json.dumps(items, indent=2))
        return 0
    for i in items:
        print(f"{i['kind']:<24} {', '.join(i['criteria']):<22} {i['detail']}")
    return 0


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="boundry-review", description="Evidence-backed, model-agnostic review engine.")
    p.add_argument("--version", action="version", version=f"boundry-review {__version__}")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--library", help="review library: directory, NAME@VERSION, or NAME (default: latest built-in)")
    common.add_argument("--store", help="history store (default: $BOUNDRY_REVIEW_STORE or ~/.boundry-review)")
    out = argparse.ArgumentParser(add_help=False)
    out.add_argument("--format", choices=["md", "json"], default="md")
    out.add_argument("--out", help="write output to this file instead of stdout")
    out.add_argument("--exclude", action="append", metavar="GLOB",
                     help="leave matching paths out of the review (recorded in the report's scope); repeatable")
    ctxp = argparse.ArgumentParser(add_help=False)
    ctxp.add_argument("--context", action="append", metavar="NAME=true|false",
                      help="declare an applicability fact the target cannot show (e.g. publicly_distributed=false); "
                           "recorded in the report; never overrides positive evidence; repeatable")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("disciplines", parents=[common], help="list disciplines").set_defaults(fn=cmd_disciplines)
    s = sub.add_parser("show", parents=[common], help="show a discipline's criteria")
    s.add_argument("discipline")
    s.set_defaults(fn=cmd_show)
    sub.add_parser("validate", parents=[common], help="validate the review library").set_defaults(fn=cmd_validate)

    r = sub.add_parser("run", parents=[common, out, ctxp], help="run a review")
    r.add_argument("disciplines", help="discipline id, comma-separated ids, or 'all'")
    r.add_argument("target", help="directory, file, or github:owner/repo[@ref]")
    r.add_argument("--assessment", action="append", help="assessor output JSON (repeatable)")
    r.add_argument("--allow-exec", action="store_true", help="permit running the target's test suite")
    r.add_argument("--no-save", action="store_true", help="do not record this run in history")
    r.add_argument("--json-out", help="also write the JSON report to this file")
    r.set_defaults(fn=cmd_run)

    b = sub.add_parser("brief", parents=[common, out, ctxp], help="write an assessor brief for judgment criteria")
    b.add_argument("disciplines")
    b.add_argument("target")
    b.add_argument("--allow-exec", action="store_true")
    b.add_argument("--skeleton", help="write a response skeleton JSON to this file")
    b.set_defaults(fn=cmd_brief)

    h = sub.add_parser("history", parents=[common], help="list recorded runs")
    h.add_argument("target", nargs="?")
    h.set_defaults(fn=cmd_history)

    c = sub.add_parser("compare", parents=[common, out], help="compare two runs")
    c.add_argument("runs", nargs="*")
    c.add_argument("--target", help="compare the two most recent runs of this target")
    c.set_defaults(fn=cmd_compare)

    v = sub.add_parser("verify", parents=[common], help="check stored runs and their evidence")
    v.add_argument("--format", choices=["md", "json"], default="md")
    v.set_defaults(fn=cmd_verify)

    rr = sub.add_parser("replay", parents=[common, out], help="re-run a recorded review from its stored artifacts")
    rr.add_argument("run")
    rr.add_argument("--source", help="git repository or directory holding the reviewed state")
    rr.add_argument("--allow-exec", action="store_true", help="repeat test execution")
    rr.set_defaults(fn=cmd_replay)

    ag = sub.add_parser("agreement", parents=[common, out, ctxp], help="compare assessors on the same target")
    ag.add_argument("disciplines")
    ag.add_argument("target")
    ag.add_argument("--assessment", action="append")
    ag.add_argument("--expected", help="expectations TOML for accuracy scoring")
    ag.add_argument("--ground-truth", action="append",
                    help="completed adjudication record (repeatable); must be recorded in --ledger")
    ag.add_argument("--ledger", help="calibration ledger: checks the provenance of --expected and --ground-truth")
    ag.set_defaults(fn=cmd_agreement)

    pk = sub.add_parser("packet", parents=[common], help="write a blinded adjudication packet")
    pk.add_argument("disciplines")
    pk.add_argument("target")
    pk.add_argument("--name", required=True,
                    help="the only name the adjudicator sees; use a neutral one (target-1): fixture names can hint at answers")
    pk.add_argument("--out", required=True, help="empty directory for the packet")
    pk.add_argument("--exclude", action="append", metavar="GLOB")
    pk.set_defaults(fn=cmd_packet)

    ad = sub.add_parser("adjudication", parents=[common], help="validate a completed adjudication record")
    ad.add_argument("record")
    ad.add_argument("--packet", help="packet directory the record answers (checked for alteration)")
    ad.set_defaults(fn=cmd_adjudication)

    lg = sub.add_parser("ledger", help="calibration ledger: verify, show, append")
    lg.add_argument("action", choices=["verify", "show", "append"])
    lg.add_argument("--ledger", default="calibration/ledger.jsonl")
    lg.add_argument("--root", help="with verify: git repository to check entries that cite a commit")
    lg.add_argument("--kind", choices=list(calibration.KINDS))
    lg.add_argument("--fixture")
    lg.add_argument("--file", action="append", help="file to record (path as given is the recorded name)")
    lg.add_argument("--actor-kind", choices=["human", "agent"], default="agent")
    lg.add_argument("--actor-id")
    lg.add_argument("--note")
    lg.add_argument("--git-commit")
    lg.add_argument("--packet", help="packet digest (packet_issued, adjudication_recorded)")
    lg.set_defaults(fn=cmd_ledger)

    mp = sub.add_parser("map", parents=[common, out], help="criterion ownership and cross-reference map")
    mp.set_defaults(fn=cmd_map)
    sub.add_parser("libraries", help="list built-in review libraries").set_defaults(fn=cmd_libraries)

    li = sub.add_parser("lint", parents=[common], help="structural warnings about the criteria")
    li.add_argument("--format", choices=["md", "json"], default="md")
    li.set_defaults(fn=cmd_lint)

    rp = sub.add_parser("report", parents=[common, out], help="render a recorded run")
    rp.add_argument("run")
    rp.set_defaults(fn=cmd_report)
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return args.fn(args)
    except (LibraryError, TargetError, assessment.AssessmentError, ReplayError, StoreProblem, KeyError, FileNotFoundError,
            ValueError, calibration.LedgerError) as e:
        msg = e.args[0] if isinstance(e, KeyError) and e.args else str(e)
        print(f"error: {msg}", file=sys.stderr)
        return USAGE


if __name__ == "__main__":
    sys.exit(main())
