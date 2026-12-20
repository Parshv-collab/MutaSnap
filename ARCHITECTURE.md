# MutaSnap Architecture

This document describes the actual internal architecture of MutaSnap across its production modules.

## 1. Repository structure

```text
mutasnap/
  __init__.py      # Package docstring
  __main__.py      # CLI parsing, pipeline orchestration, report formatting, exit codes
  scope.py         # Git diff hunk parsing and --all file walking
  mutate.py        # AST site enumeration, exclusions, fresh-tree mutation, compile check
  coverage.py      # In-process sys.settrace baseline execution and test attribution
  runner.py        # Isolated temporary project copies, subprocess execution, worker pool
tests/
  demo/            # Demo project (pricing.py, test_weak.py, test_strong.py)
  test_scope.py    # Diff scoping unit & git-repo tests
  test_mutate.py   # Operator, exclusion, and line-number tests
  test_coverage.py # Per-test vs import-time coverage and baseline-failure tests
  test_runner.py   # Integrity, timeout, and serial-vs-parallel parity tests
  test_cli.py      # End-to-end CLI, demo, exit-code, and bad-input tests
sprint_count.py    # Official competition counted-LOC checker (300 LOC limit)
```

## 2. Entry point and CLI lifecycle

**Module**: `mutasnap/__main__.py` (`_parse_args`, `main`)

- **Input**: `argv` (defaults to `sys.argv[1:]`) and current working directory (`os.getcwd()`).
- **Output**: stdout report (or `"No changed lines to mutate."`), stderr error message on failure, and process exit code (`0`, `1`, or `2`).
- **Responsibility**: Validates `--jobs >= 1`, `--max-mutants >= 1`, and `os.path.isdir(args.src)`; resolves scope; reads source files and enumerates `Site` records (returning `0` immediately if no mutable sites exist); runs baseline coverage; applies `--max-mutants` truncation before generating mutant source; invokes `run_mutants`; filters out any `None` (compile-dropped) results; prints the report; and enforces `--min-score`.
- **Failure cases**: Invalid flags trigger `argparse` exit `2`. Invalid `--jobs`/`--max-mutants` or `(RuntimeError, OSError, SyntaxError, ValueError)` from scoping, coverage, file reading, or AST parsing print one line to `stderr` and return `2`.

## 3. Git diff scoping

**Module**: `mutasnap/scope.py` (`changed_lines`, `all_source_lines`, `is_test_file`)

- **Input**: `root` directory, `base` ref (default `HEAD`), `src` directory (default `.`).
- **Output**: Dict `{rel_path: set_of_linenos}` in diff mode, or `{rel_path: None}` in `--all` mode (`None` means all lines in the file are in scope).
- **Responsibility**: Runs `git -C <root> diff -U0 --relative <base>` via `subprocess.run` (`--relative` keeps paths relative to `root` even when invoked from a subdirectory). Filters out non-`.py` files, test files (any path with a `test`/`tests` directory segment case-insensitively, or basename matching `test_*.py` / `*_test.py`), deleted files (files no longer on disk), and files outside `--src` when `--src != "."`.
- **Failure cases**: Missing `git` (`FileNotFoundError`) or non-zero `git diff` return code (not a Git repo, bad ref) raises `RuntimeError`, resulting in exit `2`.
- **Design decision**: `-U0` removes context lines so hunk headers directly encode changed line ranges without needing to inspect diff body lines.

## 4. Hunk parsing and changed-line tracking

**Module**: `mutasnap/scope.py` (`parse_diff`)

- **Input**: Raw unified diff text from `git diff -U0`.
- **Output**: `{rel_path: set_of_changed_linenos}`.
- **Responsibility**: Tracks `+++ b/<path>` headers (setting `cur = None` for `+++ /dev/null` or non-`b/` headers) and parses `@@ -a,b +c,d @@` lines. When `d` is omitted, count defaults to `1`. When `d == 0` (pure deletion), no lines are added.
- **Design decision**: Deleted lines cannot be mutated in the new file, so `count == 0` hunks are ignored.

## 5. AST parsing and mutation-site enumeration

**Module**: `mutasnap/mutate.py` (`find_sites`, `_site_specs`, `_skip_ids`, `_is_main_guard`)

- **Input**: Original file source `src` and `allowed_lines` (`set` of line numbers or `None`).
- **Output**: List of `Site(idx, kind, arg, lineno, orig)` namedtuples.
- **Responsibility**: Parses `src` with `ast.parse(src)`, collects node IDs to skip (`_skip_ids`), walks `ast.walk(tree)` with `enumerate`, filters to nodes whose `lineno` is in `allowed_lines` (when not `None`), and records candidate mutation specs from `_site_specs`.
- **Exclusions**:
  - `if __name__ == '__main__':` (or `'__main__' == __name__`) subtrees
  - Docstrings on `Module`, `ClassDef`, `FunctionDef`, `AsyncFunctionDef`
  - Type annotations (`annotation` and `returns` attributes)
  - String constants (no operator targets string literals)

## 6. Fresh-tree mutation strategy

**Module**: `mutasnap/mutate.py` (`make_mutant`, `_replace_node`)

- **Input**: Original source `src` and one `site` tuple `(idx, kind, arg, _, _)`.
- **Output**: `(mut_src, mut_seg)` or `None` if `compile()` fails.
- **Responsibility**: Parses `src` and takes `copy.deepcopy(...)`, locates `list(ast.walk(tree))[idx]`, mutates that single node (or replaces it in its parent via `_replace_node`), and unparses the tree with `ast.unparse(tree)`.
- **Design decision**: Mutating a fresh `deepcopy` per site guarantees that mutations never accumulate or leak across mutants.

## 7. Original line and source preservation

**Module**: `mutasnap/mutate.py` (`find_sites`)

- **Responsibility**: `find_sites` extracts `lineno` and `ast.get_source_segment(src, target)` from the **original** source before `ast.unparse` ever runs.
- **Design decision**: `ast.unparse` strips comments and blank lines and reformats code, which shifts line numbers. Recording `lineno` and `orig_seg` upfront ensures reports always point to the exact line in the user's file.

## 8. Mutation compilation checks

**Module**: `mutasnap/mutate.py` (`make_mutant`)

- **Responsibility**: Calls `compile(mut_src, "<mutant>", "exec")` on every unparsed mutant.
- **Failure cases**: If `SyntaxError` is raised, `make_mutant` returns `None`, and `__main__.py` skips it so invalid mutants are never counted or executed.

## 9. Test coverage collection

**Module**: `mutasnap/coverage.py` (`build_coverage`, `CovResult`)

- **Input**: `root` and `tests_dir`.
- **Output**: `(line_map, import_time, duration)`.
- **Responsibility**: Discovers tests via `unittest.TestLoader().discover(...)` and runs them once under `sys.settrace(trace)`. Returning `None` from `trace` when `co_filename` is outside `root` prevents tracing stdlib or site-packages.
- **Design decision**: Temporarily prepends `root` (and `tests_dir` when `tests_dir/__init__.py` is absent) to `sys.path`, then restores `sys.path` and evicts newly imported modules from `sys.modules` in `finally:`.

## 10. Per-test and import-time coverage

**Module**: `mutasnap/coverage.py` (`CovResult`, `trace`)

- **Responsibility**: `CovResult.startTest` sets `cur[0] = test.id()`, and `stopTest` resets `cur[0] = None`. Line events with `cur[0]` set are recorded in `line_map[(rel_path, lineno)]`; line events while `cur[0]` is `None` go into `import_time`.

## 11. Baseline validation

**Module**: `mutasnap/coverage.py` (`build_coverage`)

- **Failure cases**: Raises `RuntimeError` if `tests_dir` does not exist, `suite.countTestCases() == 0` ("No tests found."), or `not res.wasSuccessful()` ("Baseline test suite failed."). All exit `2` in `__main__.py`.

## 12. Temporary copy management

**Module**: `mutasnap/runner.py` (`run_mutants`, `_run_one`)

- **Input**: `root`, `tests_dir`, `items` (`(rel, Site, tests)`), `originals`, `timeout`, `jobs`.
- **Output**: List of `(status, mut_seg)` tuples (`"killed"`, `"survived"`, `"uncovered"`, or `None` if `compile()` failed), aligned with `items`.
- **Responsibility**: Creates `tempfile.TemporaryDirectory()` and copies `root` into `n = max(1, min(jobs, len(items)))` worker subdirectories (`w0..w{n-1}`), ignoring `.git`, `__pycache__`, `.venv`, `venv`, and `.mutasnap`. Each worker calls `make_mutant(orig_text, site)` lazily inside `_run_one` so `--max-mutants` truncation avoids generating unused mutants and full mutant sources are never accumulated in memory.
- **Design decision**: Each `_run_one` call writes `mut_src` to the worker copy, runs `python -B -m unittest ...` (`-B` disables `.pyc` bytecode caching so rapid overwrites within 1 second never reuse stale bytecode), and restores `orig_text` in `finally:`. The original repository is never modified.

## 13. Test selection

**Module**: `mutasnap/__main__.py` (`main`) and `mutasnap/runner.py` (`_run_one`)

- **Responsibility**: For each mutant at `(rel, lineno)`:
  - If `(rel, lineno)` is in `line_map`, run only those covering test IDs (`python -B -m unittest <id1> <id2> ...`).
  - Else if `(rel, lineno)` is in `import_time`, run the full suite (`python -B -m unittest discover -s <tests_dir> -t <top>`, where `<top>` is `.` when `tests_dir/__init__.py` exists, or `tests_dir` otherwise).
  - Else (`[]`), do not spawn a subprocess and return `"uncovered"`.

## 14. Timeout handling

**Module**: `mutasnap/__main__.py` and `mutasnap/runner.py` (`_run_one`)

- **Responsibility**: `timeout = max(5.0, 3.0 * dur)` is passed to `subprocess.run(..., timeout=timeout)`. `subprocess.TimeoutExpired` is caught and classified as `"killed"`.

## 15. Worker scheduling and parallel execution

**Module**: `mutasnap/runner.py` (`run_mutants`)

- **Responsibility**: Places the `n` worker directory paths into a `queue.Queue()`. `ThreadPoolExecutor(max_workers=n)` runs `pool.map(task, mutants)`, where each `task` checks out one worker directory, executes `_run_one`, and returns the directory to the queue in `finally:`.
- **Design decision**: Because `subprocess.run` releases the GIL while waiting on child processes, `ThreadPoolExecutor` achieves multi-core parallelism without pickling issues, and `pool.map` preserves deterministic result ordering matching serial mode.

## 16. Result classification

**Module**: `mutasnap/runner.py` (`_run_one`)

- Subprocess exit `0` -> `"survived"`
- Subprocess exit non-zero -> `"killed"`
- `subprocess.TimeoutExpired` -> `"killed"`
- No covering tests and not import-time -> `"uncovered"`

## 17. Score calculation

**Module**: `mutasnap/__main__.py` (`_format_report`)

- **Formula**: `score = (100.0 * killed / total) if total else 100.0`, where `total = len(statuses) = killed + survived + uncovered`.
- **Output**: Header line, score line (`{score:.0f}%`), up to 20 detail lines (survivors first, then uncovered), optional truncation note, and equivalent-mutant note when survivors exist.

## 18. Exit-code decisions

**Module**: `mutasnap/__main__.py` (`main`)

- `0`: Normal completion (or empty scope / 0 valid mutants) with `min_score is None or score >= min_score`.
- `1`: `min_score is not None and score < min_score`.
- `2`: Usage error, invalid `--jobs`/`--max-mutants`, missing `git`, invalid Git repo/ref, missing `--tests`, 0 tests, or failing baseline suite.
