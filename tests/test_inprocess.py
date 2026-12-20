import contextlib
import io
import os
import sys
import tempfile
import unittest

from mutasnap.__main__ import _format_report, _parse_args, main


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
        # 19 survivors + 3 uncovered -> 19 surv + 1 uncov shown (cap 20)
        muts = [(f"a.py", i, f"o{i}", f"m{i}", "", ["t1"]) for i in range(1, 23)]
        statuses = ["survived"] * 19 + ["uncovered"] * 3
        text, score = _format_report(1, 22, muts, statuses, 2, True)
        self.assertEqual(score, 0.0)
        self.assertIn("2 workers", text)
        self.assertIn("Survived (covered, but no test noticed):", text)
        self.assertIn("Uncovered (no test runs this line):", text)
        self.assertIn("a.py:20  o20  ->  m20", text)
        self.assertNotIn("a.py:21  o21  ->  m21", text)
        self.assertIn("Note: truncated to 22 mutants (--max-mutants).", text)
        self.assertIn("Note: some survivors may be equivalent mutants.", text)

        # Exactly 20 survivors -> uncovered section omitted
        statuses20 = ["survived"] * 20 + ["uncovered"] * 2
        text20, _ = _format_report(1, 22, muts, statuses20, 1, False)
        self.assertNotIn("Uncovered (no test runs this line):", text20)
        self.assertNotIn("--max-mutants", text20)

        # 21 survivors -> only 20 shown
        statuses21 = ["survived"] * 21 + ["killed"]
        text21, score21 = _format_report(1, 22, muts, statuses21, 1, False)
        self.assertIn("a.py:20  o20  ->  m20", text21)
        self.assertNotIn("a.py:21  o21  ->  m21", text21)
        self.assertAlmostEqual(score21, 100.0 / 22)

        # 0 mutants -> 100% and no equivalent note
        text0, score0 = _format_report(1, 0, [], [], 1, False)
        self.assertEqual(score0, 100.0)
        self.assertNotIn("equivalent mutants", text0)

        # ALL tests label
        muts_all = [("a.py", 1, "x = 1", "pass", "", "ALL")]
        text_all, _ = _format_report(1, 1, muts_all, ["survived"], 1, False)
        self.assertIn("[tests run: all]", text_all)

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

        # Valid in-process run with --jobs 1, --max-mutants 1, --min-score
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            with open(os.path.join(tmp, "app.py"), "w") as f:
                f.write("def f(x):\n    return x + 1\n")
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
                    rc = main(["--all", "--jobs", "1", "--max-mutants", "1", "--min-score", "100"])
                self.assertEqual(rc, 0)
                self.assertIn("1 mutants", out.getvalue())
                self.assertIn("--max-mutants", out.getvalue())

                # Exact --max-mutants == total mutants (3) -> no truncation note; --min-score 101 -> exit 1
                out_eq = io.StringIO()
                with contextlib.redirect_stdout(out_eq):
                    rc_eq = main(["--all", "--jobs", "1", "--max-mutants", "3", "--min-score", "101"])
                self.assertEqual(rc_eq, 1)
                self.assertNotIn("--max-mutants", out_eq.getvalue())

                # Empty mutants (comment-only file) -> exit 0
                with open(os.path.join(tmp, "app.py"), "w") as f:
                    f.write("# comment only\n")
                with open(os.path.join(tmp, "tests", "test_app.py"), "w") as f:
                    f.write("import unittest, app\nclass T(unittest.TestCase):\n    def test_ok(self): pass\n")
                out2 = io.StringIO()
                with contextlib.redirect_stdout(out2):
                    rc2 = main(["--all"])
                self.assertEqual(rc2, 0)
                self.assertIn("No changed lines to mutate.", out2.getvalue())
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
            old_path = list(sys.path)
            old_trace = sys.gettrace()
            dummy = lambda frame, event, arg: None
            sys.settrace(dummy)
            try:
                _, _, dur = build_coverage(tmp, "tests")
                self.assertIs(sys.gettrace(), dummy)
                self.assertEqual(sys.path, old_path)
                self.assertNotIn("cov_mod_xyz", sys.modules)
                self.assertLess(dur, 60.0)
            finally:
                sys.settrace(old_trace)


if __name__ == "__main__":
    unittest.main()
