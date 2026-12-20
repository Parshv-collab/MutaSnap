# Mutation Operators Reference

Every operator in MutaSnap operates on the Python `ast` in `mutasnap/mutate.py`. Only one site is mutated per mutant, and every mutated tree is re-checked with `compile()` before execution.

---

## 1. Comparison swaps (`cmp`)

- **Original syntax**: `<`, `<=`, `>`, `>=`, `==`, `!=`
- **Mutated syntax**: `<` ↔ `<=`, `>` ↔ `>=`, `==` ↔ `!=`
- **Why useful**: Catches missing boundary tests (off-by-one errors) and inverted equality checks.
- **Minimal example**:
  ```python
  # Original
  if qty >= 10:
      total *= 0.9

  # Mutated
  if qty > 10:
      total *= 0.9
  ```
- **Exclusions**: Comparisons inside type annotations or `if __name__ == "__main__":` guards.
- **Known limitations**: Chained comparisons (`a < b < c`) mutate one operator at a time; `is`, `is not`, `in`, and `not in` are not mutated.

## 2. Arithmetic swaps (`op`)

- **Original syntax**: `+`, `-`, `*`, `/`
- **Mutated syntax**: `+` ↔ `-`, `*` ↔ `/`
- **Why useful**: Verifies that tests check exact arithmetic results rather than merely checking truthiness or `> 0`.
- **Minimal example**:
  ```python
  # Original
  return total - discount

  # Mutated
  return total + discount
  ```
- **Exclusions**: Arithmetic expressions inside type annotations or `if __name__ == "__main__":` blocks.
- **Known limitations**: `//`, `%`, `**`, unary `-`, and augmented assignment operators (`+=`, `-=`, etc.) are not swapped in-place (augmented assignments are instead targeted by Statement deletion).

## 3. Boolean swaps (`op`)

- **Original syntax**: `and`, `or`
- **Mutated syntax**: `and` ↔ `or`
- **Why useful**: Catches tests that only exercise one branch of a compound condition.
- **Minimal example**:
  ```python
  # Original
  if is_active and is_verified:
      allow()

  # Mutated
  if is_active or is_verified:
      allow()
  ```
- **Exclusions**: Boolean expressions inside type annotations or `if __name__ == "__main__":` blocks.
- **Known limitations**: Only `ast.BoolOp` (`and`/`or`) is swapped; bitwise `&`/`|` are not mutated.

## 4. Negation removal (`del_not`)

- **Original syntax**: `not <expr>`
- **Mutated syntax**: `<expr>`
- **Why useful**: Verifies that negative conditions are actually tested on both `True` and `False` paths.
- **Minimal example**:
  ```python
  # Original
  if not is_expired:
      grant_access()

  # Mutated
  if is_expired:
      grant_access()
  ```
- **Exclusions**: `not` inside type annotations or `if __name__ == "__main__":` blocks.
- **Known limitations**: Bitwise `~` is not targeted.

## 5. Conditional negation (`neg_test`)

- **Original syntax**: `if <cond>:` or `while <cond>:`
- **Mutated syntax**: `if not <cond>:` or `while not <cond>:`
- **Why useful**: Verifies that tests exercise both the taken and skipped branches of a conditional or loop.
- **Minimal example**:
  ```python
  # Original
  if discount > 0:
      total -= discount

  # Mutated
  if not discount > 0:
      total -= discount
  ```
- **Exclusions**: Skipped when `<cond>` is already `not <inner>` (to avoid producing an equivalent `not (not <inner>)` in boolean context), and skipped for `if __name__ == "__main__":`.
- **Known limitations**: Mutating a `while` condition can create an infinite loop, which MutaSnap handles via the per-mutant timeout (classified as `killed`).

## 6. Integer constants (`int`)

- **Original syntax**: `0` or `1`
- **Mutated syntax**: `1` or `0`
- **Why useful**: Catches untested default values, zero/one flags, and base-case indices.
- **Minimal example**:
  ```python
  # Original
  def total_price(price, qty, discount=0):
      ...

  # Mutated
  def total_price(price, qty, discount=1):
      ...
  ```
- **Exclusions**: `bool` constants (`True`/`False`, which subclass `int` in Python) are handled by the Boolean constants operator, not here. Annotations and `__main__` guards are excluded.
- **Known limitations**: Other integer literals (such as `2`, `10`, `100`) and floats (`0.9`) are not mutated.

## 7. Boolean constants (`bool`)

- **Original syntax**: `True` or `False`
- **Mutated syntax**: `False` or `True`
- **Why useful**: Verifies that boolean flags and return values are asserted accurately.
- **Minimal example**:
  ```python
  # Original
  return True

  # Mutated
  return False
  ```
- **Exclusions**: Annotations, docstrings, and `if __name__ == "__main__":` blocks.
- **Known limitations**: Only literal `True`/`False` (`ast.Constant(bool)`) are mutated.

## 8. Return-to-None (`ret_none`)

- **Original syntax**: `return <expr>`
- **Mutated syntax**: `return None`
- **Why useful**: Catches tests that call a function for side effects or coverage without checking its return value.
- **Minimal example**:
  ```python
  # Original
  return points + 10

  # Mutated
  return None
  ```
- **Exclusions**: Bare `return` (`node.value is None`) and `return None` (`ast.Constant(None)`) are skipped.
- **Known limitations**: `yield` and `yield from` expressions are not mutated.

## 9. Statement deletion (`del_stmt`)

- **Original syntax**: Assignment (`x = ...`), augmented assignment (`x += ...`), or call-expression statement (`func(...)`)
- **Mutated syntax**: `pass`
- **Why useful**: Verifies that side effects and intermediate state updates are actually observed by tests.
- **Minimal example**:
  ```python
  # Original
  total = total * 0.9

  # Mutated
  pass
  ```
- **Exclusions**: Docstrings (`ast.Expr(ast.Constant(str))`) are not `ast.Call` and are also explicitly excluded; `AnnAssign` (`x: int = 5`) is not targeted; statements inside `if __name__ == "__main__":` are excluded.
- **Known limitations**: Deleting a statement removes the entire statement, so multi-line calls or assignments are replaced by a single `pass`.
