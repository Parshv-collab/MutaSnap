# Glossary

- **Mutation testing**: Evaluating test quality by injecting small, controlled faults (mutants) into source code and checking whether tests notice.
- **Mutant**: A copy of a source file with one small AST change applied (e.g. `>=` → `>`).
- **Killed mutant (`assert`)**: A mutant that caused a covering test to fail with `AssertionError`.
- **Crashed mutant (`crash`)**: A mutant that caused a covering test to exit non-zero without `AssertionError` in `stderr` (such as `NameError` or `TypeError`).
- **Timeout mutant (`timeout`)**: A mutant that exceeded `max(5.0, 3.0 * baseline_duration)` seconds and was terminated by the timeout limit (counted in the combined detection score, not assertion-only).
- **Survived mutant**: A mutant on a covered line where all selected tests passed.
- **Uncovered mutant**: A mutant on a line no test executed during baseline coverage; skipped and reported separately.
- **Equivalent mutant**: A mutant whose syntax differs from the original but whose observable behaviour is identical for all inputs.
- **Mutation score**: `(assert_killed + crash_killed + timeout) / (assert_killed + crash_killed + timeout + survived + uncovered)` (with `assertion-only` using only `assert_killed` in the numerator).
- **Test coverage**: Which lines executed during a test run (proves execution, not assertion strength).
- **Import-time execution**: Code executed at module import outside any `startTest`/`stopTest` window.
- **AST (Abstract Syntax Tree)**: Python's structured syntax tree (`ast.parse`), used to mutate code safely.
- **Counterfactual**: What *would* happen if a line broke—answered by breaking the line and running covering tests.
- **Baseline**: The unmodified project and passing test suite validated before any mutants run.
- **Control run**: Running `unittest` on the unmutated temporary copy before mutating to verify worker-copy health.
- **Differential testing**: Restricting mutations to lines changed relative to a Git ref (`git diff`).
- **Changed-line scope**: Non-test `.py` lines added or modified in `git diff -U0 --relative <base>` (or all non-test `.py` lines with `--all`).
