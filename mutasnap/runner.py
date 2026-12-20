"""Mutant execution runner using isolated temporary project copies."""
from concurrent.futures import ThreadPoolExecutor
import os
import queue
import shutil
import subprocess
import sys
import tempfile

from mutasnap.mutate import make_mutant

IGNORE = shutil.ignore_patterns(".git", "__pycache__", ".venv", "venv", ".mutasnap")


def _run_one(work_dir, tests_dir, item, orig_text, timeout):
    rel, site, tests = item
    # Generate mutant lazily inside the worker so --max-mutants avoids building unused ASTs.
    res = make_mutant(orig_text, site)
    if res is None:
        return None, ""
    mut_src, mut_seg = res
    # Uncovered lines have no test that can notice a change; skip running tests and report them separately.
    if not tests:
        return "uncovered", mut_seg
    target = os.path.join(work_dir, rel)
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([work_dir, os.path.join(work_dir, tests_dir)]))
    # Pass -B to disable .pyc writing so rapid overwrites within 1 second never hit stale bytecode caches.
    # Mirror build_coverage top_level_dir so package-style tests using relative imports work on ALL runs.
    top = "." if os.path.isfile(os.path.join(work_dir, tests_dir, "__init__.py")) else tests_dir
    disc = ["discover", "-s", tests_dir, "-t", top]
    cmd = [sys.executable, "-B", "-m", "unittest"] + (disc if tests == "ALL" else tests)
    try:
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(mut_src)
        res = subprocess.run(cmd, cwd=work_dir, env=env, capture_output=True, timeout=timeout)
        return ("survived" if res.returncode == 0 else "killed"), mut_seg
    except subprocess.TimeoutExpired:
        # Timeouts (such as infinite loops introduced by a mutant) count as killed.
        return "killed", mut_seg
    finally:
        # Always restore the original file before returning the worker directory to the pool.
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(orig_text)


def run_mutants(root, tests_dir, items, originals, timeout, jobs=1):
    """Execute mutant items lazily in temporary copies and return [(status, mut_seg)]."""
    if not items:
        return []
    n = max(1, min(jobs, len(items)))
    # Isolate all mutations in a temporary directory so the user's original tree is never touched.
    with tempfile.TemporaryDirectory() as tmp:
        # Give each worker its own project copy via a queue so parallel workers never overwrite each other.
        q = queue.Queue()
        for i in range(n):
            w = os.path.join(tmp, f"w{i}")
            shutil.copytree(root, w, ignore=IGNORE)
            q.put(w)

        def task(item):
            w = q.get()
            try:
                return _run_one(w, tests_dir, item, originals[item[0]], timeout)
            finally:
                q.put(w)

        with ThreadPoolExecutor(max_workers=n) as pool:
            return list(pool.map(task, items))
