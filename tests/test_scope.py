import os
import shutil
import subprocess
import tempfile
import unittest

from mutasnap.scope import all_source_lines, changed_lines, is_test_file, parse_diff


class TestScope(unittest.TestCase):
    def test_is_test_file(self):
        self.assertTrue(is_test_file("tests/foo.py"))
        self.assertTrue(is_test_file("pkg/test/bar.py"))
        self.assertTrue(is_test_file("pkg/test_a.py"))
        self.assertTrue(is_test_file("pkg/a_test.py"))
        self.assertTrue(is_test_file("conftest.py"))
        self.assertTrue(is_test_file("app/tests.py"))
        self.assertTrue(is_test_file("pkg/testhelpers.py"))
        self.assertFalse(is_test_file("pkg/pricing.py"))
        self.assertFalse(is_test_file("testing/pricing.py"))

    def test_parse_diff_ignores_deletions(self):
        diff = "\n".join([
            "+++ b/app.py",
            "@@ -10,2 +10,0 @@",
            "-old1",
            "-old2",
            "@@ -20 +20,2 @@",
            "+new1",
            "+new2",
            "@@ -30 +32 @@",
            "+single",
        ])
        self.assertEqual(parse_diff(diff), {"app.py": {20, 21, 32}})

    @unittest.skipUnless(shutil.which("git"), "git not available")
    def test_git_repo_changed_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init"], cwd=tmp, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "a@b.c"], cwd=tmp, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp, check=True)
            os.makedirs(os.path.join(tmp, "tests"))
            with open(os.path.join(tmp, "app.py"), "w") as f:
                f.write("a = 1\nb = 2\nc = 3\n")
            with open(os.path.join(tmp, "README.md"), "w") as f:
                f.write("hi\n")
            with open(os.path.join(tmp, "tests", "test_app.py"), "w") as f:
                f.write("import unittest\n")
            subprocess.run(["git", "add", "."], cwd=tmp, check=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=tmp, check=True, capture_output=True)

            # Modify app.py (delete line 1, change line 3), modify README.md and test_app.py
            with open(os.path.join(tmp, "app.py"), "w") as f:
                f.write("b = 2\nc = 4\n")
            with open(os.path.join(tmp, "README.md"), "w") as f:
                f.write("hello\n")
            with open(os.path.join(tmp, "tests", "test_app.py"), "w") as f:
                f.write("import unittest\n# edit\n")

            got = changed_lines(tmp, "HEAD", ".")
            self.assertEqual(got, {"app.py": {2}})
            self.assertEqual(all_source_lines(tmp, "."), {"app.py": None})

    @unittest.skipUnless(shutil.which("git"), "git not available")
    def test_git_repo_subdirectory_scoping(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init"], cwd=tmp, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "a@b.c"], cwd=tmp, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp, check=True)
            sub = os.path.join(tmp, "proj")
            os.makedirs(sub)
            with open(os.path.join(sub, "app.py"), "w") as f:
                f.write("x = 1\n")
            subprocess.run(["git", "add", "."], cwd=tmp, check=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=tmp, check=True, capture_output=True)
            with open(os.path.join(sub, "app.py"), "w") as f:
                f.write("x = 2\n")
            self.assertEqual(changed_lines(sub, "HEAD", "."), {"app.py": {1}})

    @unittest.skipUnless(shutil.which("git"), "git not available")
    def test_git_config_noprefix_and_color_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init"], cwd=tmp, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "a@b.c"], cwd=tmp, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp, check=True)
            subprocess.run(["git", "config", "diff.noprefix", "true"], cwd=tmp, check=True)
            subprocess.run(["git", "config", "diff.mnemonicPrefix", "true"], cwd=tmp, check=True)
            subprocess.run(["git", "config", "color.diff", "always"], cwd=tmp, check=True)
            with open(os.path.join(tmp, "app.py"), "w") as f:
                f.write("x = 1\n")
            subprocess.run(["git", "add", "."], cwd=tmp, check=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=tmp, check=True, capture_output=True)
            with open(os.path.join(tmp, "app.py"), "w") as f:
                f.write("x = 2\n")
            self.assertEqual(changed_lines(tmp, "HEAD", "."), {"app.py": {1}})

    @unittest.skipUnless(shutil.which("git"), "git not available")
    def test_git_non_ascii_filename(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init"], cwd=tmp, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "a@b.c"], cwd=tmp, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp, check=True)
            p = os.path.join(tmp, "café.py")
            with open(p, "w", encoding="utf-8") as f:
                f.write("x = 1\n")
            subprocess.run(["git", "add", "."], cwd=tmp, check=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=tmp, check=True, capture_output=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write("x = 2\n")
            self.assertEqual(changed_lines(tmp, "HEAD", "."), {"café.py": {1}})

    def test_root_skip_dirs_not_dropped_when_nested(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "build"))
            os.makedirs(os.path.join(tmp, "pkg", "build"))
            with open(os.path.join(tmp, "build", "ignored.py"), "w") as f:
                f.write("x = 1\n")
            with open(os.path.join(tmp, "pkg", "build", "kept.py"), "w") as f:
                f.write("x = 1\n")
            self.assertEqual(all_source_lines(tmp, "."), {os.path.join("pkg", "build", "kept.py"): None})

    def test_not_a_git_repo_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(RuntimeError):
                changed_lines(tmp, "HEAD", ".")

    @unittest.skipUnless(shutil.which("git"), "git not available")
    def test_base_flag_injection_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init"], cwd=tmp, check=True, capture_output=True)
            with self.assertRaises(RuntimeError):
                changed_lines(tmp, "--output=" + os.path.join(tmp, "pwned"), ".")
            self.assertFalse(os.path.exists(os.path.join(tmp, "pwned")))

    @unittest.skipUnless(shutil.which("git"), "git not available")
    def test_changed_lines_skips_skip_dirs_and_root_skip(self):
        with tempfile.TemporaryDirectory() as tmp:
            for d in ("build", "pkg/build", ".venv", "src"):
                os.makedirs(os.path.join(tmp, d))
            files = ["build/gen.py", "pkg/build/kept.py", ".venv/dep.py", "src/app.py"]
            for rel in files:
                with open(os.path.join(tmp, rel), "w") as f:
                    f.write("x = 1\n")
            for c in [["git", "init"], ["git", "config", "user.email", "a@b.c"], ["git", "config", "user.name", "T"], ["git", "add", "."], ["git", "commit", "-m", "init"]]:
                subprocess.run(c, cwd=tmp, check=True, capture_output=True)
            for rel in files:
                with open(os.path.join(tmp, rel), "w") as f:
                    f.write("x = 2\n")
            self.assertEqual(
                changed_lines(tmp, "HEAD", "."),
                {os.path.normpath("pkg/build/kept.py"): {1}, os.path.normpath("src/app.py"): {1}},
            )


if __name__ == "__main__":
    unittest.main()
