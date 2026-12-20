# MutaSnap

> "MutaSnap shows which of the lines you just changed no test would notice, and the exact change that slipped through."

## 1. Project introduction

MutaSnap is a standalone **differential mutation testing** tool for Python `unittest` projects, implemented using only the Python standard library.

When you modify a Python file and your test suite passes, it is easy to assume your changes are well-tested. In practice, tests often execute a modified line without asserting anything sensitive to its behaviour. MutaSnap solves this by reading `git diff` to locate only the lines you changed, planting one small synthetic bug (a **mutant**) at a time on those lines, running only the `unittest` cases that actually execute each line (falling back to the full suite for import-time-only lines, shown as `[tests run: all]`), and reporting every change that slipped through.

**Who should use it**: Python developers using `unittest` who want fast feedback on test gaps right after making a change—without waiting for a full-repository mutation run.

**Comparison with existing tools**: Diff-scoped mutation testing is an established idea (Google published on diff-based mutation testing, and tools like Stryker and PIT offer incremental modes). In Python, mature tools such as `mutmut` and `cosmic-ray` target full-suite mutation testing and require external dependencies and configuration; MutaSnap trades broad configurability for zero dependencies (Python stdlib only), default `git diff` scoping, per-test `sys.settrace` selection, and counting uncovered mutants in the score.

## 2. Why not just run tests or use coverage?

- **Passing tests** only prove that your code ran without failing on the inputs you wrote; they do not establish that your assertions would notice a regression.
- **Line coverage** only shows that a line executed during a test run, not that any assertion checked its output or side effects.
- **Mutation testing** checks whether your tests detect controlled behavioural changes (for example, flipping `>=` to `>` or `+` to `-`).
- **Differential scope** focuses MutaSnap's default run on recently modified lines from `git diff`, keeping feedback fast enough to run locally before committing.

## 3. Installation

MutaSnap uses the Python standard library only and has no third-party dependencies.

- **Prerequisites**: `python3`, `git` (for default differential mode; `--all` works without `git`), and a project with `unittest` tests.
- **Verified Python versions**: Tested on **Python 3.11.17** and **Python 3.14.4** (written to avoid Python 3.10+ syntax such as `match` and `X | Y` unions; Python 3.9 itself was not available in the local test environment).

Clone the repository and run MutaSnap directly from its root or with `PYTHONPATH` pointing to it:

```bash
git clone <repository-url>
cd Sprint_new
python3 -m mutasnap --help
```

*(There is no PyPI package; run MutaSnap as a module with `python3 -m mutasnap`.)*

## 4. Quick start

1. Enter a Python `unittest` project that is a Git repository (or pass `--all` if not using `git`):

```bash
cd your-project
```

2. Ensure your baseline test suite passes:

```bash
python3 -m unittest discover -s tests
```

3. Run MutaSnap (assuming `mutasnap` is on `PYTHONPATH` or installed in your environment):

```bash
python3 -m mutasnap
```

4. Read the report:
   - **Survived**: a test ran the mutated line and still passed — a gap in your assertions (or an equivalent mutant).
   - **Uncovered**: no test in your suite executed that line at all.
   - **Killed**: at least one test failed or timed out when the mutant was applied.

If you see `No changed lines to mutate.`, either your working tree matches `HEAD` or your changes are only in untracked files (see `git add -N` under [Limitations and safety](#10-limitations-and-safety)).

## 5. CLI reference

```text
python3 -m mutasnap [--src DIR] [--tests DIR] [--base REF] [--all]
                    [--jobs N] [--min-score PCT] [--max-mutants N]
```

| Option | Default | Accepted values | Purpose & error behaviour |
|---|---|---|---|
| `--src DIR` | `.` | Directory path relative to CWD | Restricts mutated files to `DIR`. Nonexistent `DIR` prints an error to `stderr` and exits `2`. |
| `--tests DIR` | `tests` | Directory path relative to CWD | Directory passed to `unittest` test discovery. Missing directory or zero discovered tests exits `2`. |
| `--base REF` | `HEAD` | Any valid Git ref (`HEAD`, `main`, commit SHA) | Ref passed to `git diff -U0 <base>`. Missing `git`, non-Git directory (without `--all`), or invalid ref exits `2`. |
| `--all` | `False` | Flag (`store_true`) | Mutates all non-test `.py` files under `--src` instead of only `git diff` lines. |
| `--jobs N` | `1` | Integer `>= 1` | Number of parallel worker threads, each using its own temporary project copy. Values `< 1` exit `2`. |
| `--min-score PCT` | `None` | Float (e.g. `80`, `75.5`) | Exit `1` if the final mutation score is strictly below `PCT`. |
| `--max-mutants N` | `None` | Integer `>= 1` | Caps the number of mutants executed and notes truncation in the report. Values `< 1` exit `2`. |

**Exit codes**:
- `0`: Completed successfully (and score `>= --min-score` if set), or nothing in scope to mutate.
- `1`: Mutation score is strictly below `--min-score`.
- `2`: Usage error (`argparse`, `--jobs < 1`, `--max-mutants < 1`), missing `git`, invalid Git repo/ref, missing `--tests` directory, zero tests discovered, or failing baseline suite.

**Examples**:

```bash
# Default: diff against HEAD, 1 worker
python3 -m mutasnap

# Diff against main with 4 parallel workers and a 80% score gate
python3 -m mutasnap --base main --jobs 4 --min-score 80

# Mutate all source files under src/ and cap at 50 mutants
python3 -m mutasnap --src src --all --max-mutants 50
```

## 6. How the mutation score works

Every valid mutant receives one of three statuses:

- **Killed**: at least one covering test failed (non-zero exit code) or timed out (`max(5.0, 3.0 * baseline_duration)` seconds).
- **Survived**: the line was covered, all selected tests ran and passed, and no test noticed the mutation.
- **Uncovered**: no test executed that line during baseline coverage collection (mutants are not run and are listed separately).

The mutation score is calculated as:

```text
score = killed / (killed + survived + uncovered)
```

Displayed rounded to the nearest whole percent (`{score:.0f}%`), or `100%` if 0 mutants are run.

**Why uncovered and survived are shown separately**: an **uncovered** mutant means the line was never executed at all (a coverage gap), whereas a **survived** mutant means tests *did* run the line yet failed to detect the change (an assertion gap). Note that **equivalent mutants**—mutations that do not change observable behaviour for any input, such as `discount > 0` vs `discount >= 0` when subtracting `0`—can survive even when tests are thorough.

## 7. Mutation operators

MutaSnap applies a focused set of AST-level operators (see [MUTATION_OPERATORS.md](MUTATION_OPERATORS.md) for full details and exclusions):

| Operator | Original | Mutated |
|---|---|---|
| Comparison swap | `a < b`, `a > b`, `a == b` | `a <= b`, `a >= b`, `a != b` (and reverse) |
| Arithmetic swap | `a + b`, `a * b` | `a - b`, `a / b` (and reverse) |
| Boolean swap | `a and b` | `a or b` (and reverse) |
| Negation removal | `not ok` | `ok` |
| Conditional negation | `if cond:` / `while cond:` | `if not cond:` / `while not cond:` (skipped if already `not ...`) |
| Integer constants | `0` / `1` | `1` / `0` (excludes `bool`) |
| Boolean constants | `True` / `False` | `False` / `True` |
| Return-to-None | `return expr` | `return None` (skipped if bare `return` or `return None`) |
| Statement deletion | `x = 1`, `x += 1`, `log(x)` | `pass` |

Docstrings, string constants, type annotations, `if __name__ == "__main__":` blocks, and test files are never mutated. Other operators (such as `//`, `%`, `**`, `in`, `is`, or string edits) are not mutated.

## 8. Worked example

The demo project in [`tests/demo/`](tests/demo/pricing.py) contains `pricing.py` (`total_price` and an untested `loyalty_bonus` function) alongside `test_weak.py` and `test_strong.py`.

### Default Git-diff workflow (changed lines only)

When `pricing.py` is committed in a Git repository and only line 3 (`if qty >= 10:` -> `if qty >= 5:`) is edited, running `python3 -m mutasnap` without `--all` mutates only that single changed line (0.28s):

```text
MutaSnap: 1 files, 1 changed lines, 2 mutants, 1 workers
Score: 0% (0 killed, 2 survived, 0 uncovered)

Survived (covered, but no test noticed):
  pricing.py:3  qty >= 5  ->  not qty >= 5  [tests run: 2]
  pricing.py:3  qty >= 5  ->  qty > 5  [tests run: 2]
Note: some survivors may be equivalent mutants.
```

### Whole-file (`--all`) before/after improvement

1. **Weak suite** (`test_weak.py` only asserts `total_price(...) > 0`), run with `--all --jobs 2` (0.67s):

```text
MutaSnap: 1 files, 13 changed lines, 18 mutants, 2 workers
Score: 17% (3 killed, 10 survived, 5 uncovered)

Survived (covered, but no test noticed):
  pricing.py:3  qty >= 10  ->  not qty >= 10  [tests run: 2]
  pricing.py:5  discount > 0  ->  not discount > 0  [tests run: 2]
  pricing.py:1  0  ->  1  [tests run: all]
  pricing.py:3  qty >= 10  ->  qty > 10  [tests run: 2]
  pricing.py:4  total = total * 0.9  ->  pass  [tests run: 1]
  pricing.py:5  discount > 0  ->  discount >= 0  [tests run: 2]
  pricing.py:6  total = total - discount  ->  pass  [tests run: 1]
  pricing.py:4  total * 0.9  ->  total / 0.9  [tests run: 1]
  pricing.py:5  0  ->  1  [tests run: 2]
  pricing.py:6  total - discount  ->  total + discount  [tests run: 1]

Uncovered (no test runs this line):
  pricing.py:11  points >= 100  ->  not points >= 100
  pricing.py:13  return points  ->  return None
  pricing.py:11  points >= 100  ->  points > 100
  pricing.py:12  return points + 10  ->  return None
  pricing.py:12  points + 10  ->  points - 10
Note: some survivors may be equivalent mutants.
```

2. **Add one assertion** for the `qty == 10` bulk-discount boundary:

```python
self.assertEqual(pricing.total_price(100, 10), 900.0)
```

3. **Rerun with `--all --jobs 2`** (0.68s):

```text
MutaSnap: 1 files, 13 changed lines, 18 mutants, 2 workers
Score: 44% (8 killed, 5 survived, 5 uncovered)

Survived (covered, but no test noticed):
  pricing.py:5  discount > 0  ->  not discount > 0  [tests run: 2]
  pricing.py:5  discount > 0  ->  discount >= 0  [tests run: 2]
  pricing.py:6  total = total - discount  ->  pass  [tests run: 1]
  pricing.py:5  0  ->  1  [tests run: 2]
  pricing.py:6  total - discount  ->  total + discount  [tests run: 1]

Uncovered (no test runs this line):
  pricing.py:11  points >= 100  ->  not points >= 100
  pricing.py:13  return points  ->  return None
  pricing.py:11  points >= 100  ->  points > 100
  pricing.py:12  return points + 10  ->  return None
  pricing.py:12  points + 10  ->  points - 10
Note: some survivors may be equivalent mutants.
```

All 5 mutants on the bulk-discount path (`qty >= 10`, `total * 0.9`, and the default `discount=0` import-time mutant) are now killed, leaving only the `discount > 0` branch survivors and the uncovered `loyalty_bonus` lines.

4. **Strong suite** (`test_strong.py` with `--all --jobs 2`, 0.70s):

```text
MutaSnap: 1 files, 13 changed lines, 18 mutants, 2 workers
Score: 67% (12 killed, 1 survived, 5 uncovered)

Survived (covered, but no test noticed):
  pricing.py:5  discount > 0  ->  discount >= 0  [tests run: 5]

Uncovered (no test runs this line):
  pricing.py:11  points >= 100  ->  not points >= 100
  pricing.py:13  return points  ->  return None
  pricing.py:11  points >= 100  ->  points > 100
  pricing.py:12  return points + 10  ->  return None
  pricing.py:12  points + 10  ->  points - 10
Note: some survivors may be equivalent mutants.
```

In the strong suite, the only covered survivor is `pricing.py:5  discount > 0  ->  discount >= 0`, which is an equivalent mutant (`total - 0 == total`), and `loyalty_bonus` remains uncovered because no test calls it.

### Dogfooding: MutaSnap on itself

Running MutaSnap on its own `mutasnap/` package (`python3 -m mutasnap --all --src mutasnap --jobs 4`, 1m15s):

```text
MutaSnap: 6 files, 382 changed lines, 291 mutants, 4 workers
Score: 75% (218 killed, 30 survived, 43 uncovered)
```

The 43 uncovered mutants are primarily in `runner.py` worker-thread / subprocess execution paths that run outside main-thread `sys.settrace` attribution, and the 30 survivors include equivalent/boundary mutants (such as `3.0 * dur` timeout margins and `ast.copy_location`).

## 9. Architecture overview

```mermaid
flowchart LR
    A["CLI & Guards<br/>(__main__.py)"] --> B["Diff / File Scope<br/>(scope.py)"]
    B -->|"empty"| Z["Print 'No changed lines'<br/>Exit 0"]
    B -->|"files & lines"| C["Baseline & settrace Coverage<br/>(coverage.py)"]
    C -->|"invalid/fail"| E["Exit 2"]
    C --> D["AST Site Finder & Mutant Generator<br/>(mutate.py)"]
    D --> F["Isolated Temp-Copy Runner<br/>(runner.py, jobs=N)"]
    F --> G["Report & Score<br/>(__main__.py)"]
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for a stage-by-stage breakdown.

## 10. Limitations and safety

- **`unittest` only**: test discovery and execution use Python's `unittest` runner (`pytest` is not supported).
- **Equivalent mutants**: MutaSnap cannot automatically distinguish equivalent mutants from real test gaps.
- **Line-level AST mutations**: mutations are small syntactic edits and do not model multi-line or architectural bugs.
- **Untracked files**: `git diff` ignores untracked files; run `git add -N <file>` to include new files in differential mode.
- **Shared-state risks with parallel workers**: `--jobs N` gives each worker its own copy of the project directory, but tests that touch external databases, ports, or fixed `/tmp` paths can still interfere across workers.
- **`sys.settrace` and threads / subprocesses**: `sys.settrace` only traces the main thread of the current Python process during baseline coverage collection. Code executed only in spawned threads or in child `subprocess` calls will not be attributed to tests and may be reported as `uncovered`.
- **Generation scaling & report cap**: `make_mutant` re-parses and deep-copies the file's AST lazily per executed site, so `--max-mutants` skips generating unused mutants; however, mutating all sites in a very large file still scales quadratically with file size. The report lists at most 20 detail lines (survivors first, then uncovered).
- **Local execution (not a sandbox)**: target code and tests execute locally with your user permissions.
- **Environmental and external-state dependencies**: tests that depend on environment variables, network access, or paths outside the repository behave identically inside temporary copies.
- **Timeout interpretation**: a mutant exceeding `max(5.0, 3.0 * baseline_duration)` seconds is classified as `killed` (assuming an infinite loop or hang); very slow or noisy machines could cause false kills.
- **Nondeterministic tests**: flaky tests can cause inconsistent `killed` vs `survived` results across runs.

## 11. Troubleshooting

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for common errors (missing `git`, non-Git directories, failing baselines, import errors in temporary copies, untracked files, and timeouts) and their exact remedies.

## 12. Further documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — internal pipeline stages, inputs/outputs, and design decisions
- [MUTATION_OPERATORS.md](MUTATION_OPERATORS.md) — full operator reference, examples, and exclusions
- [COVERAGE_AND_SCORING.md](COVERAGE_AND_SCORING.md) — `sys.settrace` attribution, import-time handling, and score math
- [TESTING.md](TESTING.md) — verified Python versions, test inventory, and demo reproduction
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) — diagnostics and remedies for common failures
- [GLOSSARY.md](GLOSSARY.md) — plain-language definitions of mutation testing terms
- [AI_DISCLOSURE.md](AI_DISCLOSURE.md) — disclosure of AI tool usage
