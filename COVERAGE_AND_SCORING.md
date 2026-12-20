# Coverage and Scoring Model

This document explains how MutaSnap collects per-test coverage, handles import-time code, selects tests for each mutant, and computes the mutation score.

## 1. How `sys.settrace` observes execution

During the baseline run (`mutasnap/coverage.py`), MutaSnap installs a trace function with `sys.settrace(trace)` before discovering and running the `unittest` suite.

- On every frame event, MutaSnap checks `frame.f_code.co_filename`.
- If the file is **outside** the project root (`not fn.startswith(root + os.sep)`), `trace` returns `None`. In Python's trace protocol, returning `None` disables further line tracing for that frame, avoiding overhead in the Python standard library and third-party packages.
- If the file is **inside** the project root and `event == "line"`, MutaSnap records `(rel_path, frame.f_lineno)`.

**Thread limitation**: `sys.settrace` only traces the main thread. If your tests spawn worker threads that execute production lines not touched by the main thread, those lines will not appear in the trace and will be reported as `uncovered`.

## 2. Attributing lines to individual `unittest` cases

MutaSnap subclasses `unittest.TestResult` (`CovResult`):

- `startTest(self, test)` sets `cur[0] = test.id()` (for example, `test_pricing.TestPricingWeak.test_basic_order`).
- `stopTest(self, test)` resets `cur[0] = None`.

Every `"line"` event observed while `cur[0]` is non-empty is added to `line_map[(rel_path, lineno)]`. At the end of the baseline run, `line_map` maps each executed `(file, line)` pair to a sorted list of `unittest` test IDs that executed that line.

## 3. Import-time execution vs per-test execution

Lines executed when `cur[0]` is `None`—such as module-level constants, `def` headers, default argument expressions, class bodies, and top-level imports—are recorded in a separate `import_time` set rather than `line_map`.

When MutaSnap selects tests for a mutant at `(rel_path, lineno)`:

1. **If `(rel_path, lineno)` is in `line_map`**: MutaSnap runs **only** those covering test IDs (`python -B -m unittest <id1> <id2> ...`).
2. **Else if `(rel_path, lineno)` is in `import_time`**: MutaSnap marks the mutant `"ALL"` and runs the **full suite** (`python -B -m unittest discover -s <tests_dir>`), because module import happens before any single test runs and any test may depend on the mutated module-level state.
3. **Else**: no test executed the line at all; MutaSnap skips running tests and classifies the mutant as `"uncovered"`.

*(If a line executed both at import time and inside a test, `line_map` takes precedence because the line is not import-time-only.)*

## 4. Why coverage does not guarantee behavioural detection

Line coverage only records that Python's interpreter stepped onto a line. It does not record whether:

- an assertion inspected the computed value,
- the boundary condition (`>=` vs `>`) was exercised, or
- a side effect was verified.

For example, in `tests/demo/test_weak.py`, `self.assertGreater(pricing.total_price(100, 12, 10), 0)` executes every line of `total_price`, giving 100% line coverage of `total_price`, yet 10 of 13 mutants in `total_price` still **survive** because `> 0` cannot distinguish `total * 0.9` from `total / 0.9` or `total - discount` from `total + discount`.

## 5. Mutation score formula

```text
score = killed / (killed + survived + uncovered)
```

- **Killed**: a covering test failed (non-zero exit code) or timed out (`max(5.0, 3.0 * baseline_duration)` seconds).
- **Survived**: the line was covered, all selected tests passed.
- **Uncovered**: no test covered the line (not executed).

Uncovered mutants are included in the denominator so untested changed lines reduce the score rather than hiding behind a high kill rate on a small tested subset. If 0 mutants are generated, MutaSnap prints `No changed lines to mutate.` and exits `0`.

### Numerical examples (illustrative)

- **Illustrative Example A**: Suppose 10 mutants are generated: 7 are `killed`, 2 are `survived`, and 1 is `uncovered`.
  - `score = 7 / (7 + 2 + 1) = 7 / 10 = 70%`
- **Illustrative Example B**: Suppose 8 mutants are generated: 4 are `killed`, 0 are `survived`, and 4 are `uncovered`.
  - Even with zero covered survivors, `score = 4 / (4 + 0 + 4) = 4 / 8 = 50%`, highlighting that half of the mutated lines were never tested.

*(For real measured scores from the repository's demo project, see `README.md` §8 and `TESTING.md`.)*
