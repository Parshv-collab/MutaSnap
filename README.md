# MutaSnap

> "In seconds, MutaSnap shows which of the lines you just changed no test would notice, and the exact change that slipped through."

## What is MutaSnap?

MutaSnap is a **differential mutation testing** tool for Python projects that use Python's built-in `unittest` framework. It runs using only the Python standard library (no third-party packages required).

In plain terms: after you edit Python code and your test suite passes, MutaSnap checks whether your tests would actually notice if a small bug were introduced on the lines you just changed.

---

## Why would you need it? (Tests vs. Coverage vs. Mutation Testing)

When you make a change and run your tests, a green test run can give false confidence:

1. **Passing tests** only show that your code did not fail on the inputs you happened to test. They do not prove that your assertions check the details of your new logic.
2. **Code coverage** (measuring which lines ran) only shows that Python *executed* a line. A test can run a function, ignore its return value or check only `result > 0`, and still get 100% line coverage.
3. **Mutation testing** goes one step further: it intentionally injects one tiny, controlled bug (called a **mutant**) into your code at a time—such as changing `>=` to `>`, `+` to `-`, or `True` to `False`—and re-runs your tests to see if any test fails.
4. **Differential mutation testing** (what MutaSnap does by default) only mutates the lines you recently changed in `git diff`. Instead of spending minutes mutating an entire codebase, you get fast feedback on your current edit.

*Prior art note:* Diff-scoped mutation testing is an established industry technique (documented by Google, and available as incremental modes in tools like Stryker and PIT). In Python, tools such as `mutmut` and `cosmic-ray` focus on full-project mutation testing and require external dependencies. MutaSnap is built as a zero-dependency, standard-library tool designed around `git diff`, per-test line selection, and separate reporting for assertion failures vs. runtime crashes.

---

## What happens when you run MutaSnap?

When you run `mutasnap` (or `python3 -m mutasnap`), it executes five steps:

1. **Find changed lines**: Runs `git diff` against a base commit (default: `HEAD`) to find added or modified lines in non-test `.py` files (or scans all non-test `.py` files if you pass `--all`).
2. **Run your baseline tests with tracing**: Runs your `unittest` suite once while Python's built-in `sys.settrace` and `threading.settrace` hooks record which specific tests execute each `(file, line)`. If your baseline tests fail, MutaSnap stops immediately with exit code `2`.
3. **Generate small bugs (mutants)**: Uses Python's `ast` (Abstract Syntax Tree) module to create one small change per site on the scoped lines, and verifies each mutant compiles cleanly with `compile()`.
4. **Run only the relevant tests in isolated copies**: Copies your project into temporary directories (your original files are never modified), runs a quick unmutated control check, and then tests each mutant using only the tests that actually touched that line. (Lines executed at module import time trigger the full test suite, shown as `[tests: all]`.)
5. **Print the report and score**: Summarizes how many mutants were caught, how many slipped through, and which lines had no tests at all.

---

## Understanding the statuses and scores

Every valid mutant ends in one of four statuses:

- **Killed (`assert`)**: A covering test failed with an `AssertionError` (or timed out after `max(5.0, 3.0 * baseline_duration)` seconds). This is the strongest signal that your tests actively check the behavior. *(Note: mutating a production `assert` statement also raises `AssertionError` and counts here.)*
- **Crashed (`crash`)**: A covering test failed with a runtime error other than `AssertionError` (for example, `NameError` or `TypeError` after deleting a variable assignment). Your tests caught the breakage indirectly, even if they didn't assert the exact value.
- **Survived**: At least one test executed the mutated line, and **every selected test passed**. This points to a gap in your test assertions—or an **equivalent mutant** (a syntax change that happens to behave identically for all inputs, such as `x > 0` vs `x >= 0` when `x` is only ever `1` or `-1`).
- **Uncovered**: No test executed that line during the baseline run, so MutaSnap skipped running tests for it.

### Total score vs. assertion-only score

MutaSnap prints two percentages (both rounded to 1 decimal place with `round(..., 1)`):

```text
Total score          = (assert_killed + crash_killed) / (assert_killed + crash_killed + survived + uncovered)
Assertion-only score = assert_killed / (assert_killed + crash_killed + survived + uncovered)
```

- **Total score** measures all mutants that caused a test failure (assertions + crashes). If you pass `--min-score`, MutaSnap compares this total score against your threshold.
- **Assertion-only score** shows the stricter percentage caught specifically by test assertions (or timeouts). Showing both side by side prevents runtime crashes from hiding weak assertions.

If every generated mutant fails `compile()`, the score is `0.0%` (never `100.0%`) and the number of dropped mutants is shown.

---

## What does a normal report look like?

Here is an actual MutaSnap report from a 1-line change in the included [`tests/real_world/workflow_tracker/`](tests/real_world/workflow_tracker/) project (`delta <= 2:` changed to `delta <= 3:` in `rules.py`):

```text
MutaSnap: 1 files, 3 mutants, 1 workers
Score: 33.3% (33.3% assertion-only)
Breakdown: 1 assert, 0 crash, 2 survived, 0 uncovered

Survived (covered, but no test noticed; some may be equivalent):
  src/workflow_tracker/rules.py:39  delta <= 3  ->  delta < 3  [tests: 2 (test_report.TestReport.test_summary_and_format_board_text, test_rules.TestRules.test_compute_urgency_score)]
  src/workflow_tracker/rules.py:39  3  ->  4  [tests: 2 (test_report.TestReport.test_summary_and_format_board_text, test_rules.TestRules.test_compute_urgency_score)]
```

How to read this:
- **Summary**: 1 file was in scope, 3 mutants were tested using 1 worker.
- **Scores**: 1 of 3 mutants was caught by an assertion (`33.3%`).
- **Survivors**: Each surviving line shows `file:line`, `original -> mutated`, and `[tests: N (...)]` naming the tests that executed that line—telling you *which* test file needs a boundary assertion for `delta == 3`.

---

## Installation and setup

### Prerequisites
- **Python 3.9 or newer** (uses `ast.unparse`; verified locally on **Python 3.11.17** and **Python 3.14.4**, with CI configured for Python `3.9`–`3.14`).
- **Git** (required for default diff mode; `--all` works without Git).
- A Python project using **`unittest`** for tests.

### Option A: Install locally as a CLI command

```bash
git clone https://github.com/Parshv-collab/MutaSnap.git
cd MutaSnap
pip install -e .
mutasnap --help
```

### Option B: Run directly without installing

```bash
PYTHONPATH=/path/to/MutaSnap python3 -m mutasnap --help
```

---

## Using MutaSnap on your own Python project

1. **Navigate to your project root**:
   ```bash
   cd your-project
   ```
2. **Make sure your `unittest` suite passes**:
   ```bash
   python3 -m unittest discover -s tests
   ```
3. **Run MutaSnap on your uncommitted changes**:
   ```bash
   mutasnap
   ```
   *(If you created brand-new files that aren't committed yet, run `git add -N <file>` so `git diff` includes them.)*
4. **Or run against a branch base / `src/` layout / whole project**:
   ```bash
   # Compare your branch against main:
   mutasnap --base $(git merge-base main HEAD)

   # For src/ layouts (like tests/real_world/workflow_tracker):
   mutasnap --src src --jobs 4

   # Mutate all non-test Python files instead of only changed lines:
   mutasnap --all --jobs 4
   ```

---

## Command-line options

```text
python3 -m mutasnap [--src DIR] [--tests DIR] [--base REF] [--all]
                    [--jobs N] [--min-score PCT] [--max-mutants N]
```

| Option | Default | What it does |
|---|---|---|
| `--src DIR` | `.` | Restricts mutated files to `DIR` and adds `DIR` to `sys.path`/`PYTHONPATH` (supports `src/` layouts). Must exist inside the project root (otherwise exits `2`). |
| `--tests DIR` | `tests` | Directory passed to `unittest` discovery. Missing directory or zero discovered tests exits `2`. |
| `--base REF` | `HEAD` | Git ref passed to `git diff -U0 --relative <base> --`. Missing `git`, non-Git dir (without `--all`), or invalid ref exits `2`. |
| `--all` | `False` | Mutates all non-test `.py` files under `--src` instead of only `git diff` lines. |
| `--jobs N` | `1` | Number of parallel worker threads, each with its own temporary copy of your project. Must be `>= 1`. |
| `--min-score PCT` | `None` | Exits with code `1` if the total mutation score is strictly below `PCT` (useful as a CI gate). |
| `--max-mutants N` | `None` | Evenly samples at most `N` mutant sites across all scoped files before running tests. Must be `>= 1`. |

### Exit codes
- **`0`**: Finished normally and met `--min-score` (if set), or no mutable lines were in scope.
- **`1`**: Mutation score was strictly below `--min-score`.
- **`2`**: Invalid arguments, nonexistent `--src`/`--tests`, missing `git`, invalid Git repo/ref, zero tests found, failing baseline tests, failed control run, or a `SyntaxError`/`UnicodeDecodeError` in a scoped file.

When `GITHUB_ACTIONS` is set in the environment, MutaSnap also prints `::warning file=...,line=...::mutant survived: ...` annotations for up to 20 survivors.

---

## Mutation operators

MutaSnap mutates one AST node per mutant and never mutates docstrings, string literals, type annotations, `if __name__ == "__main__":` blocks, or test files (`test/`, `tests/`, `test_*.py`, `*_test.py`, `conftest.py`, `tests.py`).

| Category | Mutation | Example |
|---|---|---|
| Comparisons | `<`↔`<=`, `>`↔`>=`, `==`↔`!=`, `in`↔`not in`, `is`↔`is not` | `qty >= 10` → `qty > 10` |
| Arithmetic & augmented assign | `+`↔`-`, `*`↔`/`, `+=`↔`-=`, `*=`↔`/=`, `//`→`/`, `%`→`*`, `**`→`*` | `total - discount` → `total + discount` |
| Boolean logic | `and`↔`or`, remove `not` | `not ok` → `ok` |
| Conditional negation | `if`/`while`/ternary/`assert` test → `not <test>` | `if ok:` → `if not ok:` |
| Integer constants | `0`↔`1`, other `int` `v` → `v + 1` (excludes `bool`) | `5` → `6` |
| Boolean constants | `True`↔`False` | `return False` → `return True` |
| Return values | `return <expr>` → `return None` (skips `return None` / bare `return`) | `return order` → `return None` |
| Statement deletion | `Assign`, `AugAssign`, or `Expr(Call)` → `pass` | `rate = 0.30` → `pass` |

See [MUTATION_OPERATORS.md](MUTATION_OPERATORS.md) for examples and exclusions.

---

## Real-world validation examples

The repository includes two substantial, independently runnable projects in [`tests/real_world/`](tests/real_world/) to validate MutaSnap on realistic single-file and multi-file codebases:

1. **Single-file project — [`tests/real_world/order_ledger/`](tests/real_world/order_ledger/)** (`order_ledger.py`, 6 `unittest` tests)
   - Stateful order & inventory ledger with stock reservations, customer tiers, promo codes, shipping thresholds, tax calculation, and cancellations (`low_stock_skus` and `summary_report` left untested to exercise uncovered reporting).
   - **Full-file (`--all --jobs 4`)**: `1 files, 132 mutants` → `Score: 72.0% (33.3% assertion-only)` (`44 assert, 51 crash, 30 survived, 7 uncovered`).
   - **Diff mode (multi-change: covered + uncovered line, `--jobs 2`)**: `1 files, 7 mutants` → `Score: 14.3% (14.3% assertion-only)` (`1 assert, 0 crash, 2 survived, 4 uncovered`).
   - **Diff mode (before vs. after adding a boundary assertion)**: `75.0%` (`3 assert, 1 survived`) → `100.0%` (`4 assert, 0 survived`).

2. **Multi-file `src/` project — [`tests/real_world/workflow_tracker/`](tests/real_world/workflow_tracker/)** (`src/workflow_tracker/` across 6 modules, 10 `unittest` tests)
   - Task-board tracker with `models.py`, `utils.py`, `rules.py`, `service.py`, `report.py`, and import-time constants in `__init__.py` (`overdue_ids` in `report.py` left untested).
   - **Full-project (`--all --src src --jobs 4`)**: `6 files, 166 mutants` → `Score: 78.9% (48.2% assertion-only)` (`80 assert, 51 crash, 23 survived, 12 uncovered`).
   - **Single-module diff (`rules.py`)**: `1 files, 3 mutants` → `Score: 33.3% (33.3% assertion-only)` (`1 assert, 0 crash, 2 survived, 0 uncovered`).
   - **Multi-module diff (`__init__.py`, `utils.py`, `service.py`, `report.py`, `--jobs 2`)**: `4 files, 16 mutants` → `Score: 43.8% (37.5% assertion-only)` (`6 assert, 1 crash, 3 survived, 6 uncovered`), demonstrating `[tests: all]` for import-time edits, per-test selection for function edits, and `uncovered` reporting for untested functions.

You can also run MutaSnap on itself (`python3 -m mutasnap --all --src mutasnap --jobs 4`), which measured `6 files, 418 mutants` → `Score: 80.4% (39.7% assertion-only)` (`166 assert, 170 crash, 59 survived, 23 uncovered`).

See [TESTING.md](TESTING.md) for exact commands to reproduce all unit tests and real-world runs.

---

## Limitations and safety

- **`unittest` only**: `pytest` is not supported.
- **Runs locally with your permissions (not a sandbox)**: Mutants execute real Python code on your machine. Only run MutaSnap on trusted codebases.
- **Untracked files**: `git diff` ignores untracked files; run `git add -N <file>` to include new files in diff mode.
- **Equivalent mutants**: MutaSnap cannot automatically distinguish equivalent mutants from real test gaps.
- **Subprocesses are not traced**: `sys.settrace` and `threading.settrace` trace threads in the current Python process, but code executed only inside child `subprocess` calls is not attributed to tests.
- **Multi-line constant folding**: CPython compiles multi-line constant tuples/lists onto the first line, so inner constant lines can appear as `uncovered`.
- **Shared external state**: `--jobs N` isolates project files per worker directory, but tests that share external databases, ports, or fixed `/tmp` paths can interfere.
- **Editable-install shadowing**: `--src` is prepended to `sys.path`/`PYTHONPATH`, but custom import hooks or `.pth` files can still shadow temporary copies.
- **Timeouts & grandchildren**: Mutants exceeding `max(5.0, 3.0 * baseline_duration)` seconds count as `killed`; `subprocess.run(..., timeout=...)` terminates the direct child process, not detached grandchild processes.
- **Scale & report cap**: `make_mutant` re-parses the file AST per executed mutant (slower on very large single files in `--all` mode; use `--max-mutants` to sample). Detail lines are capped at 20 (`... and N more`).

---

## Further documentation

- [TESTING.md](TESTING.md) — reproducing the 35 unit tests and the real-world `tests/real_world/` validations
- [ARCHITECTURE.md](ARCHITECTURE.md) — stage-by-stage technical architecture
- [EXPLAINING_THE_CODE.md](EXPLAINING_THE_CODE.md) — engineer walkthrough of key implementation decisions
- [MUTATION_OPERATORS.md](MUTATION_OPERATORS.md) — operator reference, examples, and exclusions
- [COVERAGE_AND_SCORING.md](COVERAGE_AND_SCORING.md) — tracing, test selection, and score math
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) — common errors and fixes
- [GLOSSARY.md](GLOSSARY.md) — plain-language definitions
- [AI_DISCLOSURE.md](AI_DISCLOSURE.md) — disclosure of AI assistance
