# AI Disclosure

- **Tool used**: Antigravity (Gemini)
- **Assistance provided**:
  - Designed and implemented the `mutasnap` package (`__main__.py`, `scope.py`, `mutate.py`, `coverage.py`, `runner.py`) within the 300-LOC budget.
  - Added explanatory `WHY` comments across all production modules.
  - Wrote the 35-test `unittest` suite, `tests/demo/`, the two real-world validation projects (`tests/real_world/order_ledger/` and `tests/real_world/workflow_tracker/`), `pyproject.toml`, `.github/workflows/ci.yml`, and the documentation set (`README.md`, `ARCHITECTURE.md`, `MUTATION_OPERATORS.md`, `COVERAGE_AND_SCORING.md`, `TESTING.md`, `TROUBLESHOOTING.md`, `GLOSSARY.md`, `EXPLAINING_THE_CODE.md`, `AI_DISCLOSURE.md`).
- **Verification**: AI assistance does not replace test evidence. All LOC counts (`sprint_count.py`: **300 / 300**, 0 lines over 120 characters), unit test runs (**35 / 35**), real-world validation runs on `tests/real_world/order_ledger/` and `tests/real_world/workflow_tracker/`, and self-dogfooding runs (**80.4%** / **39.7% assertion-only** on `mutasnap/`) were directly executed and verified in the local workspace.
