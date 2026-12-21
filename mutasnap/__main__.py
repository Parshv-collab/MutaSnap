"""CLI entry point and reporting for MutaSnap."""
import argparse
from collections import namedtuple
import os
import sys

from mutasnap.coverage import build_coverage
from mutasnap.mutate import find_sites
from mutasnap.runner import run_mutants
from mutasnap.scope import all_source_lines, changed_lines

Result = namedtuple("Result", "rel lineno orig mut tests status")


def _parse_args(argv):
    p = argparse.ArgumentParser(prog="mutasnap")
    for opt, kw in [("--src", {"default": "."}), ("--tests", {"default": "tests"}), ("--base", {"default": "HEAD"}),
                    ("--all", {"action": "store_true"}), ("--jobs", {"type": int, "default": 1}),
                    ("--min-score", {"type": float}), ("--max-mutants", {"type": int})]:
        p.add_argument(opt, **kw)
    return p.parse_args(argv)


def _format_report(n_files, kept, jobs, truncated, dropped=0):
    killed, crashed, tout = (sum(1 for r in kept if r.status == s) for s in ("killed", "crashed", "timeout"))
    surv = sorted((r for r in kept if r.status == "survived"), key=lambda r: (r.rel, r.lineno))
    uncov = sorted((r for r in kept if r.status == "uncovered"), key=lambda r: (r.rel, r.lineno))
    total = len(kept)
    score = round(100.0 * (killed + crashed + tout) / total, 1) if total else 0.0
    flags = (" (truncated)" if truncated else "") + (f" ({dropped} dropped)" if dropped else "")
    out = [f"MutaSnap: {n_files} files, {total} mutants, {jobs} workers{flags}",
           f"Score: {score:.1f}% ({round(100.0 * killed / total, 1) if total else 0.0:.1f}% assertion-only)",
           f"Breakdown: {killed} assert, {crashed} crash, {tout} timeout, {len(surv)} survived, {len(uncov)} uncovered"]
    if surv:
        tinfo = lambda t: "all" if t == "ALL" else f"{len(t)} ({', '.join(t[:2])})"
        out += ["\nSurvived (covered, but no test noticed; some may be equivalent):"] + [
            f"  {r.rel}:{r.lineno}  {r.orig}  ->  {r.mut}  [tests: {tinfo(r.tests)}]" for r in surv[:20]
        ] + ([f"  ... and {len(surv) - 20} more"] if len(surv) > 20 else [])
    if uncov and len(surv) < 20:
        out += ["\nUncovered (no test runs this line):"] + [
            f"  {r.rel}:{r.lineno}  {r.orig}  ->  {r.mut}" for r in uncov[: 20 - len(surv)]
        ] + ([f"  ... and {len(uncov) - (20 - len(surv))} more"] if len(uncov) > 20 - len(surv) else [])
    if os.environ.get("GITHUB_ACTIONS"):
        out += [f"::warning file={r.rel},line={r.lineno}::mutant survived: {r.orig} -> {r.mut}" for r in surv[:20]]
    return "\n".join(out), score


def main(argv=None):
    """Run MutaSnap CLI and return exit code (0 OK, 1 below min-score, 2 error)."""
    args, root, originals, raw_sites = _parse_args(argv), os.path.realpath(os.getcwd()), {}, []
    try:
        if (args.jobs < 1 or (args.max_mutants is not None and args.max_mutants < 1)
                or (args.min_score is not None and not (0 <= args.min_score <= 100)) or not os.path.isdir(args.src)):
            raise ValueError("Invalid --jobs/--max-mutants/--min-score or --src must exist.")
        args.src = os.path.relpath(os.path.realpath(args.src), root)
        args.tests = os.path.relpath(os.path.realpath(args.tests), root)
        if any(p == ".." or p.startswith(".." + os.sep) for p in (args.src, args.tests)):
            raise ValueError("--src and --tests must stay inside the project root.")
        scope = all_source_lines(root, args.src) if args.all else changed_lines(root, args.base, args.src)
        for rel, allowed in sorted(scope.items()):
            with open(os.path.join(root, rel), "r", encoding="utf-8-sig") as fh:
                originals[rel] = fh.read()
            raw_sites.extend((rel, s) for s in find_sites(originals[rel], allowed, rel))
        if not raw_sites:
            print("No mutable lines." if args.all else "No changed lines to mutate. (New files need `git add -N`.)")
            return 0
        line_map, imp, dur = build_coverage(root, args.tests, args.src)
        if (trunc := args.max_mutants is not None and len(raw_sites) > args.max_mutants):
            raw_sites = [raw_sites[int(i * len(raw_sites) / args.max_mutants)] for i in range(args.max_mutants)]
        # Lines executed at import time must run the full suite because module import precedes every test.
        items = [(r, s, "ALL" if (r, s.lineno) in imp else line_map.get((r, s.lineno), [])) for r, s in raw_sites]
        results = run_mutants(root, args.tests, items, originals, max(5.0, 3.0 * dur), args.jobs, args.src)
    except (RuntimeError, OSError, SyntaxError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    kept = [Result(r, s.lineno, s.orig, seg, t, st) for (r, s, t), (st, seg) in zip(items, results) if st]
    text, score = _format_report(len(scope), kept, args.jobs, trunc, len(items) - len(kept))
    print(text)
    return 1 if args.min_score is not None and score < args.min_score else 0


if __name__ == "__main__":
    sys.exit(main())
