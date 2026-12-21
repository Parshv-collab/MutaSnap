# Mutation Operators Reference

Every operator in MutaSnap operates on the Python `ast` in `mutasnap/mutate.py`. Only one site is mutated per mutant, lines containing `# pragma: no mutate` are skipped, and every mutated tree is validated with `compile()` before execution.

## 1. Comparison swaps (`cmp`)
- **Original → Mutated**: `<`↔`<=`, `>`↔`>=`, `==`↔`!=`, `in`↔`not in`, `is`↔`is not`.
- **Why useful**: Catches off-by-one boundary bugs, inverted equality, and membership/identity checks.
- **Example**: `if qty >= 10:` → `if qty > 10:`; `assert a is None` → `assert a is not None`.
- **Exclusions**: Annotations and `if __name__ == "__main__":`.

## 2. Arithmetic & augmented-assignment swaps (`op`)
- **Original → Mutated**: `+`↔`-`, `*`↔`/`, `//`→`/`, `%`→`*`, `**`→`*` (on `BinOp` and `AugAssign`, e.g. `+=`↔`-=`, `*=`↔`/=`).
- **Why useful**: Verifies that tests check exact arithmetic rather than merely truthiness or `> 0`.
- **Example**: `x += 3` → `x -= 3`; `a // b` → `a / b`.
- **Exclusions**: Annotations and `if __name__ == "__main__":`.

## 3. Boolean swaps (`op`)
- **Original → Mutated**: `and`↔`or`.
- **Why useful**: Catches tests that only exercise one branch of a compound condition.
- **Example**: `if a and b:` → `if a or b:`.
- **Limitations**: Bitwise `&`/`|` are not swapped.

## 4. Negation removal (`del_not`)
- **Original → Mutated**: `not <expr>` → `<expr>`.
- **Why useful**: Verifies that negative conditions are tested on both branches.
- **Example**: `if not ok:` → `if ok:`.

## 5. Conditional negation (`neg_test`)
- **Original → Mutated**: `if`/`while`/ternary `if ... else ...`/`assert` test `<cond>` → `not <cond>`.
- **Why useful**: Verifies that both branches of conditionals, loops, ternaries, and assertions are tested.
- **Example**: `x = 1 if a in items else 2` → `x = 1 if not a in items else 2`.
- **Exclusions**: Skipped when `<cond>` is already `not <inner>` or is `if __name__ == "__main__":`.

## 6. Integer constants (`int`)
- **Original → Mutated**: `0`↔`1`, and any other `int` `v` → `v + 1`.
- **Why useful**: Catches untested default values, flags, and numeric boundaries (such as `qty >= 10` → `qty >= 11`).
- **Exclusions**: `bool` constants (`True`/`False`, which subclass `int` in Python) are handled by Boolean constants instead; annotations and `__main__` blocks are excluded.

## 7. Boolean constants (`bool`)
- **Original → Mutated**: `True`↔`False`.
- **Why useful**: Verifies that boolean flags and return values are asserted.
- **Exclusions**: Annotations, docstrings, and `__main__` blocks.

## 8. Return-to-None (`ret_none`)
- **Original → Mutated**: `return <expr>` → `return None`.
- **Why useful**: Catches tests that call a function without checking its return value.
- **Exclusions**: Bare `return` and `return None` are skipped.

## 9. Statement deletion (`del_stmt`)
- **Original → Mutated**: `Assign`, `AugAssign`, or call-expression `Expr(Call)` → `pass`.
- **Why useful**: Verifies that state updates and side-effect calls are observed by tests.
- **Exclusions**: Docstrings, `AnnAssign` statement deletion (though `AnnAssign.value` constants/expressions are still mutated), and `__main__` blocks.
