# MutaSnap Architecture

This document describes the internal architecture of MutaSnap across its production modules (`300 / 300` counted LOC).

## 1. Repository structure

```text
mutasnap/
  __init__.py      # Package docstring
  __main__.py      # CLI parsing, pipeline orchestration, report formatting, exit codes
  scope.py         # Git diff hunk parsing, test-file filtering, --all file walking
  mutate.py        # Site namedtuple, AST site enumeration, exclusions, make_mutant + compile()
  coverage.py      # In-process sys.settrace baseline execution, src/ pathing, tracer restoration
  runner.py        # Isolated temp copies, control run, lazy worker pool, assert-vs-crash split
tests/
  demo/            # Small unit-test fixture (pricing.py, test_weak.py, test_strong.py)
  real_world/      # Substantial validation projects (order_ledger/, workflow_tracker/)
  test_scope.py    # Diff scoping, subdirectory --relative, non-ASCII, git-config tests
  test_mutate.py   # Operator, exclusion, and line-number tests
  test_coverage.py # Per-test vs import-time coverage and baseline-failure tests
  test_runner.py   # Control run, tree-integrity, timeout, and serial-vs-parallel parity tests
  test_inprocess.py# In-process _parse_args, _format_report, main(), and tracer-restore tests
  test_cli.py      # End-to-end CLI, src/ layout, package tests, exit-code, and bad-input tests
pyproject.toml     # Console-script entry point (mutasnap = mutasnap.__main__:main)
sprint_count.py    # Official competition counted-LOC checker (300 LOC limit)
```

## 2. Entry point and CLI lifecycle (`mutasnap/__main__.py`)

- **Input**: `argv` (defaults to `sys.argv[1:]`) and `os.getcwd()`.
- **Output**: `stdout` report (or `"No changed lines to mutate."`), `stderr` error on failure, and exit code (`0`, `1`, or `2`).
- **Responsibility**: Validates `--jobs >= 1`, `--max-mutants >= 1`, `--min-score` finite in `[0, 100]`, and `os.path.isdir(args.src)`; resolves scope; reads files and enumerates `Site` objects (exiting `0` early if `raw_sites` is empty); runs baseline coverage; stride-samples `raw_sites` when `--max-mutants` truncates; invokes `run_mutants` inside `try:`; builds `Result` records; formats the sorted report; and enforces `--min-score`.
- **Failure cases**: Invalid flags (`argparse`), invalid `--jobs`/`--max-mutants`/`--min-score`/nonexistent `--src`, or `(RuntimeError, OSError, SyntaxError, ValueError)` anywhere in the pipeline print `Error: ...` to `stderr` and return `2`.

## 3. Git diff scoping (`mutasnap/scope.py`)

- **Input**: `root`, `base` (default `HEAD`), `src` (default `.`).
- **Output**: `{rel_path: set_of_linenos}` in diff mode, or `{rel_path: None}` in `--all` mode.
- **Responsibility**: Runs `git -C <root> -c color.diff=never -c diff.noprefix=false -c diff.mnemonicPrefix=false -c core.quotePath=false diff -U0 --relative <base>` (rejecting `base` values starting with `-`). Excludes non-`.py` files, test files (`test`/`tests` directory segments, `test*.py`, `*_test.py`, `conftest.py`), deleted files, files outside `--src`, and paths under `SKIP_DIRS` (`.git`, `__pycache__`, `.venv`, `venv`, `.tox`, `.mypy_cache`, `.pytest_cache`, `node_modules`, `.eggs`, `.mutasnap`) or `ROOT_SKIP` (`env`, `build`, `dist` at project root) in both diff mode and `--all` mode.
- **Failure cases**: Missing `git` (`OSError`) or non-zero `git diff` exit raises `RuntimeError` / `OSError` -> exit `2`.

## 4. Hunk parsing (`mutasnap/scope.py`)

- **Responsibility**: `parse_diff` tracks `+++ b/<path>` headers (`cur = None` for `+++ /dev/null`) and parses `@@ -a,b +c,d @@` hunks, ignoring `count == 0` deletions.

## 5. AST site enumeration & fresh-tree mutation (`mutasnap/mutate.py`)

- **Responsibility**:
  - `find_sites(src, lines=None, name="<unknown>")` parses `src` with `ast.parse(src, name)`, builds `_skip_ids(tree)` (excluding `__main__` guards, docstrings, and type annotations), skips lines containing `# pragma: no mutate` (using `src.split("\n")`), matches spans (`tgt.lineno`..`tgt.end_lineno`, using `node.test` for `neg_test` so body edits do not trigger condition mutations), and emits `Site(idx, kind, arg, lineno, orig)` namedtuples using original line numbers and `ast.get_source_segment` before any `ast.unparse` reformatting.
  - `make_mutant(src, site)` parses a fresh `ast.parse(src)` per site, mutates the node at `site.idx` (or replaces it via `_replace_node`), unparses with `ast.unparse(tree)`, and validates with `compile(mut_src, "<mutant>", "exec")` (returning `None` on `SyntaxError` or `ValueError`).

## 6. Coverage collection & baseline validation (`mutasnap/coverage.py`)

- **Input**: `root`, `tests_dir`, `src`.
- **Output**: `(line_map, import_time, duration)`.
- **Responsibility**: Prepends `root`, `os.path.join(root, src)` (if `src != "."`), and `tests_dir` (if `tests_dir/__init__.py` is absent) to `sys.path`; saves `old_trace = sys.gettrace()` and `old_thread` independently; caches `os.path.realpath` via `functools.lru_cache(None)` in `trace`; runs `unittest.TestLoader().discover(...)` under `sys.settrace(trace)` and `threading.settrace(trace)` using `CovResult` (`startTest`/`stopTest`); in `finally:`, independently restores `threading.settrace(old_thread)` and `sys.settrace(old_trace)`, restores `sys.path`, and pops newly imported modules (`set(sys.modules) - old_mods`, leaving pre-existing modules intact).
- **Failure cases**: Missing `tests_dir`, 0 tests discovered, or failing baseline raises `RuntimeError` (including the last error/failure line or `"unexpected success"`) -> exit `2`.

## 7. Control run, lazy runner & parallel workers (`mutasnap/runner.py`)

- **Input**: `root`, `tests_dir`, `items` (`(rel, Site, tests)`), `originals`, `timeout`, `jobs`, `src`.
- **Output**: List of `(status, mut_seg)` tuples (`"killed"`, `"crashed"`, `"timeout"`, `"survived"`, `"uncovered"`, or `None` if dropped).
- **Control run**: Before mutating, runs `_run_one` once on the unmutated copy (`site=None`, `tests="ALL"`). If it does not return `"survived"`, raises `RuntimeError(f"Control run failed in temporary copy: {info}")` -> exit `2`.
- **Lazy execution & isolation**: Creates `n = max(1, min(jobs, len(items)))` temporary copies via `shutil.copytree(..., ignore=ignore)` in `tempfile.TemporaryDirectory()`, queued via `queue.Queue()` and driven by `ThreadPoolExecutor(max_workers=n)`. Each `_run_one` generates the mutant lazily via `make_mutant`, writes it to the worker copy, runs `python -B -m unittest` with `-f` (failfast) and `PYTHONPATH` including `.`, `tests_dir`, and `src` (falling back to `discover -f -s ... -t ...` when `tests == "ALL"` or `len(tests) > 300`), classifies `AssertionError` vs crash-only (`"killed"` vs `"crashed"`) or timeout (`"timeout"`), and restores `orig_text` in `finally:`.

## 8. Test selection, scoring & exit codes (`mutasnap/__main__.py`)

- **Test selection**: `"ALL" if (r, s.lineno) in imp else line_map.get((r, s.lineno), [])` — any line executed at import time runs the full suite; otherwise only covering tests run (or `"uncovered"` if empty).
- **Score**: `round(100.0 * (killed + crashed + tout) / total, 1) if total else 0.0`, formatted as `{score:.1f}%` alongside `assertion-only` (`round(100.0 * killed / total, 1)`, which excludes both crashes and timeouts).
- **Exit codes**: `0` OK / empty scope; `1` `score < --min-score`; `2` usage/validation/pipeline error.
