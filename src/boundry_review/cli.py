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

Exit codes for `run`: 0 ready, 1 conditional, 2 blocked, 3 undetermined, 64 usage/input error.
`verify` and `replay` exit 0 when clean/reproduced, 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, assessment, brief, engine, mapping, render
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
    a = agreement(lib, ds, target, assessments, exp, parse_context(args.context))
    _emit(json.dumps(a, indent=2) if args.format == "json" else render.agreement_md(a), args.out)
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
    ag.set_defaults(fn=cmd_agreement)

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
    except (LibraryError, TargetError, assessment.AssessmentError, ReplayError, StoreProblem, KeyError, FileNotFoundError, ValueError) as e:
        msg = e.args[0] if isinstance(e, KeyError) and e.args else str(e)
        print(f"error: {msg}", file=sys.stderr)
        return USAGE


if __name__ == "__main__":
    sys.exit(main())
