# Troubleshooting Guide

## 1. Not inside a Git repository
- **Symptom**: `Error: fatal: not a git repository (or any of the parent directories): .git` (exit `2`).
- **Cause**: Default mode runs `git diff -U0 HEAD`.
- **Remedy**: Run from inside a Git repository, or pass `--all` to mutate all non-test `.py` files under `--src` without Git.

## 2. `git` is missing
- **Symptom**: `Error: git is not installed or not on PATH.` (exit `2`).
- **Remedy**: Install `git` and ensure it is on `PATH`, or pass `--all`.

## 3. Invalid `--base` ref
- **Symptom**: `Error: fatal: bad revision '...'` (exit `2`).
- **Remedy**: Pass an existing branch, tag, or commit SHA to `--base` (or use the default `HEAD`).

## 4. Baseline tests failing
- **Symptom**: `Error: Baseline test suite failed.` (exit `2`).
- **Cause**: Mutation testing requires a passing baseline; otherwise MutaSnap cannot tell whether a test failed because of a mutant or because it was already broken.
- **Remedy**: Run `python3 -m unittest discover -s tests` (replacing `tests` with your `--tests` directory) and fix failing tests before running MutaSnap.

## 5. No tests found
- **Symptom**: `Error: No tests found.` or `Error: Tests directory not found: <dir>` (exit `2`).
- **Remedy**: Verify `--tests` points to your `unittest` directory and that test files match `unittest` discovery (`test*.py`).

## 6. No changed Python lines
- **Symptom**: `No changed lines to mutate.` (exit `0`).
- **Cause**: No non-test `.py` files were modified relative to `--base`, only deletions occurred, or changes are in untracked files.
- **Remedy**: If you expected lines to be mutated, check `git status` and `git diff -U0 <base>`, stage new files with `git add -N <file>`, or pass `--all`.

## 7. Untracked files not appearing in scope
- **Symptom**: Newly created `.py` files are skipped in default mode.
- **Cause**: `git diff` only reports tracked files.
- **Remedy**: Mark new files as intent-to-add with `git add -N path/to/file.py`, or run with `--all`.

## 8. Mutants reported as `uncovered`
- **Symptom**: Lines appear under `Uncovered (no test runs this line):`.
- **Cause**: No `unittest` case executed that line on the main thread during baseline coverage collection.
- **Remedy**: Add a test that calls the function or branch. (Note: code executed only in background threads, in child `subprocess` calls, or after a test calls `sys.settrace(None)` is not captured by baseline tracing.)

## 9. Equivalent survivors
- **Symptom**: A mutant survives even though your tests cover the line thoroughly (for example, `discount > 0` -> `discount >= 0` when subtracting `0`).
- **Cause**: The mutated expression produces the exact same observable result for all valid inputs.
- **Remedy**: MutaSnap cannot automatically filter equivalent mutants; inspect survivors and ignore true equivalents, or lower `--min-score` accordingly.

## 10. Test timeouts
- **Symptom**: A mutant is marked `killed` even though no assertion would fail, or tests appear slow.
- **Cause**: Each mutant has a timeout of `max(5.0, 3.0 * baseline_duration)` seconds. Infinite loops introduced by mutating `while` conditions are killed by design; however, a slow or overloaded machine can also hit the timeout.
- **Remedy**: Reduce background load or run with fewer `--jobs` workers.

## 11. Unexpected mutation scores
- **Cause**: `score = killed / (killed + survived + uncovered)`. Uncovered lines count in the denominator, and `--max-mutants` caps the executed subset.
- **Remedy**: Add tests for uncovered lines first, and check whether `--max-mutants` truncated the run.

## 12. Parallel worker inconsistencies
- **Symptom**: Results differ when using `--jobs N` (`N > 1`) compared to `--jobs 1`.
- **Cause**: Although each worker has its own copy of the project directory, tests that share external state (databases, network ports, fixed `/tmp` paths) can collide across concurrent subprocesses.
- **Remedy**: Isolate test state per process (e.g. `tempfile.TemporaryDirectory`) or run with `--jobs 1`.

## 13. Project imports failing in temporary copies
- **Symptom**: Mutants fail with `ModuleNotFoundError` or `ImportError` inside worker copies.
- **Cause**: Tests rely on files outside the project root, untracked/ignored artifacts in `.venv`/`venv`/`.mutasnap`, or custom `PYTHONPATH` entries not present in the environment.
- **Remedy**: Ensure the project is self-contained under the working directory and run `python3 -m unittest discover -s <tests>` cleanly from the project root before invoking MutaSnap.
