"""Mutant execution runner using isolated temporary project copies."""
from concurrent.futures import ThreadPoolExecutor
import os
import queue
import shutil
import subprocess
import sys
import tempfile

from mutasnap.mutate import make_mutant
from mutasnap.scope import ROOT_SKIP, SKIP_DIRS


def _run_one(work_dir, tests_dir, item, orig_text, timeout, src="."):
    rel, site, tests = item
    if not (res := make_mutant(orig_text, site) if site else (orig_text, "control")):
        return None, ""
    mut_src, mut_seg = res
    # Uncovered lines have no test that can notice a change; skip running tests and report them separately.
    if not tests:
        return "uncovered", mut_seg
    target = os.path.join(work_dir, rel)
    pp = os.pathsep.join(os.path.join(work_dir, d) for d in (".", tests_dir, src))
    env = dict(os.environ, PYTHONPATH=pp + (os.pathsep + p if (p := os.environ.get("PYTHONPATH")) else ""))
    top = "." if os.path.isfile(os.path.join(work_dir, tests_dir, "__init__.py")) else tests_dir
    # Cap huge test lists to avoid OS command-line length limits; -f stops on first failure.
    disc = ["discover", "-f", "-s", tests_dir, "-t", top]
    cmd = [sys.executable, "-B", "-m", "unittest"] + (disc if tests == "ALL" or len(tests) > 300 else ["-f"] + tests)
    try:
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(mut_src)
        proc = subprocess.run(cmd, cwd=work_dir, env=env, capture_output=True, timeout=timeout)
        if proc.returncode == 0:
            return "survived", mut_seg
        if site is None:
            lines = proc.stderr.decode("utf-8", "replace").strip().splitlines()
            return "killed", next((x for x in reversed(lines) if "Error" in x), lines[-1] if lines else proc.returncode)
        # Distinguish assertion failures from runtime crashes (NameError/TypeError) in stderr.
        return ("killed" if b"AssertionError" in proc.stderr else "crashed"), mut_seg
    except subprocess.TimeoutExpired:
        return "timeout", "timed out" if site is None else mut_seg
    finally:
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(orig_text)


def run_mutants(root, tests_dir, items, originals, timeout, jobs=1, src="."):
    """Execute mutant items lazily in temporary copies and return [(status, mut_seg)]."""
    if not any(t for _, _, t in items):
        return [("uncovered", res[1]) if (res := make_mutant(originals[r], s)) else (None, "") for r, s, _ in items]
    n = max(1, min(jobs, len(items)))
    root_abs = os.path.realpath(root)
    ignore = lambda path, names: [x for x in names if x in SKIP_DIRS or (path == root_abs and x in ROOT_SKIP)]
    with tempfile.TemporaryDirectory() as tmp:
        q = queue.Queue()
        workers = [shutil.copytree(root_abs, os.path.join(tmp, f"w{i}"), ignore=ignore) for i in range(n)]
        for w in workers:
            q.put(w)
        # Control run on unmutated copy verifies temp-copy imports and unittest discovery work before mutating.
        st, info = _run_one(workers[0], tests_dir, (items[0][0], None, "ALL"), originals[items[0][0]], timeout, src)
        if st != "survived":
            raise RuntimeError(f"Control run failed in temporary copy: {info}")

        def task(item):
            w = q.get()
            try:
                return _run_one(w, tests_dir, item, originals[item[0]], timeout, src)
            finally:
                q.put(w)

        with ThreadPoolExecutor(max_workers=n) as pool:
            return list(pool.map(task, items))
