# MutaSnap

**Your tests pass. But would they catch the bug?**

> *Don't just test your code. Test your tests.*

[![CI](https://github.com/Parshv-collab/MutaSnap/actions/workflows/ci.yml/badge.svg)](https://github.com/Parshv-collab/MutaSnap/actions/workflows/ci.yml)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
![Stdlib Only](https://img.shields.io/badge/dependencies-stdlib--only-brightgreen)
![Production LOC](https://img.shields.io/badge/production%20LOC-300%20%2F%20300-informational)
![Unit Tests](https://img.shields.io/badge/unit%20tests-40%20passing-success)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

MutaSnap is a **differential mutation testing** tool for Python `unittest` projects, built entirely on the Python standard library in **300 counted lines of production code** for the Code Olympics Winter Championship 2026 (Sprint lane).

In seconds, MutaSnap shows which of the lines you just changed no test would notice—and the exact change that slipped through.

---

## Launch Video

[![Watch MutaSnap Launch Video](video/MutaSnap-Launch-thumb.png)](video/MutaSnap-Launch.mp4)

*Click the preview above to watch [`video/MutaSnap-Launch.mp4`](video/MutaSnap-Launch.mp4) (4m 41s, 12.1 MB MP4).*

---

## Why MutaSnap?

A green test suite and 100% line coverage can still hide weak assertions:

| Check | What it proves | What it misses |
|---|---|---|
| **Passing tests** | Your code ran without failing on your test inputs | Whether assertions actually verify the new behavior |
| **Line coverage** | Python executed a line during the test run | Whether any test checked the line's output or side effects |
| **Mutation testing** | Tests fail when a small bug (**mutant**) is injected | Can be slow across large codebases |
| **MutaSnap (differential)** | Tests notice small bugs injected **only on your `git diff` lines** | Focused on `unittest` + single-node AST edits |

*Prior art:* Diff-scoped mutation testing is an established technique (documented by Google, with incremental modes in Stryker and PIT). Python tools such as `mutmut` and `cosmic-ray` target full-suite runs with external dependencies. MutaSnap combines a zero-dependency standard-library runtime, `git diff` scoping, per-test `sys.settrace` selection, and separate reporting for assertion failures vs. runtime crashes.

---

## How MutaSnap Works

```mermaid
flowchart LR
    A["1. Scope<br/>(git diff or --all)"] --> B["2. Baseline + Trace<br/>(sys.settrace & threading.settrace)"]
    B --> C["3. Mutate AST<br/>(1 change per site + compile)"]
    C --> D["4. Run Covering Tests<br/>(isolated temp copies + control run)"]
    D --> E["5. Report & Gate<br/>(combined + assertion-only score)"]
```

1. **Scope**: Reads `git diff -U0 --relative <base>` (default `HEAD`) to find modified lines in non-test `.py` files, or scans all eligible files under `--src` with `--all`.
2. **Trace**: Runs your `unittest` suite once while `sys.settrace` and `threading.settrace` record which test IDs execute each `(file, line)`. Lines executed at import time are tracked separately and trigger a full-suite run (`[tests: all]`).
3. **Mutate**: Parses a fresh `ast` per site, applies one small change (e.g., `>=` → `>`, `+` → `-`, `True` → `False`, `return expr` → `return None`), and drops any mutant that fails `compile()`.
4. **Isolate & Run**: Copies the project into temporary worker directories (your original files are never modified), runs an unmutated **control run** to verify the copy is healthy, and runs only the tests covering each mutant's line.
5. **Report**: Summarizes kills, crashes, survivors, and uncovered lines, and exits `1` if `--min-score` is not met.

---

## Understanding the Report

```text
MutaSnap: 1 files, 3 mutants, 1 workers
Score: 33.3% (33.3% assertion-only)
Breakdown: 1 assert, 0 crash, 0 timeout, 2 survived, 0 uncovered

Survived (covered, but no test noticed; some may be equivalent):
  src/workflow_tracker/rules.py:39  delta <= 3  ->  delta < 3  [tests: 2 (test_report.TestReport.test_summary_and_format_board_text, test_rules.TestRules.test_compute_urgency_score)]
  src/workflow_tracker/rules.py:39  3  ->  4  [tests: 2 (test_report.TestReport.test_summary_and_format_board_text, test_rules.TestRules.test_compute_urgency_score)]
```

### Statuses and Dual Scoring

| Status | Meaning | Why it matters |
|---|---|---|
| **Killed (`assert`)** | Covering test exited non-zero with `AssertionError` in `stderr` | Strongest signal: a test actively asserted the behavior |
| **Crashed (`crash`)** | Covering test exited non-zero without `AssertionError` | Code broke at runtime (e.g., `NameError`), not via an assertion |
| **Timeout (`timeout`)** | Covering test exceeded `max(5.0, 3.0 * baseline_duration)`s | Terminated by timeout limit (not caught by an assertion) |
| **Survived** | Covering tests ran the line and **all passed** | Points to a missing assertion (or an equivalent mutant) |
| **Uncovered** | No test executed this line during baseline coverage | Skipped; indicates missing test coverage |

- **Combined score** = `round(100.0 * (assert + crash + timeout) / total, 1)` (used by `--min-score`; includes timeouts because the mutant did not pass)
- **Assertion-only score** = `round(100.0 * assert / total, 1)` (excludes both crashes and timeouts so neither masks weak assertions)

*Recommended `--min-score` workflow:* Because `--min-score` gates on the combined score, inspect the `assertion-only` percentage alongside it (and add `# pragma: no mutate` on noisy equivalent lines like logging calls) so runtime crashes do not mask weak assertions.

---

## Installation & Quick Start

**Requirements:** Python **3.9+** (standard library only), `git` (for diff mode; `--all` works without `git`), and a `unittest` test suite.

### Install

```bash
git clone https://github.com/Parshv-collab/MutaSnap.git
cd MutaSnap
pip install -e .
mutasnap --help
```

Or run directly without installing:

```bash
PYTHONPATH=/path/to/MutaSnap python3 -m mutasnap --help
```

### Common Workflows

```bash
# 1. Verify your baseline tests pass
python3 -m unittest discover -s tests

# 2. Mutate only uncommitted changes (git diff against HEAD)
mutasnap

# 3. Mutate changes on your branch relative to main
mutasnap --base $(git merge-base main HEAD)

# 4. Target a src/ layout with 4 parallel workers
mutasnap --src src --jobs 4

# 5. Mutate all non-test Python files and enforce a CI score gate
mutasnap --all --jobs 4 --min-score 75
```

*(Note: `git diff` ignores untracked files; run `git add -N <file>` to include brand-new files in diff mode.)*

---

## CLI Options & Exit Codes

```text
python3 -m mutasnap [--src DIR] [--tests DIR] [--base REF] [--all]
                    [--jobs N] [--min-score PCT] [--max-mutants N]
```

| Option | Default | Description |
|---|---|---|
| `--src DIR` | `.` | Restricts scope to `DIR` and prepends it to `sys.path`/`PYTHONPATH` (for `src/` layouts) |
| `--tests DIR` | `tests` | Directory passed to `unittest` discovery |
| `--base REF` | `HEAD` | Git ref passed to `git diff -U0 --relative <base>` (leading `-` rejected) |
| `--all` | `False` | Mutate all non-test `.py` files under `--src` instead of only `git diff` lines |
| `--jobs N` | `1` | Number of parallel worker threads (each gets its own temporary project copy) |
| `--min-score PCT` | `None` | Float in `[0, 100]`; exit `1` if the combined mutation score is strictly below `PCT` (`nan` or out-of-range exits `2`) |
| `--max-mutants N` | `None` | Evenly stride-sample at most `N` sites across scoped files |

**Exit codes:** `0` OK (or no mutable lines in scope) · `1` score below `--min-score` · `2` invalid arguments, missing/failing baseline, failed control run, or source `SyntaxError`/`UnicodeDecodeError`.

---

## In-Repo Validation Projects

MutaSnap is validated against two standalone, author-written Python projects under [`tests/real_world/`](tests/real_world/) (in addition to its own 40-test suite). These runs measure the test suites of those target projects—they demonstrate MutaSnap's reporting behavior, not MutaSnap's own correctness (which is verified by the 40 unit tests).

### 1. Single-File Project: [`tests/real_world/order_ledger/`](tests/real_world/order_ledger/)
A 130-LOC order and inventory ledger (`order_ledger.py`, 6 `unittest` tests) that checks stock during confirmation and decrements it then, with customer tiers, promo codes, shipping thresholds, tax, cancellations, and two intentionally untested reporting methods.

| Scenario | Time | Mutants | Combined Score | Assertion-Only | Breakdown (`assert / crash / timeout / survived / uncovered`) |
|---|---|---|---|---|---|
| Full file (`--all --jobs 4`) | ~3.7s | 132 | **72.0%** | **33.3%** | `44 / 51 / 0 / 30 / 7` |
| 2-line diff (covered + uncovered, `--jobs 2`) | **0.48s** | 7 | **14.3%** | **14.3%** | `1 / 0 / 0 / 2 / 4` |
| Boundary diff: **before** adding boundary test | <1s | 4 | **75.0%** | **75.0%** | `3 / 0 / 0 / 1 / 0` |
| Boundary diff: **after** adding boundary test | <1s | 4 | **100.0%** | **100.0%** | `4 / 0 / 0 / 0 / 0` |

**Weak-to-strong demonstration (75.0% → 100.0%):** Changing the gold-tier discount threshold to `subtotal >= 40.0` left one surviving mutant (`subtotal >= 40.0 -> subtotal > 40.0`) because existing tests never hit `subtotal == 40.0`. Adding a single boundary test for `40.0` raised both the combined and assertion-only scores from **75.0%** to **100.0%**.

### 2. Multi-File `src/` Project: [`tests/real_world/workflow_tracker/`](tests/real_world/workflow_tracker/)
A 202-LOC task-board application across 6 modules (`src/workflow_tracker/{__init__.py, models.py, utils.py, rules.py, service.py, report.py}`, 10 `unittest` tests).

| Scenario | Time | Mutants | Combined Score | Assertion-Only | Breakdown (`assert / crash / timeout / survived / uncovered`) |
|---|---|---|---|---|---|
| Full project (`--all --src src --jobs 4`) | ~3.8s | 166 | **78.9%** | **48.2%** | `80 / 51 / 0 / 23 / 12` |
| Single-module diff (`rules.py`) | **0.52s** | 3 | **33.3%** | **33.3%** | `1 / 0 / 0 / 2 / 0` |
| Multi-module diff (4 files, `--jobs 2`) | <1s | 16 | **43.8%** | **37.5%** | `6 / 1 / 0 / 3 / 6` |

The 4-file diff (`__init__.py`, `utils.py`, `service.py`, `report.py`) verifies import-time `[tests: all]` attribution alongside per-test selection and `uncovered` reporting in one run.

### 3. External Third-Party Run: `bottlepy/bottle`
On a shallow clone of [`bottlepy/bottle`](https://github.com/bottlepy/bottle) (commit `4bf4816`, `bottle.py`, 1-line edit at line 1822: `len(name) + len(value) > 3800:` → `4000:`), running on Linux x86_64 (Python 3.14.4) completed in **4.30s**:

```bash
git clone --depth 1 https://github.com/bottlepy/bottle.git /tmp/bottle
# edit bottle.py line 1822: > 3800: -> > 4000:
PYTHONPATH=/path/to/MutaSnap python3 -m mutasnap --tests test --jobs 2
```

```text
MutaSnap: 1 files, 4 mutants, 2 workers
Score: 50.0% (25.0% assertion-only)
Breakdown: 1 assert, 1 crash, 0 timeout, 2 survived, 0 uncovered
```

### 4. Self-Dogfooding (`mutasnap/`)
Running `python3 -m mutasnap --all --src mutasnap --jobs 4` produced `6 files, 418 mutants` → **80.4%** combined (**39.7%** assertion-only): `166 assert, 170 crash, 0 timeout, 59 survived, 23 uncovered`.

*(Timings above were measured on Linux x86_64 with Python 3.14.4; larger suites will scale with baseline test duration.)*

---

## Engineering Credibility & Verification

- **Production LOC budget:** `python3 sprint_count.py` → **300 / 300** counted lines (`0` lines over 120 characters).
- **Zero external dependencies:** Python standard library only (`ast`, `unittest`, `sys.settrace`, `threading.settrace`, `subprocess`, `concurrent.futures`).
- **Verified locally:** `python3 -m unittest discover -s tests -v` passes **40 / 40** tests on **Python 3.14.4** and **Python 3.11.17**. CI in [`.github/workflows/ci.yml`](.github/workflows/ci.yml) targets Python `3.10`–`3.14` across Ubuntu, Windows, and macOS, plus Python `3.9` on Ubuntu, including a `pip install -e .` packaging smoke test.
- **AI transparency:** Development and review assistance is documented in [AI_DISCLOSURE.md](AI_DISCLOSURE.md).

---

## Limitations & Safety

- **NOT a sandbox:** Mutants run locally with your user permissions. Only run MutaSnap on trusted codebases.
- **`unittest` only:** `pytest` is not supported.
- **Equivalent mutants:** MutaSnap cannot automatically separate equivalent mutants from real test gaps; add `# pragma: no mutate` on a line to suppress noisy mutants (such as logging calls).
- **Subprocesses are not traced:** `sys.settrace` and `threading.settrace` trace threads in the current Python process, not child `subprocess` calls.
- **Multi-line constant folding:** CPython compiles multi-line constant tuples/lists onto the first line, so inner constant lines can appear as `uncovered`.
- **Shared external state:** `--jobs N` isolates files per worker directory, not external databases, ports, or fixed `/tmp` paths.
- **Order-dependent tests (subset runs):** Mutant runs execute only the covering test IDs (`-f <ids>`), whereas the control run executes the full suite (`ALL`). Tests that rely on side effects from earlier tests can fail when run in isolation and register as `crashed`.
- **Timeouts & scaling:** Timeouts (`max(5.0, 3.0 * baseline_duration)`) are classified as `timeout` (counted in the combined detection score, **not** assertion-only) and terminate the direct child process (not detached grandchildren). Detail output is capped at 20 lines (if 20+ survivors exist, the `Uncovered` detail list is omitted while its count remains in `Breakdown`); use `--max-mutants` on large `--all` runs.

---

## Documentation

- [TESTING.md](TESTING.md) — reproducing the 40 unit tests and `tests/real_world/` runs
- [ARCHITECTURE.md](ARCHITECTURE.md) — stage-by-stage technical architecture
- [EXPLAINING_THE_CODE.md](EXPLAINING_THE_CODE.md) — line-by-line engineering walkthrough
- [MUTATION_OPERATORS.md](MUTATION_OPERATORS.md) — operator reference and exclusions
- [COVERAGE_AND_SCORING.md](COVERAGE_AND_SCORING.md) — tracing, test selection, and score math
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) — common errors and fixes
- [GLOSSARY.md](GLOSSARY.md) — plain-language definitions
- [AI_DISCLOSURE.md](AI_DISCLOSURE.md) — disclosure of AI assistance

---

## License

MutaSnap is released under the [MIT License](LICENSE) (`Copyright (c) 2026 Parshv Chandaria`).
