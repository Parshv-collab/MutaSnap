"""CLI entry point and reporting for MutaSnap."""
import argparse
import os
import sys

from mutasnap.coverage import build_coverage
from mutasnap.mutate import find_sites
from mutasnap.runner import run_mutants
from mutasnap.scope import all_source_lines, changed_lines


def _parse_args(argv):
    p = argparse.ArgumentParser(prog="mutasnap")
    p.add_argument("--src", default=".")
    p.add_argument("--tests", default="tests")
    p.add_argument("--base", default="HEAD")
    p.add_argument("--all", action="store_true")
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--min-score", type=float, default=None)
    p.add_argument("--max-mutants", type=int, default=None)
    return p.parse_args(argv)


def _format_report(n_files, n_lines, mutants, statuses, jobs, truncated):
    killed = statuses.count("killed")
    surv = [m for m, s in zip(mutants, statuses) if s == "survived"]
    uncov = [m for m, s in zip(mutants, statuses) if s == "uncovered"]
    total = len(statuses)
    # Include uncovered mutants in the denominator so untested changed lines lower the score.
    score = (100.0 * killed / total) if total else 100.0
    out = [
        f"MutaSnap: {n_files} files, {n_lines} changed lines, {total} mutants, {jobs} workers",
        f"Score: {score:.0f}% ({killed} killed, {len(surv)} survived, {len(uncov)} uncovered)",
    ]
    if surv:
        out += ["\nSurvived (covered, but no test noticed):"] + [
            f"  {r}:{ln}  {o}  ->  {m}  [tests run: {'all' if t == 'ALL' else len(t)}]"
            for r, ln, o, m, _, t in surv[:20]
        ]
    if uncov and len(surv) < 20:
        out += ["\nUncovered (no test runs this line):"] + [
            f"  {r}:{ln}  {o}  ->  {m}" for r, ln, o, m, _, _ in uncov[: 20 - len(surv)]
        ]
    if truncated:
        out.append(f"Note: truncated to {total} mutants (--max-mutants).")
    if surv:
        out.append("Note: some survivors may be equivalent mutants.")
    return "\n".join(out), score


def main(argv=None):
    """Run MutaSnap CLI and return exit code (0 OK, 1 below min-score, 2 error)."""
    args = _parse_args(argv)
    if args.jobs < 1 or (args.max_mutants is not None and args.max_mutants < 1) or not os.path.isdir(args.src):
        print("Error: --jobs/--max-mutants must be >= 1 and --src must exist.", file=sys.stderr)
        return 2
    root = os.getcwd()
    originals, raw_sites = {}, []
    try:
        scope = all_source_lines(root, args.src) if args.all else changed_lines(root, args.base, args.src)
        for rel, allowed in sorted(scope.items()):
            with open(os.path.join(root, rel), "r", encoding="utf-8") as fh:
                originals[rel] = fh.read()
            raw_sites.extend((rel, s) for s in find_sites(originals[rel], allowed))
        if not raw_sites:
            print("No changed lines to mutate.")
            return 0
        line_map, imp, dur = build_coverage(root, args.tests)
    except (RuntimeError, OSError, SyntaxError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    trunc = args.max_mutants is not None and len(raw_sites) > args.max_mutants
    raw_sites = raw_sites[: args.max_mutants] if trunc else raw_sites
    # Prefer per-test coverage; fall back to full suite only when the line ran solely at import time.
    items = [(r, s, line_map.get((r, s.lineno)) or ("ALL" if (r, s.lineno) in imp else [])) for r, s in raw_sites]
    results = run_mutants(root, args.tests, items, originals, max(5.0, 3.0 * dur), args.jobs)
    kept = [(r, s.lineno, s.orig, seg, "", t, st) for (r, s, t), (st, seg) in zip(items, results) if st]
    mutants, statuses = [k[:6] for k in kept], [k[6] for k in kept]
    n_lines = sum(len(originals[r].splitlines()) if v is None else len(v) for r, v in scope.items())
    text, score = _format_report(len(scope), n_lines, mutants, statuses, args.jobs, trunc)
    print(text)
    return 1 if args.min_score is not None and score < args.min_score else 0


if __name__ == "__main__":
    sys.exit(main())
