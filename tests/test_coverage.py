import os
import tempfile
import unittest

from mutasnap.coverage import build_coverage


class TestCoverage(unittest.TestCase):
    def test_per_test_and_import_time_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            with open(os.path.join(tmp, "mod.py"), "w") as f:
                f.write(
                    "CONST = 1 + 1\n"          # line 1: import time
                    "def a():\n"               # line 2: import time
                    "    return 10\n"          # line 3: test_a only
                    "def b():\n"               # line 4: import time
                    "    return 20\n"          # line 5: test_b only
                )
            with open(os.path.join(tmp, "tests", "test_mod.py"), "w") as f:
                f.write(
                    "import unittest\n"
                    "import mod\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_a(self):\n"
                    "        self.assertEqual(mod.a(), 10)\n"
                    "    def test_b(self):\n"
                    "        self.assertEqual(mod.b(), 20)\n"
                )
            line_map, imp, dur = build_coverage(tmp, "tests")
            self.assertGreaterEqual(dur, 0)
            self.assertIn(("mod.py", 1), imp)
            self.assertEqual(line_map[("mod.py", 3)], ["test_mod.T.test_a"])
            self.assertEqual(line_map[("mod.py", 5)], ["test_mod.T.test_b"])
            self.assertFalse(any(f.startswith("<") for f, _ in line_map))

    def test_failing_baseline_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            with open(os.path.join(tmp, "tests", "test_bad.py"), "w") as f:
                f.write(
                    "import unittest\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_fail(self):\n"
                    "        self.fail('boom')\n"
                )
            with self.assertRaises(RuntimeError) as ctx:
                build_coverage(tmp, "tests")
            self.assertIn("AssertionError: boom", str(ctx.exception))

    def test_unexpected_success_baseline_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            with open(os.path.join(tmp, "tests", "test_unexp.py"), "w") as f:
                f.write(
                    "import unittest\n"
                    "class T(unittest.TestCase):\n"
                    "    @unittest.expectedFailure\n"
                    "    def test_pass(self):\n"
                    "        self.assertTrue(True)\n"
                )
            with self.assertRaises(RuntimeError) as ctx:
                build_coverage(tmp, "tests")
            self.assertIn("unexpected success", str(ctx.exception))

    def test_missing_tests_dir_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(RuntimeError):
                build_coverage(tmp, "tests")

    def test_thread_execution_is_traced(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            with open(os.path.join(tmp, "worker.py"), "w") as f:
                f.write("def work():\n    return 99\n")
            with open(os.path.join(tmp, "tests", "test_worker.py"), "w") as f:
                f.write(
                    "import threading, unittest, worker\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_thread(self):\n"
                    "        out = []\n"
                    "        t = threading.Thread(target=lambda: out.append(worker.work()))\n"
                    "        t.start(); t.join()\n"
                    "        self.assertEqual(out, [99])\n"
                )
            line_map, _, _ = build_coverage(tmp, "tests")
            self.assertEqual(line_map[("worker.py", 2)], ["test_worker.T.test_thread"])


if __name__ == "__main__":
    unittest.main()
