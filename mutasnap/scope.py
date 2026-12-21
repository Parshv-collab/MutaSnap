"""Diff scoping for MutaSnap."""
import os
import re
import subprocess

SKIP_DIRS = set(".git __pycache__ .venv venv .tox .mypy_cache .pytest_cache node_modules .eggs .mutasnap".split())
ROOT_SKIP = {"env", "build", "dist"}


def is_test_file(rel_path):
    """Return True if rel_path is a test file or inside a test directory."""
    parts = os.path.normpath(rel_path).split(os.sep)
    return any(p.lower() in ("test", "tests") for p in parts[:-1]) or (
        parts[-1].startswith("test_") or parts[-1].endswith("_test.py") or parts[-1] in ("conftest.py", "tests.py")
    )


def parse_diff(diff_text):
    """Parse unified -U0 diff text into {rel_path: set_of_changed_linenos}."""
    changed, cur = {}, None
    for line in diff_text.splitlines():
        if line.startswith("+++ "):
            # Ignore deleted files (+++ /dev/null) since there is no new file to mutate.
            cur = line[6:].strip() if line.startswith("+++ b/") else None
        elif cur and (m := re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", line)):
            # count == 0 marks pure deletions in the old file; only new/modified lines can be mutated.
            if (count := int(m.group(2) or 1)) > 0:
                changed.setdefault(cur, set()).update(range(int(m.group(1)), int(m.group(1)) + count))
    return changed


def changed_lines(root, base="HEAD", src="."):
    """Return {rel_path: set_of_linenos} for changed non-test .py files."""
    if base.startswith("-"):
        raise RuntimeError(f"Invalid --base ref: {base}")
    # -c flags override user git config (noprefix, mnemonicPrefix, color.diff, quotePath) that break parse_diff.
    cmd = ["git", "-C", root, "-c", "color.diff=never", "-c", "diff.noprefix=false",
           "-c", "diff.mnemonicPrefix=false", "-c", "core.quotePath=false", "diff", "-U0", "--relative", base]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError((res.stderr.strip() or "git diff failed").splitlines()[0])
    s = os.path.normpath(src)
    # Exclude test files so mutations only probe production code, never test assertions.
    return {
        os.path.normpath(k): v for k, v in parse_diff(res.stdout).items()
        if k.endswith(".py") and not is_test_file(k) and v and os.path.isfile(os.path.join(root, k))
        and not ((set((p := os.path.normpath(k).split(os.sep))[:-1]) & SKIP_DIRS) or (len(p) > 1 and p[0] in ROOT_SKIP))
        and (s == "." or os.path.normpath(k).startswith(s + os.sep))
    }


def all_source_lines(root, src="."):
    """Return {rel_path: None} for all non-test .py files under src."""
    out = {}
    for d, dirs, files in os.walk(os.path.normpath(os.path.join(root, src))):
        rskip = ROOT_SKIP if d == os.path.normpath(root) else ()
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and x not in rskip and x.lower() not in ("test", "tests")]
        for f in sorted(files):
            if f.endswith(".py") and not is_test_file(rel := os.path.relpath(os.path.join(d, f), root)):
                out[os.path.normpath(rel)] = None
    return out
