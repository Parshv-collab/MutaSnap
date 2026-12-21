# AI Disclosure

MutaSnap was directed and authored by the human project author, with assistance from AI tools in distinct roles:

## AI Tools Used

### Antigravity / Gemini
- Assisted with implementing the `mutasnap` package (`__main__.py`, `scope.py`, `mutate.py`, `coverage.py`, `runner.py`) within the 300-LOC budget, adding `WHY` comments, debugging edge cases, writing the `unittest` suite and `tests/real_world/` validation fixtures, and drafting/updating repository documentation.

### ChatGPT (OpenAI)
- Assisted with technical discussion, code-review feedback, identifying potential defects (such as timeout classification and documentation discrepancies), explaining implementation decisions, formulating improvement tasks, and reviewing project documentation.

### Claude (Anthropic)
- Assisted with independent code review, technical criticism, and identifying potential improvements and edge-case risks.

## Human Responsibility

- The human author directed development, set project priorities, and made all architectural and competition decisions.
- AI-generated suggestions, code changes, and documentation edits were reviewed and tested locally.
- AI tools did not independently own or validate the project; final responsibility for the submitted implementation, engineering decisions, and verified claims remains with the human author.

## Verification Basis

- All LOC counts (`sprint_count.py`: **300 / 300**, `0` lines over 120 characters), unit-test runs (**39 / 39**), real-world validation runs (`tests/real_world/order_ledger/` and `tests/real_world/workflow_tracker/`), external `bottlepy/bottle` diff run (`4.30s`), and self-dogfooding runs were directly executed and verified in the local workspace.
