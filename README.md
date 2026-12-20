# MutaSnap

> "MutaSnap shows which of the lines you just changed no test would notice, and the exact change that slipped through."

## 1. Project introduction

MutaSnap is a standalone **differential mutation testing** tool for Python `unittest` projects, built with a Python standard-library-only runtime.

When you edit a Python file and your test suite passes, tests may still execute your modified lines without asserting anything sensitive to their behaviour. MutaSnap reads `git diff` to locate only your changed lines, plants one small synthetic bug (a **mutant**) at a time on those lines, runs only the `unittest` cases that cover each line (falling back to the full suite for import-time lines, shown as `[tests run: all]`), and reports every change that slipped through.

**Comparison with existing tools**: Diff-scoped mutation testing is an established idea (Google published on diff-based mutation testing, and tools such as Stryker and PIT offer incremental modes). In Python, mature tools like `mutmut` and `cosmic-ray` target full-suite mutation testing and require external dependencies and configuration; MutaSnap trades broad configurability for a zero-dependency stdlib runtime, default `git diff` scoping, per-test `sys.settrace` selection, assertion-vs-crash kill attribution, and counting uncovered mutants in the score.

## 2. Why not just run tests or use coverage?

- **Passing tests** only prove that your code ran without failing on the inputs you wrote; they do not establish that your assertions would notice a regression.
- **Line coverage** only shows that a line executed, not that any assertion checked its output or side effects.
- **Mutation testing** checks whether your tests detect controlled behavioural changes (such as flipping `>=` to `>` or `+=` to `-=`).
- **Differential scope** focuses MutaSnap's default run on recently modified lines from `git diff`, keeping feedback fast on typical diffs.

## 3. Installation

MutaSnap's runtime requires only the Python standard library (`>= 3.9`, because it uses `ast.unparse`).

- **Prerequisites**: Python `3.9+` (tested locally on **3.11.17** and **3.14.4**; CI matrix in `.github/workflows/ci.yml` targets `3.9`–`3.14`), `git` (for differential mode; `--all` works without `git`), and a `unittest` test suite.
- **Option A — Install locally as a CLI command** (via `pyproject.toml`):

```bash
git clone https://github.com/Parshv-collab/MutaSnap.git
cd MutaSnap
pip install -e .
mutasnap --help
```

- **Option B — Run directly without installing**:

```bash
PYTHONPATH=/path/to/MutaSnap python3 -m mutasnap --help
```

## 4. Quick start

1. Enter a Python `unittest` project (with `src/` or flat layout):

```bash
cd your-project
```

2. Run your baseline test suite:

```bash
python3 -m unittest discover -s tests
```

3. Run MutaSnap on your uncommitted changes (or against a branch merge-base):

```bash
mutasnap
# or diff against the merge-base with main so only your branch's changes are mutated:
mutasnap --base $(git merge-base main HEAD)
```

4. Read the report:
   - **Killed**: broken down into `[Na/Mc]` — assertion failures vs runtime crashes (`NameError`/`TypeError` heuristic) and timeouts.
   - **Survived**: a test ran the mutated line and passed — an assertion gap (or an equivalent mutant).
   - **Uncovered**: no test executed that line on the main thread during baseline coverage.

## 5. CLI reference

```text
python3 -m mutasnap [--src DIR] [--tests DIR] [--base REF] [--all]
                    [--jobs N] [--min-score PCT] [--max-mutants N]
```

| Option | Default | Accepted values | Purpose & error behaviour |
|---|---|---|---|
| `--src DIR` | `.` | Existing directory relative to CWD | Restricts mutated files to `DIR` and adds `DIR` to `sys.path`/`PYTHONPATH` (supports `src/` layouts). Nonexistent `DIR` prints an error to `stderr` and exits `2`. |
| `--tests DIR` | `tests` | Directory relative to CWD | Directory passed to `unittest` discovery. Missing directory or zero discovered tests exits `2`. |
| `--base REF` | `HEAD` | Valid Git ref (`HEAD`, SHA, `$(git merge-base main HEAD)`) | Ref passed to `git diff -U0 --relative <base>`. Missing `git`, non-Git dir (without `--all`), or invalid ref exits `2`. |
| `--all` | `False` | Flag (`store_true`) | Mutates all non-test `.py` files under `--src` instead of only `git diff` lines. |
| `--jobs N` | `1` | Integer `>= 1` | Number of parallel worker threads, each with its own temporary project copy. `< 1` exits `2`. |
| `--min-score PCT` | `None` | Float (e.g. `80`, `75.5`) | Exit `1` if the displayed mutation score is strictly below `PCT`. |
| `--max-mutants N` | `None` | Integer `>= 1` | Stride-samples `N` sites evenly across files before mutant generation. `< 1` exits `2`. |

**Exit codes**:
- `0`: Completed with `score >= --min-score` (or no `--min-score`), or no mutable sites in scope.
- `1`: Mutation score is strictly below `--min-score`.
- `2`: Usage error, invalid `--jobs`/`--max-mutants`/nonexistent `--src`, missing `git`, invalid Git repo/ref, missing `--tests`, zero tests, failing baseline, failed control run, or `SyntaxError`/`UnicodeDecodeError` in a scoped source file.

**CI annotations**: When `GITHUB_ACTIONS` is set in the environment, MutaSnap emits `::warning file=...,line=...::mutant survived: ...` lines for up to 20 survivors.

## 6. How the mutation score works

Every kept mutant receives one of four statuses:

- **Killed (`assert`)**: a covering test failed with `AssertionError` in `stderr`, or timed out (`max(5.0, 3.0 * baseline_duration)` seconds).
- **Crashed (`crash`)**: a covering test exited non-zero without `AssertionError` in `stderr` (for example, `NameError` or `TypeError` after deleting an assignment). *Note: checking `b"AssertionError"` in `stderr` is a heuristic.*
- **Survived**: the line was covered, all selected tests passed.
- **Uncovered**: no test executed that line during baseline coverage (not executed; reported separately).

Formula (rounded to 1 decimal place, matching `--min-score`):

```text
score = (assert_killed + crash_killed) / (assert_killed + crash_killed + survived + uncovered)
```

If all generated mutants fail `compile()`, `score` is `0.0%` (never `100.0%`) and the dropped count is printed.

## 7. Mutation operators

MutaSnap mutates AST nodes (`mutasnap/mutate.py`; see [MUTATION_OPERATORS.md](MUTATION_OPERATORS.md)):

- **Comparison swaps**: `<`↔`<=`, `>`↔`>=`, `==`↔`!=`, `in`↔`not in`, `is`↔`is not`.
- **Arithmetic & augmented-assignment swaps**: `+`↔`-`, `*`↔`/` (and `+=`↔`-=`, `*=`↔`/=`), `//`→`/`, `%`→`*`, `**`→`*`.
- **Boolean swaps**: `and`↔`or`.
- **Negation removal**: `not x` → `x`.
- **Conditional negation**: `if`/`while`/ternary `if ... else ...`/`assert` test → `not <test>` (skipped if already `not ...`).
- **Constants**: `0`↔`1`, other `int` `v` → `v + 1` (excludes `bool`), `True`↔`False`.
- **Return-to-None**: `return expr` → `return None` (skipped if bare `return` or `return None`).
- **Statement deletion**: `Assign`, `AugAssign`, or call-expression `Expr(Call)` → `pass`.

Docstrings, string constants, type annotations, `if __name__ == "__main__":` blocks, and test files (`test/`, `tests/`, `test_*.py`, `*_test.py`, `conftest.py`, `tests.py`) are never mutated.

## 8. Worked example

The demo project in [`tests/demo/`](tests/demo/pricing.py) has `pricing.py` (`total_price` and an untested `loyalty_bonus` function) plus `test_weak.py` and `test_strong.py`.

### Default Git-diff workflow (1 changed line)

Editing line 3 (`if qty >= 10:` → `if qty >= 5:`) and running `python3 -m mutasnap` (0.43s):

```text
MutaSnap: 1 files, 1 lines, 3 mutants, 1 workers
Score: 0.0% (0 killed [0a/0c], 3 surv, 0 uncov)

Survived (covered, but no test noticed):
  pricing.py:3  qty >= 5  ->  not qty >= 5  [tests run: 2]
  pricing.py:3  qty >= 5  ->  qty > 5  [tests run: 2]
  pricing.py:3  5  ->  6  [tests run: 2]
Note: some survivors may be equivalent mutants.
```

### Whole-file (`--all --jobs 2`) weak → +1 assertion → strong

1. **Weak suite** (`test_weak.py`, 0.77s): `Score: 14.3% (3 killed [1a/2c], 11 surv, 7 uncov)`
2. **Add one assertion** (`self.assertEqual(pricing.total_price(100, 10), 900.0)`), rerun (0.76s):

```text
MutaSnap: 1 files, 13 lines, 21 mutants, 2 workers
Score: 42.9% (9 killed [7a/2c], 5 surv, 7 uncov)

Survived (covered, but no test noticed):
  pricing.py:5  discount > 0  ->  not discount > 0  [tests run: 2]
  pricing.py:5  discount > 0  ->  discount >= 0  [tests run: 2]
  pricing.py:5  0  ->  1  [tests run: 2]
  pricing.py:6  total = total - discount  ->  pass  [tests run: 1]
  pricing.py:6  total - discount  ->  total + discount  [tests run: 1]

Uncovered (no test runs this line):
  pricing.py:11  points >= 100  ->  not points >= 100
  pricing.py:11  points >= 100  ->  points > 100
  pricing.py:11  100  ->  101
  pricing.py:12  return points + 10  ->  return None
  pricing.py:12  points + 10  ->  points - 10
  pricing.py:12  10  ->  11
  pricing.py:13  return points  ->  return None
Note: some survivors may be equivalent mutants.
```

3. **Strong suite** (`test_strong.py`, 0.75s): `Score: 61.9% (13 killed [12a/1c], 1 surv, 7 uncov)` — the only covered survivor is the equivalent mutant `pricing.py:5  discount > 0  ->  discount >= 0`.

### Dogfooding: MutaSnap on itself

Running MutaSnap on `mutasnap/` (`python3 -m mutasnap --all --src mutasnap --jobs 4`, 1m23s):

```text
MutaSnap: 6 files, 380 lines, 383 mutants, 4 workers
Score: 79.1% (303 killed [145a/158c], 53 surv, 27 uncov)
```

The 27 uncovered mutants are mainly in `runner.py` worker threads / subprocess CLI paths that execute outside main-thread `sys.settrace` attribution, and the 53 survivors include equivalent/boundary mutants (such as `3.0 * dur` timeout margins and `ast.copy_location`).

### Summary of measured runs (Python 3.14.4)

| Target | Mode | Time | Mutants | Score |
|---|---|---|---|---|
| `pricing.py` (1 changed line) | `git diff` (`--jobs 1`) | 0.43s | 3 | `0.0%` (`0 killed [0a/0c], 3 surv, 0 uncov`) |
| `pricing.py` + `test_weak.py` | `--all --jobs 2` | 0.77s | 21 | `14.3%` (`3 killed [1a/2c], 11 surv, 7 uncov`) |
| `pricing.py` + `test_weak.py` (+1 assert) | `--all --jobs 2` | 0.76s | 21 | `42.9%` (`9 killed [7a/2c], 5 surv, 7 uncov`) |
| `pricing.py` + `test_strong.py` | `--all --jobs 2` | 0.75s | 21 | `61.9%` (`13 killed [12a/1c], 1 surv, 7 uncov`) |
| `mutasnap/` (6 files, 380 lines) | `--all --jobs 4` | 1m23s | 383 | `79.1%` (`303 killed [145a/158c], 53 surv, 27 uncov`) |

### Verify in 15 seconds

```bash
python3 sprint_count.py
python3 -m unittest discover -s tests -v
```

## 9. Architecture overview

```mermaid
flowchart LR
    A["CLI & Guards<br/>(__main__.py)"] --> B["Diff / File Scope<br/>(scope.py)"]
    B -->|"0 sites"| Z["Print 'No changed lines'<br/>Exit 0"]
    B -->|"sites"| C["Baseline & settrace Coverage<br/>(coverage.py)"]
    C -->|"invalid/fail"| E["Exit 2"]
    C --> D["Control Run + Lazy Worker Pool<br/>(runner.py -> mutate.py)"]
    D -->|"control fail"| E
    D --> G["Sorted Report, Score & Exit<br/>(__main__.py)"]
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the stage-by-stage breakdown.

## 10. Limitations and safety

- **`unittest` only**: `pytest` is not supported.
- **Equivalent mutants**: MutaSnap cannot automatically distinguish equivalent mutants from real test gaps.
- **Line-level AST mutations**: mutations target single-node AST patterns and do not model multi-line or architectural bugs.
- **Untracked files**: `git diff` ignores untracked files; run `git add -N <file>` to include them in differential mode.
- **Editable-install shadowing**: although `--src` is prepended to `sys.path` and `PYTHONPATH`, editable installs or site-packages resolution can shadow temporary copies if the project layout relies on non-standard import hooks.
- **Shared-state risks with parallel workers**: `--jobs N` isolates project files per worker, but tests touching external databases, ports, or fixed `/tmp` paths can interfere.
- **`sys.settrace` and threads / subprocesses**: `sys.settrace` only traces the main thread of the current Python process during baseline coverage; code executed only in spawned threads or child `subprocess` calls is not attributed to tests.
- **Local execution (not a sandbox)**: target code and mutants execute locally with your user permissions.
- **Timeouts & grandchild processes**: mutants exceeding `max(5.0, 3.0 * baseline_duration)` seconds are classified as `killed`; `subprocess.run(..., timeout=...)` kills the direct child process, not detached grandchild processes.
- **Nondeterministic tests**: flaky tests can cause inconsistent results across runs.
- **Scale & report cap**: `make_mutant` re-parses the file AST per executed site (quadratic in file size for full-file `--all` runs; use `--max-mutants` to stride-sample). Detail output shows at most 20 lines (sorted by file and line) with `... and N more`.

## 11. Troubleshooting

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for diagnostics and remedies.

## 12. Further documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — internal pipeline stages, inputs/outputs, and design decisions
- [MUTATION_OPERATORS.md](MUTATION_OPERATORS.md) — operator reference, examples, and exclusions
- [COVERAGE_AND_SCORING.md](COVERAGE_AND_SCORING.md) — `sys.settrace` attribution, import-time handling, and score math
- [TESTING.md](TESTING.md) — verified Python versions, 28-test inventory, and demo reproduction
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) — common failures and remedies
- [GLOSSARY.md](GLOSSARY.md) — plain-language definitions
- [AI_DISCLOSURE.md](AI_DISCLOSURE.md) — disclosure of AI assistance
