# Testing and Reproducing MutaSnap

## 1. Test environment

- **OS**: Linux (with CI matrix in `.github/workflows/ci.yml` covering `ubuntu-latest`, `windows-latest`, `macos-latest` on Python `3.10`–`3.14` and `ubuntu-24.04` on Python `3.9`).
- **Dependencies**: Python standard library only (`unittest`), plus `git` CLI for Git-diff scoping tests.
- **Line-budget checker**: `python3 sprint_count.py` (official competition counter; 300 LOC limit, 120-character line width).

## 2. Reproducing MutaSnap's unit test suite (41 tests)

Run the full unit test suite from the repository root:

```bash
python3 -m unittest discover -s tests -v
```

### Python versions verified locally
- **Python 3.14.4**: `python3 -m unittest discover -s tests -v` — **41 tests**, `OK`
- **Python 3.11.17**: `python3.11 -m unittest discover -s tests -v` — **41 tests**, `OK`
- **Python 3.9 note**: Python 3.9 is not installed locally; compatibility (`ast.unparse`, no Python 3.10+ syntax) is checked via `.github/workflows/ci.yml` (`ubuntu-24.04`).

### Unit test organisation (41 tests total)

| Test module | Count | What it verifies |
|---|---|---|
| `tests/test_scope.py` | 10 | `is_test_file` (incl. `test*.py`, `conftest.py`); `parse_diff` ignoring `+c,0` deletions; throwaway Git repos for changed lines, subdirectory `--relative` scoping, non-ASCII (`café.py`), `diff.noprefix`/`diff.mnemonicPrefix`/`color.diff` overrides, `SKIP_DIRS`/`ROOT_SKIP` filtering in both `--all` and diff modes, `--base` flag injection rejection, and non-Git errors. |
| `tests/test_mutate.py` | 8 | All 9 operator categories (including `in`/`not in`, `is`/`is not`, `//`, `%`, `**`, `IfExp`, `Assert`, `AugAssign`); multiline span matching (`If.test` vs body, arithmetic, assignments); `# pragma: no mutate` suppression; `ast.unparse` `ValueError` graceful drop; docstrings/strings/annotations/`__main__` exclusions; `bool` vs `int`; original line-number preservation. |
| `tests/test_coverage.py` | 5 | Per-test vs `import_time` `sys.settrace` attribution; `threading.settrace` thread attribution; synthetic `<...>` frame exclusion; failing baseline detail (`AssertionError` and `unexpected success`) and missing `--tests` directory errors. |
| `tests/test_runner.py` | 5 | Control-run failure abort with stderr detail; all-uncovered fast path skipping control run; SHA-256 original-tree byte-identity check + `timeout` status classification; serial (`jobs=1`) vs parallel (`jobs=2`/`4`) parity across `killed`, `crashed`, `timeout`, `survived`, and `uncovered`. |
| `tests/test_inprocess.py` | 4 | `_parse_args` defaults/flags; `_format_report` 20-line cap, `... and N more`, both scores + `round(..., 1)` gate, covering test IDs, `(truncated)`/`(dropped)` flags, `0.0%` dropped fallback, `GITHUB_ACTIONS` warnings; `main()` validation; `build_coverage` tracer (`sys` + `threading`), `sys.path`, `sys.modules`, and duration restoration. |
| `tests/test_cli.py` | 9 | Demo weak vs strong fixtures (`tests/demo/`); `--min-score` exit `1`/`0`; `--max-mutants` truncation; multiline `if`/`while`/`assert` condition coverage attribution & body-only exclusion; package-style `tests/` on `"ALL"` path; relative and absolute `src/` layout; `--src`/`--tests` `..` traversal rejection; absolute `--tests`, `<locals>` factory tests, lazy imports, UTF-8 BOM; control-run `FileNotFoundError` detail + multi-line constant folding; exit `2` without tracebacks on non-Git dir, failing baseline, `SyntaxError`, and `UnicodeDecodeError`; clean Git repo exit `0`. |

## 3. Reproducing the real-world validation projects (`tests/real_world/`)

Two substantial, standalone projects live under `tests/real_world/`:

1. **Single-file project**: [`tests/real_world/order_ledger/`](tests/real_world/order_ledger/) (`order_ledger.py`, 6 `unittest` tests)
2. **Multi-file `src/` project**: [`tests/real_world/workflow_tracker/`](tests/real_world/workflow_tracker/) (`src/workflow_tracker/` across 6 modules, 10 `unittest` tests)

### Run their test suites directly

```bash
(cd tests/real_world/order_ledger && python3 -m unittest discover -s tests -v)
(cd tests/real_world/workflow_tracker && PYTHONPATH=src python3 -m unittest discover -s tests -v)
```

### Run MutaSnap (`--all`) on both projects

```bash
REPO=$(pwd)
(cd tests/real_world/order_ledger && PYTHONPATH="$REPO" python3 -m mutasnap --all --jobs 4)
(cd tests/real_world/workflow_tracker && PYTHONPATH="$REPO" python3 -m mutasnap --all --src src --jobs 4)
```

### Measured real-world & self-dogfooding runs (Python 3.14.4)

| Target | Mode | Mutants | Score (Assertion-only) | Breakdown |
|---|---|---|---|---|
| `tests/real_world/order_ledger/` | `--all --jobs 4` | 132 | `72.0%` (`33.3%`) | `44 assert, 51 crash, 0 timeout, 30 survived, 7 uncovered` |
| `tests/real_world/order_ledger/` (2-line diff: covered + uncovered) | `git diff --jobs 2` | 7 | `14.3%` (`14.3%`) | `1 assert, 0 crash, 0 timeout, 2 survived, 4 uncovered` |
| `tests/real_world/order_ledger/` (1-line diff, before vs. after boundary test) | `git diff` | 4 | `75.0%` → `100.0%` | `3 assert, 1 survived` → `4 assert, 0 survived` |
| `tests/real_world/workflow_tracker/` | `--all --src src --jobs 4` | 166 | `78.9%` (`48.2%`) | `80 assert, 51 crash, 0 timeout, 23 survived, 12 uncovered` |
| `tests/real_world/workflow_tracker/` (`rules.py` 1-line diff) | `git diff --src src` | 3 | `33.3%` (`33.3%`) | `1 assert, 0 crash, 0 timeout, 2 survived, 0 uncovered` |
| `tests/real_world/workflow_tracker/` (4-file diff: `__init__`, `utils`, `service`, `report`) | `git diff --src src --jobs 2` | 16 | `43.8%` (`37.5%`) | `6 assert, 1 crash, 0 timeout, 3 survived, 6 uncovered` |
| `bottlepy/bottle` (commit `4bf4816`, 1-line diff at line 1822, `--tests test --jobs 2`) | **4.30s** | 4 | `50.0%` (`25.0%`) | `1 assert, 1 crash, 0 timeout, 2 survived, 0 uncovered` |
| `mutasnap/` (self-dogfooding, 6 files) | `--all --src mutasnap --jobs 4` | **309.99s** | 444 | `81.8%` (`42.8%`) | `190 assert, 171 crash, 2 timeout, 58 survived, 23 uncovered` |

## 4. Line budget check

```bash
python3 sprint_count.py
```

Current count: **300 / 300** counted lines (`0` lines over 120 characters).
