# Testing MutaSnap

## 1. Test environment

- **OS**: Linux (with CI matrix in `.github/workflows/ci.yml` covering `ubuntu-latest`, `windows-latest`, `macos-latest` on Python `3.10`–`3.14` and `ubuntu-24.04` on Python `3.9`).
- **Dependencies**: Python standard library only (`unittest`), plus `git` CLI for Git-diff scoping tests.
- **Line-budget checker**: `python3 sprint_count.py` (official competition counter; 300 LOC limit, 120-character line width).

## 2. Python versions actually run locally

- **Python 3.14.4**: `python3 -m unittest discover -s tests -v` — **28 tests**, `Ran 28 tests in 9.380s — OK`
- **Python 3.11.17**: `python3.11 -m unittest discover -s tests -v` — **28 tests**, `Ran 28 tests in 7.795s — OK`
- **Python 3.9 note**: Python 3.9 is not installed locally; compatibility (`ast.unparse`, no Python 3.10+ syntax) is checked via `.github/workflows/ci.yml` (`ubuntu-24.04`).

## 3. Test organisation (28 tests total)

| Test module | Count | What it verifies |
|---|---|---|
| `tests/test_scope.py` | 7 | `is_test_file` (incl. `conftest.py`, `tests.py`); `parse_diff` ignoring `+c,0` deletions; throwaway Git repos for changed lines, subdirectory `--relative` scoping, non-ASCII (`café.py`), `diff.noprefix`/`diff.mnemonicPrefix`/`color.diff` overrides, and non-Git errors. |
| `tests/test_mutate.py` | 5 | All 9 operator categories (including `in`/`not in`, `is`/`is not`, `//`, `%`, `**`, `IfExp`, `Assert`, `AugAssign`); docstrings/strings/annotations/`__main__` exclusions; `bool` vs `int`; original line-number preservation. |
| `tests/test_coverage.py` | 3 | Per-test vs `import_time` `sys.settrace` attribution; failing baseline and missing `--tests` directory errors. |
| `tests/test_runner.py` | 3 | Control-run failure abort; SHA-256 original-tree byte-identity check + timeout kill; serial (`jobs=1`) vs parallel (`jobs=4`) parity. |
| `tests/test_inprocess.py` | 4 | `_parse_args` defaults/flags; `_format_report` 20-line cap, `... and N more`, `assert`/`crash` split, `0.0%` dropped fallback, `GITHUB_ACTIONS` warnings; `main()` validation; `build_coverage` tracer/`sys.path`/`sys.modules`/duration restoration. |
| `tests/test_cli.py` | 6 | Demo weak vs strong suites; `--min-score` exit `1`/`0`; `--max-mutants` truncation; package-style `tests/` on `"ALL"` path; `src/` layout; exit `2` without tracebacks on non-Git dir, failing baseline, `SyntaxError`, and `UnicodeDecodeError`; clean Git repo exit `0`. |

## 4. Measured demo & self-dogfooding runs (Python 3.14.4)

- **Default `git diff` (1 changed line in `pricing.py`)**: **0.43s** — `Score: 0.0% (0 killed [0a/0c], 3 surv, 0 uncov)`
- **Weak suite (`--all --jobs 2`)**: **0.77s** — `Score: 14.3% (3 killed [1a/2c], 11 surv, 7 uncov)`
- **Weak suite + 1 assertion (`--all --jobs 2`)**: **0.76s** — `Score: 42.9% (9 killed [7a/2c], 5 surv, 7 uncov)`
- **Strong suite (`--all --jobs 2`)**: **0.75s** — `Score: 61.9% (13 killed [12a/1c], 1 surv, 7 uncov)`
- **Self-dogfooding (`python3 -m mutasnap --all --src mutasnap --jobs 4`)**: **1m23s** — `Score: 79.1% (303 killed [145a/158c], 53 surv, 27 uncov)`

## 5. Line budget check

```bash
python3 sprint_count.py
```

Current count: **300 / 300** counted lines (0 lines over 120 characters).
