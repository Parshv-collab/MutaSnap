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
            orig = "def loop(x):\n    while x < 0:\n        break\n    return 1\n"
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
            mut_hang = "def loop(x):\n    while not (x < 0):\n        pass\n    return 1\n"
            mutants = [
                ("app.py", 2, "x < 0", "not (x < 0)", mut_hang, ["test_app.T.test_loop"]),
                ("app.py", 4, "return 1", "return None", "def loop(x):\n    return None\n", []),
                ("app.py", 1, "CONST = 1", "CONST = 0", "def loop(x):\n    return 0\n", "ALL"),
            ]
            statuses = run_mutants(tmp, "tests", mutants, {"app.py": orig}, timeout=0.5)
            after = self._hash_tree(tmp)
            self.assertEqual(before, after)
            self.assertEqual(statuses, ["killed", "uncovered", "killed"])

    def test_serial_and_parallel_identical_statuses(self):
        demo = os.path.join(os.path.dirname(__file__), "demo")
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            shutil.copy2(os.path.join(demo, "pricing.py"), os.path.join(tmp, "pricing.py"))
            shutil.copy2(os.path.join(demo, "test_weak.py"), os.path.join(tmp, "tests", "test_pricing.py"))
            with open(os.path.join(tmp, "pricing.py")) as fh:
                orig = fh.read()
            from mutasnap.coverage import build_coverage
            from mutasnap.mutate import find_sites, make_mutant
            lmap, imp, dur = build_coverage(tmp, "tests")
            mutants = []
            for s in find_sites(orig, None):
                res = make_mutant(orig, s)
                if res:
                    tests = lmap.get(("pricing.py", s[3])) or ("ALL" if ("pricing.py", s[3]) in imp else [])
                    mutants.append(("pricing.py", s[3], s[4], res[1], res[0], tests))
            s1 = run_mutants(tmp, "tests", mutants, {"pricing.py": orig}, max(5.0, 3 * dur), jobs=1)
            s4 = run_mutants(tmp, "tests", mutants, {"pricing.py": orig}, max(5.0, 3 * dur), jobs=4)
            self.assertEqual(s1, s4)


if __name__ == "__main__":
    unittest.main()
