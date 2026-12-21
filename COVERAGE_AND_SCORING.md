# Coverage and Scoring Model

## 1. `sys.settrace` observation & attribution (`mutasnap/coverage.py`)

During baseline execution, MutaSnap installs trace hooks via `sys.settrace(trace)` and `threading.settrace(trace)` (saving outer hooks independently and restoring them in `finally:`):

- Synthetic frames (`fn.startswith("<")`) and frames whose `os.path.realpath(fn)` is outside `root` return `None`, skipping line-by-line tracing in the Python standard library and third-party packages.
- `CovResult` (a `unittest.TestResult` subclass) sets `cur[0] = None if "<" in test.id() else test.id()` in `startTest` and resets `cur[0] = None` in `stopTest`.
- `"line"` events in function/method code (`co_flags & 1`, `CO_OPTIMIZED`) while `cur[0]` is set are recorded in `line_map[(rel_path, lineno)]`; module/class-body lines and `<locals>` test IDs go into `import_time`.

**Limitations**: `sys.settrace` and `threading.settrace` trace threads in the current Python process, but code executed only in child `subprocess` calls is not attributed to tests.

## 2. Test selection & import-time handling (`mutasnap/__main__.py`, `mutasnap/runner.py`)

For each mutable site `(rel, lineno)`:

1. **If `(rel, lineno)` is in `import_time`**: MutaSnap assigns `"ALL"` and runs `python -B -m unittest discover -f -s <tests_dir> -t <top>`, because module import precedes every test and a mutated module-level line can affect any test.
2. **Else if `(rel, lineno)` is in `line_map`**: MutaSnap runs `python -B -m unittest -f <id1> <id2> ...` (or falls back to `discover -f` if `len(tests) > 300` to avoid OS command-line length limits).
3. **Else**: no test executed the line; MutaSnap skips running tests and classifies it as `"uncovered"`.

## 3. Why coverage does not guarantee behavioural detection

Line coverage proves only that Python stepped onto a line, not that any assertion checked the computed value or side effect. In `tests/demo/test_weak.py`, `assertGreater(total_price(100, 12, 10), 0)` covers every line of `total_price`, yet 11 of 14 mutants in `total_price` survive.

## 4. Statuses and score formula

- **`killed` (`assert`)**: non-zero exit with `AssertionError` in `stderr`. *(Note: mutating a production `assert` statement also raises `AssertionError` and counts here.)*
- **`crashed` (`crash`)**: non-zero exit without `AssertionError` in `stderr` (heuristic for runtime crashes such as `NameError` or `TypeError`).
- **`timeout` (`timeout`)**: exceeded `max(5.0, 3.0 * baseline_duration)` seconds and was terminated by the timeout limit. Timeouts count toward the combined detection score (the mutant did not pass), **not** toward the assertion-only score.
- **`survived`**: covered, all selected tests passed.
- **`uncovered`**: no test covered the line.

```text
score          = round(100.0 * (killed + crashed + timeout) / (killed + crashed + timeout + survived + uncovered), 1)
assertion-only = round(100.0 * killed / (killed + crashed + timeout + survived + uncovered), 1)
```

If all generated mutants fail `compile()` (`total == 0`), `score` is `0.0%`.

### Illustrative numerical examples

- **Illustrative Example A**: 10 kept mutants: 5 `killed` (assertion), 1 `crashed` (crash-only), 1 `timeout`, 2 `survived`, 1 `uncovered` → `score = (5 + 1 + 1) / 10 = 70.0%` (`50.0% assertion-only`).
- **Illustrative Example B**: 8 kept mutants: 4 `killed`, 0 `crashed`, 0 `timeout`, 0 `survived`, 4 `uncovered` → `score = 4 / 8 = 50.0%` (`50.0% assertion-only`).
