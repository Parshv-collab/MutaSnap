import hashlib
import os
import shutil
import tempfile
import unittest

from mutasnap.runner import run_mutants


class TestRunner(unittest.TestCase):
    def _hash_tree(self, root):
        out = {}
        for d, _, fs in os.walk(root):
            for f in sorted(fs):
                p = os.path.join(d, f)
                with open(p, "rb") as fh:
                    out[os.path.relpath(p, root)] = hashlib.sha256(fh.read()).hexdigest()
        return out

    def test_timeout_kills_hanging_mutant_and_preserves_original_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            orig = "def loop(x):\n    while x < 0:\n        x += 1\n    return 1\n"
            with open(os.path.join(tmp, "app.py"), "w") as f:
                f.write(orig)
            with open(os.path.join(tmp, "tests", "test_app.py"), "w") as f:
                f.write(
                    "import unittest, app\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_loop(self):\n"
                    "        self.assertEqual(app.loop(1), 1)\n"
                )
            before = self._hash_tree(tmp)
            from mutasnap.mutate import find_sites
            sites = find_sites(orig, None)
            hang_site = [s for s in sites if s.kind == "neg_test"][0]
            ret_site = [s for s in sites if s.kind == "ret_none"][0]
            int_site = [s for s in sites if s.kind == "int"][0]
            items = [
                ("app.py", hang_site, ["test_app.T.test_loop"]),
                ("app.py", ret_site, []),
                ("app.py", int_site, "ALL"),
            ]
            res = run_mutants(tmp, "tests", items, {"app.py": orig}, timeout=0.5)
            after = self._hash_tree(tmp)
            self.assertEqual(before, after)
            self.assertEqual([st for st, _ in res], ["timeout", "uncovered", "killed"])

    def test_all_statuses_and_serial_parallel_timeout_parity(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            orig = (
                "def calc(x):\n"
                "    y = x + 1\n"
                "    while x < 0:\n"
                "        x += 1\n"
                "    return y\n"
            )
            with open(os.path.join(tmp, "app.py"), "w") as f:
                f.write(orig)
            with open(os.path.join(tmp, "tests", "test_app.py"), "w") as f:
                f.write(
                    "import unittest, app\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_calc(self):\n"
                    "        self.assertEqual(app.calc(1), 2)\n"
                )
            from mutasnap.mutate import find_sites
            sites = find_sites(orig, None)
            crash_site = [s for s in sites if s.kind == "del_stmt" and s.lineno == 2][0]
            hang_site = [s for s in sites if s.kind == "neg_test" and s.lineno == 3][0]
            surv_site = [s for s in sites if s.kind == "cmp" and s.lineno == 3][0]
            assert_site = [s for s in sites if s.kind == "ret_none" and s.lineno == 5][0]
            items = [
                ("app.py", assert_site, ["test_app.T.test_calc"]),
                ("app.py", crash_site, ["test_app.T.test_calc"]),
                ("app.py", hang_site, ["test_app.T.test_calc"]),
                ("app.py", surv_site, ["test_app.T.test_calc"]),
                ("app.py", assert_site, []),
            ]
            s1 = run_mutants(tmp, "tests", items, {"app.py": orig}, timeout=0.5, jobs=1)
            s2 = run_mutants(tmp, "tests", items, {"app.py": orig}, timeout=0.5, jobs=2)
            self.assertEqual(s1, s2)
            self.assertEqual([st for st, _ in s1], ["killed", "crashed", "timeout", "survived", "uncovered"])

    def test_serial_and_parallel_identical_statuses(self):
        demo = os.path.join(os.path.dirname(__file__), "demo")
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            shutil.copy2(os.path.join(demo, "pricing.py"), os.path.join(tmp, "pricing.py"))
            shutil.copy2(os.path.join(demo, "test_weak.py"), os.path.join(tmp, "tests", "test_pricing.py"))
            with open(os.path.join(tmp, "pricing.py")) as fh:
                orig = fh.read()
            from mutasnap.coverage import build_coverage
            from mutasnap.mutate import find_sites
            lmap, imp, dur = build_coverage(tmp, "tests")
            items = [
                ("pricing.py", s, lmap.get(("pricing.py", s.lineno)) or ("ALL" if ("pricing.py", s.lineno) in imp else []))
                for s in find_sites(orig, None)
            ]
            s1 = run_mutants(tmp, "tests", items, {"pricing.py": orig}, max(5.0, 3 * dur), jobs=1)
            s4 = run_mutants(tmp, "tests", items, {"pricing.py": orig}, max(5.0, 3 * dur), jobs=4)
            self.assertEqual(s1, s4)

    def test_control_run_failure_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            orig = "x = 1\n"
            with open(os.path.join(tmp, "app.py"), "w") as f:
                f.write(orig)
            from mutasnap.mutate import find_sites
            items = [("app.py", find_sites(orig, None)[0], ["nonexistent_test"])]
            with self.assertRaises(RuntimeError) as ctx:
                run_mutants(tmp, "missing_tests", items, {"app.py": orig}, timeout=2.0)
            self.assertIn("Control run failed", str(ctx.exception))

    def test_all_uncovered_skips_control_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig = "x = 1\n"
            from mutasnap.mutate import find_sites
            items = [("app.py", find_sites(orig, None)[0], [])]
            res = run_mutants(tmp, "nonexistent_tests", items, {"app.py": orig}, timeout=2.0)
            self.assertEqual(res, [("uncovered", "pass")])


if __name__ == "__main__":
    unittest.main()
