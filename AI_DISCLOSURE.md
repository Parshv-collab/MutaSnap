# AI Disclosure

- **Tool used**: Antigravity (Gemini)
- **Assistance provided**:
  - Designed and implemented the `mutasnap` package (`__main__.py`, `scope.py`, `mutate.py`, `coverage.py`, `runner.py`) within the 300-LOC budget.
  - Added explanatory `WHY` comments across all production modules.
  - Wrote the 32-test `unittest` suite, `tests/demo/`, `pyproject.toml`, `.github/workflows/ci.yml`, and the documentation set (`README.md`, `ARCHITECTURE.md`, `MUTATION_OPERATORS.md`, `COVERAGE_AND_SCORING.md`, `TESTING.md`, `TROUBLESHOOTING.md`, `GLOSSARY.md`, `EXPLAINING_THE_CODE.md`, `AI_DISCLOSURE.md`).
- **Verification**: AI assistance does not replace test evidence. All LOC counts (`sprint_count.py`: **300 / 300**, 0 lines over 120 characters), test runs (**32 / 32** on Python 3.11.17 and Python 3.14.4), demo runs, external `bottlepy/bottle` diff run (`50.0%` / `25.0% assertion-only`), and self-dogfooding runs (**80.4%** / **39.7% assertion-only** on `mutasnap/`) were directly executed and verified in the local workspace.
