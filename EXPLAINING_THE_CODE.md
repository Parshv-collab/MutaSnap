# Explaining the Code (Line-by-Line Walkthrough)

This guide explains every non-obvious engineering decision in `mutasnap/` so any contributor or reviewer can explain every line on the spot.

## 1. `mutasnap/coverage.py`
- **`if fn.startswith("<") or not (afn := os.path.realpath(fn)).startswith(root + os.sep): return None`**
  - `fn.startswith("<")` ignores synthetic code objects (`<string>` from `eval`/`exec`) whose `realpath` would otherwise resolve inside `root`.
  - Returning `None` from a `sys.settrace` `"call"` handler tells CPython not to send `"line"` events for that frame, skipping stdlib and third-party overhead.
- **`(line_map.setdefault(key, set()) if (t := frame.f_code.co_flags & 1 and cur[0]) else imp).add(t or key)`**
  - `co_flags & 1` (`CO_OPTIMIZED`) is set only for function/method code objects, not module-level or class-body code. This guarantees lazy imports inside a test still record module-level lines in `imp` (`"ALL"`) rather than attributing them only to the first importing test.
- **`cur[0] = None if "<" in test.id() else test.id()`**
  - Dynamically created test classes (e.g. `make.<locals>.T.test_x`) have `<locals>` in `test.id()` and cannot be addressed on the `unittest` CLI. Sending their lines to `imp` triggers a safe `"ALL"` run instead of a false crash-kill.
- **`CovResult` omitting `super().startTest()` / `stopTest()`**
  - `TestResult.startTest` only increments `self.testsRun`, and `stopTest` is a no-op; omitting them saves 2 counted lines because `build_coverage` only checks `suite.countTestCases()` and `res.wasSuccessful()`.
- **`sys.settrace(trace)` + `threading.settrace(trace)` and independent `finally:` restoration**
  - Traces both the main thread and any `threading.Thread` spawned during tests.
  - Captures `old_trace = sys.gettrace()` and `old_thread = getattr(threading, "gettrace", lambda: threading._trace_hook)()` independently (with the `_trace_hook` fallback for Python 3.9, which lacks `threading.gettrace()`), and restores each to its own hook in `finally:`.

## 2. `mutasnap/mutate.py`
- **`Site = namedtuple("Site", "idx kind arg lineno orig")`**
  - Records the `ast.walk(tree)` index, mutation `kind` (`"cmp"`, `"op"`, `"del_not"`, `"neg_test"`, `"bool"`, `"int"`, `"ret_none"`, `"del_stmt"`), operator index `arg` (for chained comparisons), original `lineno`, and original `ast.get_source_segment` before `ast.unparse` reformats the file.
- **`_skip_ids(tree)`**
  - Walks the AST once to collect `id(node)` for subtrees that must never be mutated: `if __name__ == '__main__':` guards, docstrings (`ast.get_docstring(..., clean=False)`), and type annotations (`annotation` / `returns`).
- **`_replace_node(root, target, replacement)`**
  - Replaces a statement or `not` node inside its parent's field or body list while copying source location via `ast.copy_location`, because `ast.Pass()` or `node.operand` cannot be mutated in-place on `Assign`/`UnaryOp`.
- **`make_mutant(src, site)`**
  - Calls `ast.parse(src)` freshly per site so mutations never leak across mutants, applies `site.kind`, unparses with `ast.unparse`, and validates with `compile(..., "exec")`.

## 3. `mutasnap/__main__.py`
- **`args.src, args.tests = os.path.relpath(args.src, root), os.path.relpath(args.tests, root)`**
  - Normalizes absolute `--src` and `--tests` paths to relative paths and rejects `..` traversal outside `root` with exit `2`, so `runner.py` always resolves inside `work_dir` and never touches files outside the temporary copy.
- **Stride sampling (`--max-mutants`)**: `step = len(raw_sites) / args.max_mutants` picks evenly spaced indices across all scoped files instead of slicing only the first file.
- **`"ALL"` sentinel**: `"ALL" if (r, s.lineno) in imp else line_map.get((r, s.lineno), [])` marks lines that ran at import time so they trigger a full-suite run (since module import precedes every test).
- **`Result` namedtuple & single rounding (`round(..., 1)`)**: `Result(r, s.lineno, s.orig, seg, t, st)` avoids positional tuple indexing, and `score` is rounded once in `_format_report` so the displayed score and `--min-score` gate always agree.

## 4. `mutasnap/runner.py`
- **`-B` flag**: `python -B -m unittest ...` disables `.pyc` bytecode caching so rapid overwrites to the same `.py` file within 1 second never execute stale `.pyc` bytecode.
- **`-f` failfast & `len(tests) > 300` cap**: `-f` stops a mutant's run on the first failure; if more than 300 test IDs cover a line, MutaSnap falls back to `discover -f` to avoid OS command-line length limits (e.g. 32 KB on Windows).
- **Control run with `Error`-line extraction**: Before mutating, `_run_one` runs once on the unmutated copy (`site=None`, `tests="ALL"`). On failure, it scans `stderr` in reverse for the last line containing `"Error"` (falling back to the last line) so the root cause (`FileNotFoundError`, `ModuleNotFoundError`, etc.) is surfaced immediately.
- **Preserved `PYTHONPATH` & all-uncovered fast path**: Worker subprocesses prepend `(., tests_dir, src)` to any existing `PYTHONPATH` rather than overwriting it; if all mutants are `uncovered`, `run_mutants` skips `shutil.copytree` and the control run altogether.

## 5. `mutasnap/scope.py`
- **`git -c ... diff -U0 --relative <base>` with `base.startswith("-")` guard and `encoding="utf-8", errors="replace"`**: Forces `color.diff=never`, `diff.noprefix=false`, `diff.mnemonicPrefix=false`, and `core.quotePath=false`, rejects `base` values starting with `-` to prevent flag injection, and decodes stdout as UTF-8 across Linux, macOS, and Windows.
