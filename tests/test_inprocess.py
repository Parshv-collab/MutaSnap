import contextlib
import io
import os
import sys
import tempfile
import unittest

from mutasnap.__main__ import Result, _format_report, _parse_args, main


class TestInProcess(unittest.TestCase):
    def test_parse_args_defaults_and_flags(self):
        args = _parse_args([])
        self.assertEqual(args.src, ".")
        self.assertEqual(args.tests, "tests")
        self.assertEqual(args.base, "HEAD")
        self.assertFalse(args.all)
        self.assertEqual(args.jobs, 1)
        self.assertIsNone(args.min_score)
        self.assertIsNone(args.max_mutants)

        custom = _parse_args(["--src", "pkg", "--tests", "t", "--base", "main", "--all", "--jobs", "3", "--min-score", "80", "--max-mutants", "5"])
        self.assertEqual(custom.src, "pkg")
        self.assertEqual(custom.tests, "t")
        self.assertEqual(custom.base, "main")
        self.assertTrue(custom.all)
        self.assertEqual(custom.jobs, 3)
        self.assertEqual(custom.min_score, 80.0)
        self.assertEqual(custom.max_mutants, 5)

    def test_format_report_caps_and_notes(self):
        # 19 survivors + 3 uncovered -> 19 surv + 1 uncov shown (cap 20) + "... and 2 more"
        kept = [Result("a.py", i, f"o{i}", f"m{i}", ["t1"], "survived") for i in range(1, 20)] + [
            Result("a.py", i, f"o{i}", f"m{i}", [], "uncovered") for i in range(20, 23)
        ]
        text, score = _format_report(1, kept, 2, True, dropped=2)
        self.assertEqual(score, 0.0)
        self.assertIn("2 workers (truncated) (2 dropped)", text)
        self.assertIn("Survived (covered, but no test noticed; some may be equivalent):", text)
        self.assertIn("[tests: 1 (t1)]", text)
        self.assertIn("Uncovered (no test runs this line):", text)
        self.assertIn("a.py:20  o20  ->  m20", text)
        self.assertNotIn("a.py:21  o21  ->  m21", text)
        self.assertIn("... and 2 more", text)

        # Exactly 20 survivors -> uncovered section omitted
        kept20 = [Result("a.py", i, f"o{i}", f"m{i}", ["t1"], "survived") for i in range(1, 21)] + [
            Result("a.py", 21, "o21", "m21", [], "uncovered")
        ]
        text20, _ = _format_report(1, kept20, 1, False)
        self.assertNotIn("Uncovered (no test runs this line):", text20)
        self.assertNotIn("(truncated)", text20)

        # 21 survivors -> only 20 shown + "... and 1 more" + both scores + rounded gate
        kept21 = [Result("a.py", i, f"o{i}", f"m{i}", ["t1"], "survived") for i in range(1, 22)] + [
            Result("a.py", 22, "o22", "m22", ["t1"], "killed"),
            Result("a.py", 23, "o23", "m23", ["t1"], "crashed"),
        ]
        text21, score21 = _format_report(1, kept21, 1, False)
        self.assertIn("a.py:20  o20  ->  m20", text21)
        self.assertNotIn("a.py:21  o21  ->  m21", text21)
        self.assertIn("... and 1 more", text21)
        self.assertIn("8.7% (4.3% assertion-only)", text21)
        self.assertIn("1 assert, 1 crash, 0 timeout, 21 survived, 0 uncovered", text21)
        self.assertEqual(score21, 8.7)

        # Timeout contributes to combined score (3/5 = 60.0%) but NOT assertion-only (1/5 = 20.0%)
        kept_to = [
            Result("a.py", 1, "a", "b", ["t1"], "killed"),
            Result("a.py", 2, "a", "b", ["t1"], "crashed"),
            Result("a.py", 3, "a", "b", ["t1"], "timeout"),
            Result("a.py", 4, "a", "b", ["t1"], "survived"),
            Result("a.py", 5, "a", "b", [], "uncovered"),
        ]
        text_to, score_to = _format_report(1, kept_to, 1, False)
        self.assertEqual(score_to, 60.0)
        self.assertIn("Score: 60.0% (20.0% assertion-only)", text_to)
        self.assertIn("Breakdown: 1 assert, 1 crash, 1 timeout, 1 survived, 1 uncovered", text_to)

        # 0 kept mutants -> 0.0% (safe fail-closed when all dropped)
        text0, score0 = _format_report(1, [], 1, False, dropped=3)
        self.assertEqual(score0, 0.0)
        self.assertIn("0.0% (0.0% assertion-only)", text0)
        self.assertIn("(3 dropped)", text0)

        # ALL tests label + GITHUB_ACTIONS warning
        old_gha = os.environ.get("GITHUB_ACTIONS")
        os.environ["GITHUB_ACTIONS"] = "true"
        try:
            text_all, _ = _format_report(1, [Result("a.py", 1, "x = 1", "pass", "ALL", "survived")], 1, False)
            self.assertIn("[tests: all]", text_all)
            self.assertIn("::warning file=a.py,line=1::mutant survived: x = 1 -> pass", text_all)
        finally:
            if old_gha is None:
                os.environ.pop("GITHUB_ACTIONS", None)
            else:
                os.environ["GITHUB_ACTIONS"] = old_gha

    def test_main_validation_and_inprocess_run(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(main(["--src", "no_such_dir_xyz"]), 2)
        self.assertIn("--src must exist", err.getvalue())

        err2 = io.StringIO()
        with contextlib.redirect_stderr(err2):
            self.assertEqual(main(["--jobs", "0"]), 2)
        self.assertIn("--jobs/--max-mutants", err2.getvalue())

        err3 = io.StringIO()
        with contextlib.redirect_stderr(err3):
            self.assertEqual(main(["--max-mutants", "0"]), 2)
        self.assertIn("--jobs/--max-mutants", err3.getvalue())

        for bad_score in ("nan", "-1", "101", "inf"):
            err4 = io.StringIO()
            with contextlib.redirect_stderr(err4):
                self.assertEqual(main(["--min-score", bad_score]), 2)
            self.assertIn("--min-score", err4.getvalue())

        # Valid in-process run with --jobs 1, --max-mutants 1, --min-score
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            with open(os.path.join(tmp, "app.py"), "w") as f:
                f.write("UNUSED = 1\ndef f(x):\n    return x + 1\n")
            with open(os.path.join(tmp, "tests", "test_app.py"), "w") as f:
                f.write(
                    "import unittest, app\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_f(self): self.assertEqual(app.f(1), 2)\n"
                )
            old_cwd = os.getcwd()
            out = io.StringIO()
            try:
                os.chdir(tmp)
                with contextlib.redirect_stdout(out):
                    rc = main(["--all", "--jobs", "1", "--max-mutants", "1", "--min-score", "0"])
                self.assertEqual(rc, 0)
                self.assertIn("1 mutants", out.getvalue())
                self.assertIn("(truncated)", out.getvalue())

                # Exact --max-mutants == total mutants (5) -> no truncation note; --min-score 100 -> exit 1 (60% < 100)
                out_eq = io.StringIO()
                with contextlib.redirect_stdout(out_eq):
                    rc_eq = main(["--all", "--jobs", "1", "--max-mutants", "5", "--min-score", "100"])
                self.assertEqual(rc_eq, 1)
                self.assertNotIn("(truncated)", out_eq.getvalue())

                # Empty mutants (comment-only file) -> exit 0
                with open(os.path.join(tmp, "app.py"), "w") as f:
                    f.write("# comment only\n")
                with open(os.path.join(tmp, "tests", "test_app.py"), "w") as f:
                    f.write("import unittest, app\nclass T(unittest.TestCase):\n    def test_ok(self): pass\n")
                out2 = io.StringIO()
                with contextlib.redirect_stdout(out2):
                    rc2 = main(["--all"])
                self.assertEqual(rc2, 0)
                self.assertIn("No mutable lines.", out2.getvalue())
            finally:
                os.chdir(old_cwd)

    def test_coverage_restores_trace_path_modules_and_duration(self):
        from mutasnap.coverage import build_coverage
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            with open(os.path.join(tmp, "cov_mod_xyz.py"), "w") as f:
                f.write("def g(): return 42\n")
            with open(os.path.join(tmp, "tests", "test_cov_xyz.py"), "w") as f:
                f.write("import unittest, cov_mod_xyz\nclass T(unittest.TestCase):\n    def test_g(self): self.assertEqual(cov_mod_xyz.g(), 42)\n")
            import threading
            old_path = list(sys.path)
            old_trace = sys.gettrace()
            get_ttrace = getattr(threading, "gettrace", lambda: threading._trace_hook)
            old_ttrace = get_ttrace()
            sys_dummy = lambda frame, event, arg: None
            thread_dummy = lambda frame, event, arg: None
            sys.settrace(sys_dummy)
            threading.settrace(thread_dummy)
            try:
                _, _, dur = build_coverage(tmp, "tests")
                self.assertIs(sys.gettrace(), sys_dummy)
                self.assertIs(get_ttrace(), thread_dummy)
                self.assertEqual(sys.path, old_path)
                self.assertNotIn("cov_mod_xyz", sys.modules)
                self.assertLess(dur, 60.0)
            finally:
                threading.settrace(old_ttrace)
                sys.settrace(old_trace)


if __name__ == "__main__":
    unittest.main()
