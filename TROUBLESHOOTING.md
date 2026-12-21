# Troubleshooting Guide

## 1. Not inside a Git repository
- **Symptom**: `Error: fatal: not a git repository ...` (exit `2`).
- **Remedy**: Run inside a Git repository, or pass `--all` to mutate all non-test `.py` files under `--src` without Git.

## 2. `git` is missing
- **Symptom**: `Error: [Errno 2] No such file or directory: 'git'` (exit `2`).
- **Remedy**: Install `git` and ensure it is on `PATH`, or pass `--all`.

## 3. Invalid `--base` ref or nonexistent `--src`
- **Symptom**: `Error: fatal: bad revision '...'` or `Error: --jobs/--max-mutants must be >= 1 and --src must exist.` (exit `2`).
- **Remedy**: Pass an existing directory to `--src` and a valid Git ref to `--base` (for branch diffs, use `--base $(git merge-base main HEAD)` so only your branch's changes are scoped).

## 4. Baseline tests failing or control run failed
- **Symptom**: `Error: Baseline test suite failed.` or `Error: Control run failed in temporary copy.` (exit `2`).
- **Remedy**: Run `python3 -m unittest discover -s <tests>` and fix failing tests, or ensure tests do not depend on ignored directories (`.venv`, `venv`, `env`, `.tox`, `build`, `dist`, `node_modules`, `.eggs`, `.mutasnap`) or paths outside the repo.

## 5. No tests found
- **Symptom**: `Error: No tests found.` or `Error: Tests directory not found: <dir>` (exit `2`).
- **Remedy**: Point `--tests` at your `unittest` directory containing `test*.py` files.

## 6. No changed Python lines
- **Symptom**: `No changed lines to mutate.` (exit `0`).
- **Remedy**: Check `git status` and `git diff -U0 --relative <base>`; run `git add -N <file>` for untracked files, or pass `--all`.

## 7. Unparsable or non-UTF-8 source file
- **Symptom**: `Error: ...` (`SyntaxError` or `UnicodeDecodeError`, exit `2`).
- **Remedy**: Fix the syntax/encoding error in the scoped `.py` file, or restrict scope with `--src`.

## 8. Mutants reported as `uncovered`
- **Symptom**: Lines appear under `Uncovered (no test runs this line):`.
- **Remedy**: Add a test exercising that line in the Python test process. (Code executed only inside child `subprocess` calls is not captured by `sys.settrace` / `threading.settrace`.)

## 9. Equivalent survivors & crash-only kills
- **Symptom**: A mutant survives despite thorough tests (`discount > 0` → `discount >= 0`), or `Score:` shows many `[... crash]` kills.
- **Remedy**: Equivalent mutants cannot be filtered automatically; inspect survivors and adjust `--min-score` if needed. High crash-only counts indicate lines where tests trigger a crash (`NameError`/`TypeError`) without asserting specific behaviour.

## 10. Test timeouts
- **Symptom**: Mutants take `max(5.0, 3.0 * baseline_duration)` seconds and are classified as `timeout` (counted in the combined detection score, not assertion-only).
- **Remedy**: Infinite loops from mutating `while` conditions are killed intentionally; on overloaded machines, reduce `--jobs`.

## 11. Parallel worker inconsistencies
- **Symptom**: Results differ between `--jobs 1` and `--jobs N`.
- **Remedy**: Isolate external state (databases, ports, fixed `/tmp` files) per process or run with `--jobs 1`.

## 12. `src/` layout imports
- **Symptom**: Mutants survive unexpectedly when an editable install (`pip install -e .`) is active.
- **Remedy**: Pass `--src src`; MutaSnap prepends `src` inside each worker copy to `PYTHONPATH`, though custom import hooks or `.pth` files can still shadow it.
