# Testing MutaSnap

## 1. Test environment

- **OS**: Linux
- **Dependencies**: Python standard library only (`unittest`, `tempfile`, `subprocess`, `shutil`, `ast`, `hashlib`), plus `git` CLI for Git-diff scoping tests.
- **Line-budget checker**: `python3 sprint_count.py` (official competition counter; 300 counted LOC limit, 120-character line width).

## 2. Python versions actually run

- **Python 3.14.4**: `python3 -m unittest discover -s tests -v` — **24 tests**, `OK`
- **Python 3.11.17**: `python3.11 -m unittest discover -s tests -v` — **24 tests**, `OK`
- **Python 3.9 limitation**: Python 3.9 was **not** installed in the local test environment, so runtime execution on Python 3.9 has not been verified locally (though the codebase avoids Python 3.10+ syntax such as `match` and `X | Y` type unions, and `.github/workflows/ci.yml` includes `"3.9"` in its matrix).

## 3. Test organisation (24 tests total)

| Test module | Category | What it verifies |
|---|---|---|
| `tests/test_scope.py` | Unit & Git integration | `is_test_file` rules; `parse_diff` ignoring deleted (`+c,0`) hunks; throwaway Git repo (including subdirectory `--relative` scoping) proving only changed lines are scoped and test/non-`.py` files are excluded; non-Git directory raising `RuntimeError`. |
| `tests/test_mutate.py` | Operator & AST unit tests | All 9 operator categories produce valid syntax; docstrings, string literals, annotations, and `if __name__ == "__main__":` are never mutated; `bool` constants are not treated as `int`; original line numbers are preserved across comments and blank lines. |
| `tests/test_coverage.py` | Coverage unit/integration | Per-test `sys.settrace` attribution vs `import_time` separation; failing baseline raising `RuntimeError`; missing `tests` directory raising `RuntimeError`. |
| `tests/test_runner.py` | Runner, safety & parallel tests | SHA-256 hash check proving original tree is byte-identical after execution; hanging mutant (`while not (x < 0):`) killed by timeout; import-time (`"ALL"`) and uncovered (`[]`) handling; serial (`jobs=1`) vs parallel (`jobs=4`) status parity on the demo project. |
| `tests/test_inprocess.py` | In-process CLI & coverage unit tests | `_parse_args` defaults/flags; `_format_report` 20-line cap (19/20/21 items), truncation, and equivalent-mutant notes; `main()` validation (`--src`, `--jobs`, `--max-mutants`, `--min-score`); `build_coverage` restoration of `sys.gettrace()`, `sys.path`, and `sys.modules`. |
| `tests/test_cli.py` | End-to-end CLI integration | Demo weak vs strong suites; `--min-score` exit `1` and `0`; `--max-mutants` truncation note; package-style `tests/` with relative imports on `ALL` path; exit `2` without tracebacks on non-Git dir, failing baseline, `SyntaxError`, and `UnicodeDecodeError`; clean Git repo exiting `0` with `No changed lines to mutate.`. |

## 4. Demo reproduction commands

The demo project lives in `tests/demo/` (`pricing.py`, `test_weak.py`, `test_strong.py`).

### Run the full test suite and LOC check

```bash
python3 sprint_count.py
python3 -m unittest discover -s tests -v
```

### Reproduce the weak-suite before/after demo in a temporary copy

```bash
python3 -c '
import os, shutil, subprocess, sys, tempfile
repo = os.getcwd()
env = dict(os.environ, PYTHONPATH=repo)
with tempfile.TemporaryDirectory() as tmp:
    os.makedirs(os.path.join(tmp, "tests"))
    shutil.copy2("tests/demo/pricing.py", os.path.join(tmp, "pricing.py"))
    shutil.copy2("tests/demo/test_weak.py", os.path.join(tmp, "tests", "test_pricing.py"))
    print("--- BEFORE ---")
    print(subprocess.run([sys.executable, "-m", "mutasnap", "--all", "--jobs", "2"], cwd=tmp, env=env, text=True, capture_output=True).stdout)
    tp = os.path.join(tmp, "tests", "test_pricing.py")
    txt = open(tp).read().replace(
        "self.assertGreater(pricing.total_price(100, 12, 10), 0)",
        "self.assertGreater(pricing.total_price(100, 12, 10), 0)\n        self.assertEqual(pricing.total_price(100, 10), 900.0)",
    )
    open(tp, "w").write(txt)
    print("--- AFTER ---")
    print(subprocess.run([sys.executable, "-m", "mutasnap", "--all", "--jobs", "2"], cwd=tmp, env=env, text=True, capture_output=True).stdout)
'
```

Measured timings on Python 3.14.4 (`--all --jobs 2`):
- Weak suite (before): **0.67s** (`Score: 17%`, 3 killed, 10 survived, 5 uncovered)
- Weak suite + 1 assertion (after): **0.68s** (`Score: 44%`, 8 killed, 5 survived, 5 uncovered)
- Strong suite (`test_strong.py`): **0.70s** (`Score: 67%`, 12 killed, 1 survived, 5 uncovered)
- Default `git diff` on 1 changed line: **0.28s** (`Score: 0%`, 0 killed, 2 survived, 0 uncovered)

## 5. Line budget check

```bash
python3 sprint_count.py
```

Current count: **299 / 300** counted lines (0 lines over 120 characters).
