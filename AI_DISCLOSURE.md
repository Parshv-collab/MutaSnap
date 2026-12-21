# AI Disclosure

MutaSnap was directed and authored by the human project author, with AI assistance clearly separated between **software development** and **video presentation**:

## 1. Software Development Assistance

### Antigravity / Gemini
- Assisted with implementing the `mutasnap` package (`__main__.py`, `scope.py`, `mutate.py`, `coverage.py`, `runner.py`) within the 300-LOC budget, adding `WHY` comments, debugging edge cases, writing the `unittest` suite and `tests/real_world/` validation fixtures, and drafting/updating repository documentation.

### ChatGPT (OpenAI)
- Assisted with technical discussion, code-review feedback, identifying potential defects (such as timeout classification, multiline condition attribution, and documentation discrepancies), explaining implementation decisions, formulating improvement tasks, and reviewing project documentation.

### Claude (Anthropic)
- Assisted with independent code review, technical criticism, and identifying potential improvements and edge-case risks.

## 2. Video Production Assistance

- `video/MutaSnap-Launch.mp4` used AI-assisted media production for visuals, narration, animation, and editing.
- **Software results are genuine:** AI tools did not fabricate CLI output, mutant counts, scores, or test results. All reported demonstrations come from actual executions of MutaSnap (documented in [`video/DEMO_PROVENANCE.md`](video/DEMO_PROVENANCE.md)).

## 3. Human Responsibility

- The human author directed development, set project priorities, and made all architectural and competition decisions.
- AI-generated suggestions, code changes, and documentation edits were reviewed and tested locally.
- AI tools did not independently own or validate the project; final responsibility for the submitted implementation, engineering decisions, and verified claims remains with the human author.

## Verification Basis

- All LOC counts (`sprint_count.py`: **300 / 300**, `0` lines over 120 characters), unit-test runs (**41 / 41** on Python 3.14.4 and Python 3.11.17), real-world validation runs (`tests/real_world/order_ledger/` and `tests/real_world/workflow_tracker/`), external `bottlepy/bottle` diff run (`4.30s`), and self-dogfooding runs (`444 mutants`, `81.8%` combined, `42.8%` assertion-only) were directly executed and verified in the local workspace.
