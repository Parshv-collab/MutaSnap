# Explaining the Code (Line-by-Line Walkthrough)

This guide explains the non-obvious engineering choices in `mutasnap/` so any contributor or reviewer can explain every line on the spot.

## 1. `mutasnap/coverage.py`
- **`if fn.startswith("<") or not (afn := os.path.abspath(fn)).startswith(root + os.sep): return None`**
  - `fn.startswith("<")` ignores synthetic code objects (`<string>` from `eval`/`exec`) whose `abspath` would otherwise resolve inside `root`.
  - Returning `None` from a `sys.settrace` `"call"` handler tells CPython not to send `"line"` events for that frame, skipping stdlib and third-party overhead.
- **`(line_map.setdefault(key, set()) if cur[0] else import_time).add(cur[0] or key)`**
  - When a `unittest` case is running (`cur[0]` is its test ID), the line is added to `line_map[key]`.
  - When `cur[0]` is `None` (module import time), the line is added to `import_time` instead.
- **`sys.settrace(trace)` + `threading.settrace(trace)` and `finally:` restoration**
  - Traces both the main thread and any `threading.Thread` spawned during tests.
  - `finally:` clears `threading.settrace(None)` and restores `sys.settrace(old_trace)` so nested runs (like MutaSnap testing itself) do not blind an outer tracer.

## 2. `mutasnap/__main__.py`
- **Stride sampling (`--max-mutants`)**: `step = len(raw_sites) / args.max_mutants` picks evenly spaced indices across all scoped files instead of slicing only the first file.
- **`"ALL"` sentinel**: `"ALL" if (r, s.lineno) in imp else line_map.get((r, s.lineno), [])` marks lines that ran at import time so they trigger a full-suite run (since module import precedes every test).
- **`Result` namedtuple**: `Result(r, s.lineno, s.orig, seg, t, st)` keeps report formatting and sorting readable without positional tuple indexing.
- **Single rounding (`round(..., 1)`)**: `score` is rounded once in `_format_report` and returned to `main()` so the displayed score and `--min-score` gate always agree.

## 3. `mutasnap/runner.py`
- **`-B` flag**: `python -B -m unittest ...` disables `.pyc` bytecode caching so rapid overwrites to the same `.py` file within 1 second never execute stale `.pyc` bytecode.
- **`-f` failfast & `len(tests) > 300` cap**: `-f` stops a mutant's run on the first failure; if more than 300 test IDs cover a line, MutaSnap falls back to `discover -f` to avoid OS command-line length limits (e.g. 32 KB on Windows).
- **Control run**: Before mutating, `_run_one` runs once on the unmutated copy (`site=None`, `tests="ALL"`). Any non-zero exit or timeout raises `RuntimeError` with the last line of `stderr`, preventing broken temp-copy imports from masquerading as 100% kills.
- **Root-anchored `ROOT_SKIP`**: `env`, `build`, and `dist` are only skipped at the project root (`path == root_abs`), so nested package directories like `pkg/build/` are preserved.

## 4. `mutasnap/scope.py`
- **`git -c ... diff -U0 --relative`**: Forces `color.diff=never`, `diff.noprefix=false`, `diff.mnemonicPrefix=false`, and `core.quotePath=false`, with `encoding="utf-8", errors="replace"`, so user Git config, subdirectories, and non-ASCII filenames (`café.py`) work consistently across Linux, macOS, and Windows.
