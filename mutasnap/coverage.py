"""Per-test and import-time coverage mapping via sys.settrace."""
import os
import sys
import threading
import time
import unittest


def build_coverage(root, tests_dir="tests", src="."):
    """Run baseline suite with settrace and return (line_map, import_time, duration)."""
    root = os.path.realpath(root)
    tdir = os.path.join(root, tests_dir)
    if not os.path.isdir(tdir):
        raise RuntimeError(f"Tests directory not found: {tests_dir}")
    has_pkg = os.path.isfile(os.path.join(tdir, "__init__.py"))
    old_path, old_mods = list(sys.path), set(sys.modules)
    old_trace, old_thread = sys.gettrace(), getattr(threading, "gettrace", lambda: threading._trace_hook)()
    # Include src so src/ layouts resolve against the project rather than an editable install;
    # include tests_dir when it lacks __init__.py so discover() can import test modules.
    sys.path[:0] = [root] + ([os.path.join(root, src)] if src != "." else []) + ([] if has_pkg else [tdir])
    line_map, imp, cur = {}, set(), [None]

    def trace(frame, event, arg):
        fn = frame.f_code.co_filename
        # Skip synthetic frames (<string>) and files outside the project root.
        if fn.startswith("<") or not (afn := os.path.realpath(fn)).startswith(root + os.sep):
            return None
        if event == "line":
            key = (os.path.normpath(os.path.relpath(afn, root)), frame.f_lineno)
            # Only attribute function/method code (CO_OPTIMIZED, bit 1) to individual tests;
            # module/class bodies go to imp so lazy imports trigger full-suite runs.
            (line_map.setdefault(key, set()) if (t := frame.f_code.co_flags & 1 and cur[0]) else imp).add(t or key)
        return trace

    class CovResult(unittest.TestResult):
        def startTest(self, test):
            # Unaddressable IDs (e.g. factory <locals>) cannot be passed to unittest CLI; fall back to imp.
            cur[0] = None if "<" in test.id() else test.id()

        def stopTest(self, test):
            cur[0] = None

    t0 = time.monotonic()
    sys.settrace(trace)
    threading.settrace(trace)
    try:
        suite = unittest.TestLoader().discover(tdir, top_level_dir=root if has_pkg else None)
        if suite.countTestCases() == 0:
            raise RuntimeError("No tests found.")
        res = CovResult()
        suite.run(res)
    finally:
        # Restore outer tracers independently so nested runs do not overwrite caller hooks.
        threading.settrace(old_thread)
        sys.settrace(old_trace)
        sys.path[:] = old_path
        # Evict modules imported during discovery so repeated in-process runs do not see stale modules.
        for m in set(sys.modules) - old_mods:
            sys.modules.pop(m, None)
    if not res.wasSuccessful():
        raise RuntimeError("Baseline test suite failed.")
    return {k: sorted(v) for k, v in line_map.items()}, imp, time.monotonic() - t0
