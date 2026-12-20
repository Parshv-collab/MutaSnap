"""Per-test and import-time coverage mapping via sys.settrace."""
import os
import sys
import time
import unittest


def build_coverage(root, tests_dir="tests"):
    """Run baseline suite with settrace and return (line_map, import_time, duration)."""
    root = os.path.abspath(root)
    tdir = os.path.join(root, tests_dir)
    if not os.path.isdir(tdir):
        raise RuntimeError(f"Tests directory not found: {tests_dir}")
    has_pkg = os.path.isfile(os.path.join(tdir, "__init__.py"))
    old_path, old_mods, old_trace = list(sys.path), set(sys.modules), sys.gettrace()
    # Add tests_dir to sys.path when it lacks __init__.py so discover() can import test modules.
    sys.path[:0] = [root] if has_pkg else [root, tdir]
    line_map, import_time, cur = {}, set(), [None]

    def trace(frame, event, arg):
        fn = os.path.abspath(frame.f_code.co_filename)
        # Returning None on non-project files skips line-by-line tracing in stdlib and third-party code.
        if not fn.startswith(root + os.sep):
            return None
        if event == "line":
            key = (os.path.normpath(os.path.relpath(fn, root)), frame.f_lineno)
            # Attribute lines outside startTest/stopTest to import_time rather than any single test.
            line_map.setdefault(key, set()).add(cur[0]) if cur[0] else import_time.add(key)
        return trace

    class CovResult(unittest.TestResult):
        def startTest(self, test):
            super().startTest(test)
            cur[0] = test.id()

        def stopTest(self, test):
            cur[0] = None
            super().stopTest(test)

    t0 = time.monotonic()
    sys.settrace(trace)
    try:
        suite = unittest.TestLoader().discover(tdir, top_level_dir=root if has_pkg else None)
        if suite.countTestCases() == 0:
            raise RuntimeError("No tests found.")
        res = CovResult()
        suite.run(res)
    finally:
        # Restore any outer tracer (e.g. when MutaSnap is run on itself) rather than clearing it.
        sys.settrace(old_trace)
        sys.path[:] = old_path
        # Evict modules imported during discovery so repeated in-process runs do not see stale modules.
        for m in set(sys.modules) - old_mods:
            sys.modules.pop(m, None)
    if not res.wasSuccessful():
        raise RuntimeError("Baseline test suite failed.")
    return {k: sorted(v) for k, v in line_map.items()}, import_time, time.monotonic() - t0
