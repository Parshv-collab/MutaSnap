import os
import shutil
import subprocess
import sys
import tempfile
import unittest

DEMO_DIR = os.path.join(os.path.dirname(__file__), "demo")
REPO_ROOT = os.path.dirname(os.path.dirname(__file__))


class TestCLI(unittest.TestCase):
    def _run_cli(self, cwd, *args):
        env = dict(os.environ, PYTHONPATH=REPO_ROOT)
        return subprocess.run(
            [sys.executable, "-m", "mutasnap", *args],
            cwd=cwd, env=env, capture_output=True, text=True,
        )

    def _setup_demo(self, tmp, test_file):
        os.makedirs(os.path.join(tmp, "tests"))
        shutil.copy2(os.path.join(DEMO_DIR, "pricing.py"), os.path.join(tmp, "pricing.py"))
        shutil.copy2(os.path.join(DEMO_DIR, test_file), os.path.join(tmp, "tests", "test_pricing.py"))

    def test_demo_weak_vs_strong_and_min_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._setup_demo(tmp, "test_weak.py")
            res_weak = self._run_cli(tmp, "--all")
            self.assertEqual(res_weak.returncode, 0, res_weak.stderr)
            self.assertIn("Survived (covered, but no test noticed", res_weak.stdout)
            self.assertIn("Uncovered (no test runs this line):", res_weak.stdout)
            with open(os.path.join(tmp, "pricing.py")) as fh:
                self.assertIn("loyalty_bonus", fh.read())

            # --min-score 100 should exit 1 on weak suite
            res_fail = self._run_cli(tmp, "--all", "--min-score", "100")
            self.assertEqual(res_fail.returncode, 1)

            # --min-score 0 should exit 0
            res_pass = self._run_cli(tmp, "--all", "--min-score", "0")
            self.assertEqual(res_pass.returncode, 0)

            # --max-mutants truncates and reports
            res_max = self._run_cli(tmp, "--all", "--max-mutants", "2")
            self.assertEqual(res_max.returncode, 0)
            self.assertIn("(truncated)", res_max.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            self._setup_demo(tmp, "test_strong.py")
            res_strong = self._run_cli(tmp, "--all")
            self.assertEqual(res_strong.returncode, 0, res_strong.stderr)
            # Only the equivalent mutant (discount >= 0) may survive in total_price
            self.assertNotIn("qty >= 10", res_strong.stdout)
            self.assertNotIn("pricing.py:5  0  ->  1", res_strong.stdout)
            self.assertIn("Uncovered (no test runs this line):", res_strong.stdout)

    def test_bad_inputs_exit_2_without_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Not a git repo, no --all
            res = self._run_cli(tmp)
            self.assertEqual(res.returncode, 2)
            self.assertNotIn("Traceback", res.stderr)

            # Failing baseline
            os.makedirs(os.path.join(tmp, "tests"))
            with open(os.path.join(tmp, "app.py"), "w") as f:
                f.write("x = 1\n")
            with open(os.path.join(tmp, "tests", "test_app.py"), "w") as f:
                f.write("import unittest\nclass T(unittest.TestCase):\n    def test_f(self): self.fail('x')\n")
            res2 = self._run_cli(tmp, "--all")
            self.assertEqual(res2.returncode, 2)
            self.assertNotIn("Traceback", res2.stderr)

    @unittest.skipUnless(shutil.which("git"), "git not available")
    def test_no_changed_lines_exits_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init"], cwd=tmp, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "a@b.c"], cwd=tmp, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp, check=True)
            with open(os.path.join(tmp, "a.py"), "w") as f:
                f.write("x = 1\n")
            subprocess.run(["git", "add", "."], cwd=tmp, check=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=tmp, check=True, capture_output=True)
            res = self._run_cli(tmp)
            self.assertEqual(res.returncode, 0)
            self.assertIn("No changed lines to mutate.", res.stdout)

    def test_unparsable_and_non_utf8_exit_2_without_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            with open(os.path.join(tmp, "tests", "test_ok.py"), "w") as f:
                f.write("import unittest\nclass T(unittest.TestCase):\n    def test_ok(self): pass\n")
            # SyntaxError in source
            with open(os.path.join(tmp, "bad.py"), "w") as f:
                f.write("def broken(:\n")
            res1 = self._run_cli(tmp, "--all")
            self.assertEqual(res1.returncode, 2)
            self.assertNotIn("Traceback", res1.stderr)
            self.assertIn("bad.py", res1.stderr)

            # Non-UTF-8 bytes in source
            with open(os.path.join(tmp, "bad.py"), "wb") as f:
                f.write(b"\xff\xfe\x00\x00")
            res2 = self._run_cli(tmp, "--all")
            self.assertEqual(res2.returncode, 2)
            self.assertNotIn("Traceback", res2.stderr)

    def test_package_tests_all_path_survives_unused_constant(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "pkg"))
            os.makedirs(os.path.join(tmp, "tests"))
            with open(os.path.join(tmp, "pkg", "mod.py"), "w") as f:
                f.write("UNUSED = 1\ndef val():\n    return 5\n")
            with open(os.path.join(tmp, "tests", "__init__.py"), "w") as f:
                f.write("")
            with open(os.path.join(tmp, "tests", "helper.py"), "w") as f:
                f.write("EXPECTED = 5\n")
            with open(os.path.join(tmp, "tests", "test_mod.py"), "w") as f:
                f.write(
                    "import unittest\nfrom pkg import mod\nfrom .helper import EXPECTED\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_val(self): self.assertEqual(mod.val(), EXPECTED)\n"
                )
            res = self._run_cli(tmp, "--all", "--src", "pkg", "--jobs", "2")
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("1  ->  0", res.stdout)
            self.assertIn("2 survived", res.stdout)

    def test_src_layout_supported(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "src", "mypkg"))
            os.makedirs(os.path.join(tmp, "tests"))
            with open(os.path.join(tmp, "src", "mypkg", "__init__.py"), "w") as f:
                f.write("")
            with open(os.path.join(tmp, "src", "mypkg", "calc.py"), "w") as f:
                f.write("def add(a, b):\n    return a + b\n")
            with open(os.path.join(tmp, "tests", "test_calc.py"), "w") as f:
                f.write(
                    "import unittest\nfrom mypkg.calc import add\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_add(self): self.assertEqual(add(2, 3), 5)\n"
                )
            res = self._run_cli(tmp, "--all", "--src", "src")
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("100.0%", res.stdout)

            # Absolute --src path must still resolve against the worker copy, not the original tree
            res_abs = self._run_cli(tmp, "--all", "--src", os.path.join(tmp, "src"))
            self.assertEqual(res_abs.returncode, 0, res_abs.stderr)
            self.assertIn("100.0%", res_abs.stdout)

    def test_control_run_reports_cause_and_multiline_const_is_uncovered(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".mutasnap"))
            os.makedirs(os.path.join(tmp, "tests"))
            with open(os.path.join(tmp, ".mutasnap", "data.txt"), "w") as f:
                f.write("ok")
            with open(os.path.join(tmp, "app.py"), "w") as f:
                f.write("def vals():\n    return (\n        10,\n        20,\n    )\n")
            with open(os.path.join(tmp, "tests", "test_app.py"), "w") as f:
                f.write(
                    "import os, unittest, app\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_data(self):\n"
                    "        with open(os.path.join('.mutasnap', 'data.txt')) as fh:\n"
                    "            self.assertEqual(fh.read(), 'ok')\n"
                    "        self.assertEqual(app.vals(), (10, 20))\n"
                )
            res = self._run_cli(tmp, "--all")
            self.assertEqual(res.returncode, 2)
            self.assertIn("FileNotFoundError", res.stderr)

            # Remove .mutasnap dependency so control passes; multi-line constant tuple is folded by CPython
            with open(os.path.join(tmp, "tests", "test_app.py"), "w") as f:
                f.write(
                    "import unittest, app\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_vals(self): self.assertEqual(app.vals(), (10, 20))\n"
                )
            res2 = self._run_cli(tmp, "--all")
            self.assertEqual(res2.returncode, 0, res2.stderr)
            self.assertIn("Uncovered (no test runs this line):", res2.stdout)

    def test_traversal_abs_tests_factory_lazy_import_and_bom(self):
        with tempfile.TemporaryDirectory() as outer:
            sub = os.path.join(outer, "proj")
            ext = os.path.join(outer, "outside")
            os.makedirs(sub)
            os.makedirs(ext)
            os.makedirs(os.path.join(sub, "tests"))

            # --src ../outside and --tests ../outside must exit 2
            r_src = self._run_cli(sub, "--all", "--src", "../outside")
            self.assertEqual(r_src.returncode, 2)
            self.assertIn("inside the project root", r_src.stderr)
            r_tst = self._run_cli(sub, "--all", "--tests", "../outside")
            self.assertEqual(r_tst.returncode, 2)
            self.assertIn("inside the project root", r_tst.stderr)

            # Absolute --tests with sys.path.insert(0, ".../..") must mutate worker copy, not original
            with open(os.path.join(sub, "app.py"), "w") as f:
                f.write("def inc(x):\n    return x + 1\n")
            with open(os.path.join(sub, "tests", "test_app.py"), "w") as f:
                f.write(
                    "import os, sys, unittest\n"
                    "sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))\n"
                    "import app\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_inc(self): self.assertEqual(app.inc(1), 2)\n"
                )
            r_abs_t = self._run_cli(sub, "--all", "--tests", os.path.join(sub, "tests"))
            self.assertEqual(r_abs_t.returncode, 0, r_abs_t.stderr)
            self.assertIn("100.0%", r_abs_t.stdout)

            # Factory-built test class (<locals>) must not falsely crash-kill; score must be 0.0%
            with open(os.path.join(sub, "tests", "test_app.py"), "w") as f:
                f.write(
                    "import unittest, app\n"
                    "def make():\n"
                    "    class T(unittest.TestCase):\n"
                    "        def test_x(self): app.inc(1)\n"
                    "    return T\n"
                    "T = make()\n"
                )
            r_fac = self._run_cli(sub, "--all")
            self.assertEqual(r_fac.returncode, 0, r_fac.stderr)
            self.assertIn("0.0%", r_fac.stdout)

            # Lazy module import inside test_a (no assert) must still run test_b (with assert) via imp
            with open(os.path.join(sub, "app.py"), "w") as f:
                f.write("LIMIT = 1\n")
            with open(os.path.join(sub, "tests", "test_app.py"), "w") as f:
                f.write(
                    "import unittest\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_a(self): import app\n"
                    "    def test_b(self):\n"
                    "        import app\n"
                    "        self.assertEqual(app.LIMIT, 1)\n"
                )
            r_lazy = self._run_cli(sub, "--all")
            self.assertEqual(r_lazy.returncode, 0, r_lazy.stderr)
            self.assertIn("100.0%", r_lazy.stdout)

            # UTF-8 BOM file must parse and mutate cleanly
            with open(os.path.join(sub, "app.py"), "wb") as f:
                f.write(b"\xef\xbb\xbfLIMIT = 1\n")
            r_bom = self._run_cli(sub, "--all")
            self.assertEqual(r_bom.returncode, 0, r_bom.stderr)
            self.assertIn("100.0%", r_bom.stdout)

            # Existing PYTHONPATH must be preserved in worker subprocesses
            with open(os.path.join(ext, "ext_dep.py"), "w") as f:
                f.write("VAL = 7\n")
            with open(os.path.join(sub, "app.py"), "w") as f:
                f.write("import ext_dep\ndef get():\n    return ext_dep.VAL\n")
            with open(os.path.join(sub, "tests", "test_app.py"), "w") as f:
                f.write("import unittest, app\nclass T(unittest.TestCase):\n    def test_g(self): self.assertEqual(app.get(), 7)\n")
            env_pp = dict(os.environ, PYTHONPATH=os.pathsep.join([REPO_ROOT, ext]))
            r_pp = subprocess.run([sys.executable, "-m", "mutasnap", "--all"], cwd=sub, env=env_pp, capture_output=True, text=True)
            self.assertEqual(r_pp.returncode, 0, r_pp.stderr)
            self.assertIn("100.0%", r_pp.stdout)

    @unittest.skipUnless(shutil.which("git"), "git not available")
    def test_multiline_conditions_covered_and_body_only_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            app_py = os.path.join(tmp, "app.py")
            with open(app_py, "w") as f:
                f.write(
                    "def check(a, b):\n"
                    "    if (\n"
                    "        a > 0\n"
                    "        and b > 0\n"
                    "    ):\n"
                    "        return 10\n"
                    "    return 0\n\n"
                    "def spin(n):\n"
                    "    while (\n"
                    "        n > 0\n"
                    "        and n < 5\n"
                    "    ):\n"
                    "        n -= 1\n"
                    "    return n\n\n"
                    "def guard(x):\n"
                    "    assert (\n"
                    "        x > 0\n"
                    "        and x < 10\n"
                    "    )\n"
                    "    return x\n"
                )
            with open(os.path.join(tmp, "tests", "test_app.py"), "w") as f:
                f.write(
                    "import unittest, app\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_check(self):\n"
                    "        self.assertEqual(app.check(1, 1), 10)\n"
                    "        self.assertEqual(app.check(1, 0), 0)\n"
                    "    def test_spin(self):\n"
                    "        self.assertEqual(app.spin(2), 0)\n"
                    "        self.assertEqual(app.spin(6), 6)\n"
                    "    def test_guard(self):\n"
                    "        self.assertEqual(app.guard(5), 5)\n"
                )
            for c in [["git", "init"], ["git", "config", "user.email", "a@b.c"], ["git", "config", "user.name", "T"], ["git", "add", "."], ["git", "commit", "-m", "init"]]:
                subprocess.run(c, cwd=tmp, check=True, capture_output=True)

            # Full run: all multiline if/while/assert conditions must be covered (0 uncovered)
            r_all = self._run_cli(tmp, "--all")
            self.assertEqual(r_all.returncode, 0, r_all.stderr)
            self.assertIn("0 uncovered", r_all.stdout)

            # Diff on condition lines only: selects covering tests, 0 uncovered
            with open(app_py) as f:
                txt = f.read()
            txt = txt.replace("and b > 0", "and b >= 1", 1)
            txt = txt.replace("and n < 5", "and n < 4", 1)
            txt = txt.replace("and x < 10", "and x < 9", 1)
            with open(app_py, "w") as f:
                f.write(txt)
            r_diff = self._run_cli(tmp)
            self.assertEqual(r_diff.returncode, 0, r_diff.stderr)
            self.assertIn("0 uncovered", r_diff.stdout)
            self.assertNotIn("MutaSnap: 0 files", r_diff.stdout)

            # Body-only diff on line 6: must NOT mutate If.test
            subprocess.run(["git", "checkout", "--", "app.py"], cwd=tmp, check=True)
            with open(app_py) as f:
                txt2 = f.read().replace("return 10", "return 11", 1)
            with open(app_py, "w") as f:
                f.write(txt2)
            with open(os.path.join(tmp, "tests", "test_app.py"), "w") as f:
                f.write(
                    "import unittest, app\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_check(self):\n"
                    "        self.assertEqual(app.check(1, 1), 11)\n"
                )
            subprocess.run(["git", "commit", "-am", "body"], cwd=tmp, check=True, capture_output=True)
            with open(app_py) as f:
                txt3 = f.read().replace("return 11", "return 12", 1)
            with open(app_py, "w") as f:
                f.write(txt3)
            with open(os.path.join(tmp, "tests", "test_app.py"), "w") as f:
                f.write(
                    "import unittest, app\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_check(self):\n"
                    "        self.assertEqual(app.check(1, 1), 12)\n"
                )
            r_body = self._run_cli(tmp)
            self.assertEqual(r_body.returncode, 0, r_body.stderr)
            self.assertNotIn("a > 0 and b > 0", r_body.stdout)


if __name__ == "__main__":
    unittest.main()
