# Testing MutaSnap

## 1. Test environment

- **OS**: Linux (with CI matrix in `.github/workflows/ci.yml` covering `ubuntu-latest`, `windows-latest`, `macos-latest` on Python `3.10`–`3.14` and `ubuntu-24.04` on Python `3.9`).
- **Dependencies**: Python standard library only (`unittest`), plus `git` CLI for Git-diff scoping tests.
- **Line-budget checker**: `python3 sprint_count.py` (official competition counter; 300 LOC limit, 120-character line width).

## 2. Python versions actually run locally

- **Python 3.14.4**: `python3 -m unittest discover -s tests -v` — **34 tests**, `OK`
- **Python 3.11.17**: `python3.11 -m unittest discover -s tests -v` — **34 tests**, `OK`
- **Python 3.9 note**: Python 3.9 is not installed locally; compatibility (`ast.unparse`, no Python 3.10+ syntax) is checked via `.github/workflows/ci.yml` (`ubuntu-24.04`).

## 3. Test organisation (34 tests total)

| Test module | Count | What it verifies |
|---|---|---|
| `tests/test_scope.py` | 9 | `is_test_file` (incl. `conftest.py`, `tests.py`); `parse_diff` ignoring `+c,0` deletions; throwaway Git repos for changed lines, subdirectory `--relative` scoping, non-ASCII (`café.py`), `diff.noprefix`/`diff.mnemonicPrefix`/`color.diff` overrides, root-anchored `ROOT_SKIP` (`build`), `--base` flag injection rejection, and non-Git errors. |
| `tests/test_mutate.py` | 5 | All 9 operator categories (including `in`/`not in`, `is`/`is not`, `//`, `%`, `**`, `IfExp`, `Assert`, `AugAssign`); docstrings/strings/annotations/`__main__` exclusions; `bool` vs `int`; original line-number preservation. |
| `tests/test_coverage.py` | 4 | Per-test vs `import_time` `sys.settrace` attribution; `threading.settrace` thread attribution; synthetic `<...>` frame exclusion; failing baseline and missing `--tests` directory errors. |
| `tests/test_runner.py` | 4 | Control-run failure abort with stderr detail; all-uncovered fast path skipping control run; SHA-256 original-tree byte-identity check + timeout kill; serial (`jobs=1`) vs parallel (`jobs=4`) parity. |
| `tests/test_inprocess.py` | 4 | `_parse_args` defaults/flags; `_format_report` 20-line cap, `... and N more`, both scores + `round(..., 1)` gate, covering test IDs, `(truncated)`/`(dropped)` flags, `0.0%` dropped fallback, `GITHUB_ACTIONS` warnings; `main()` validation; `build_coverage` tracer (`sys` + `threading`), `sys.path`, `sys.modules`, and duration restoration. |
| `tests/test_cli.py` | 8 | Demo weak vs strong suites; `--min-score` exit `1`/`0`; `--max-mutants` truncation; package-style `tests/` on `"ALL"` path; relative and absolute `src/` layout; `--src`/`--tests` `..` traversal rejection; absolute `--tests`, `<locals>` factory tests, lazy imports, UTF-8 BOM; control-run `FileNotFoundError` detail + multi-line constant folding; exit `2` without tracebacks on non-Git dir, failing baseline, `SyntaxError`, and `UnicodeDecodeError`; clean Git repo exit `0`. |

## 4. Measured demo, external & self-dogfooding runs (Python 3.14.4)

- **Default `git diff` (1 changed line in `pricing.py`)**: **0.44s** — `Score: 0.0% (0.0% assertion-only)` (`0 assert, 0 crash, 3 survived, 0 uncovered`)
- **Weak suite (`--all --jobs 2`)**: **0.78s** — `Score: 14.3% (4.8% assertion-only)` (`1 assert, 2 crash, 11 survived, 7 uncovered`)
- **Weak suite + 1 assertion (`--all --jobs 2`)**: **0.76s** — `Score: 42.9% (33.3% assertion-only)` (`7 assert, 2 crash, 5 survived, 7 uncovered`)
- **Strong suite (`--all --jobs 2`)**: **0.73s** — `Score: 61.9% (57.1% assertion-only)` (`12 assert, 1 crash, 1 survived, 7 uncovered`)
- **External repo (`bottlepy/bottle`, 1-line diff, 373 tests, `--jobs 2`)**: **4.78s** — `Score: 50.0% (25.0% assertion-only)` (`1 assert, 1 crash, 2 survived, 0 uncovered`)
- **Self-dogfooding (`python3 -m mutasnap --all --src mutasnap --jobs 4`)**: `Score: 80.4% (39.7% assertion-only)` (`166 assert, 170 crash, 59 survived, 23 uncovered`)

## 5. Line budget check

```bash
python3 sprint_count.py
```

Current count: **300 / 300** counted lines (0 lines over 120 characters).
