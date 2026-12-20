# Glossary

- **Mutation testing**: A technique for evaluating test quality by injecting small, controlled faults (mutants) into source code and checking whether the test suite fails.
- **Mutant**: A copy of a source file with exactly one small syntactic change applied (for example, changing `>=` to `>`).
- **Killed mutant**: A mutant that caused at least one covering test to fail (non-zero exit code) or time out.
- **Survived mutant**: A mutant on a covered line where all selected tests ran and passed, indicating a potential assertion gap (or an equivalent mutant).
- **Uncovered mutant**: A mutant on a line that no test executed during baseline coverage; MutaSnap skips running tests for it and reports it separately.
- **Equivalent mutant**: A mutant whose code differs syntactically from the original but behaves identically for all inputs (for example, `discount > 0` vs `discount >= 0` when `discount == 0` subtracts `0`).
- **Mutation score**: The percentage of mutants killed: `killed / (killed + survived + uncovered)`.
- **Test coverage**: A record of which source lines executed during a test run; shows execution, not whether assertions checked the result.
- **Import-time execution**: Code executed when a module is imported (outside any `startTest`/`stopTest` window), such as module-level constants, `def` headers, and default arguments.
- **AST (Abstract Syntax Tree)**: Python's structured tree representation of parsed source code (`ast.parse`), used by MutaSnap to mutate code safely without regex fragility.
- **Counterfactual**: What *would* happen if a line broke—mutation testing answers this counterfactual by actually breaking the line and observing whether tests notice.
- **Baseline**: The unmodified project and its passing test suite, validated before any mutants are run.
- **Differential testing**: Restricting analysis to what changed relative to a Git reference (`git diff`) rather than scanning the entire repository.
- **Changed-line scope**: The exact set of added or modified non-test `.py` lines returned by `git diff -U0 <base>` (or all non-test `.py` lines when `--all` is passed).
