# Semantics of the Python export

This page states exactly what the three Python targets do. Every statement is exercised by a test
(`tests/test_targets_execution.py`, `tests/test_review_fixes.py`) and by the edge-case table below,
which `paper/verify.py` regenerates.

## Targets

| Target | Needs | Scalars | Arrays | Large operators |
|---|---|---|---|---|
| `math` | standard library (`scipy` only for integrals) | `float` / `int` | refused (`EditError`) except a bare matrix literal | `math.fsum`, `math.prod`, `scipy.integrate.quad` |
| `numpy` | NumPy (`scipy` for integrals) | NumPy scalars | `np.array`, `@`, `.T`, `np.linalg.inv`, `np.linalg.det` | as `math`, `sum` over a generator |
| `sympy` | SymPy | exact (`sp.Rational`, `sp.Integer`) | `sp.Matrix`, `*`, `.T`, `.inv()` | `sp.Sum`, `sp.Product`, `sp.Integral`, `sp.Limit`, `sp.Derivative` |

## Precedence and parentheses

Each Python operator has a precedence and each slot of a template requires a minimum precedence. A
child is bracketed only if its precedence is lower than its slot requires. Right operands of
left-associative operators require precedence + 1. **Both operands of a comparison require precedence + 1**,
so a comparison is never an unbracketed operand of another comparison and Python's chained
comparison cannot appear by accident: `(pi + 1) < x` keeps its parentheses where the left operand is
itself a comparison (or an additive expression that must not merge with the operator).
`ast.parse` checks every result.

## Arrays and shapes

Shapes come from matrix and tensor literals and from declarations:

```python
to_python(tree, "numpy", shapes={"A": (2, 2), "u": (3, 1)})
```

Undeclared names are scalars, so a superscript `T` is a transpose only when its base has a declared shape (otherwise `A^{T}` is the power `A ** T`). With shapes known:

| Notation | numpy | sympy |
|---|---|---|
| `A B` (product) | `A @ B` | `A * B` |
| `A^T` | `A.T` | `A.T` |
| `A^{-1}` | `np.linalg.inv(A)` | `A.inv()` |
| `A^n`, integer `n` | `np.linalg.matrix_power(A, n)` | `A ** n` |
| `|A|` | `np.linalg.det(A)` | `A.det()` |
| `u · v`, equal-length vectors | inner product | inner product |
| `u × v`, 3-vectors | `np.cross` | `.cross` |
| `A = B` | `np.array_equal(A, B)` | `A == B` |
| `‖u‖` | `np.linalg.norm(u)` | `u.norm()` |

Shape errors (`A + u`, a product of incompatible shapes, the determinant of a non-square matrix,
`|v|` of a vector) raise `EditError` at export time. The `math` dialect refuses array arithmetic
because the standard library has no arrays.

## Numerical conventions

* **Real odd roots.** `\sqrt[n]{x}` with an odd integer literal `n` is the real root: `-2` for
  `\sqrt[3]{-8}` in all three targets. Other indices give the principal root (complex for a negative
  radicand with an even index).
* **Exactness.** The SymPy target keeps exact rationals for closed integer fractions and negative
  integer powers.
* **Approximate equality.** `x ≈ y` is a relative tolerance of 1e-9 (`math.isclose`; `np.isclose(rtol=1e-9, atol=0.0)`;
  `Abs(x - y) <= 1e-9 * Max(Abs(x), Abs(y))` in SymPy) and is reported as a *convention*.
* **Products.** `prod` uses `math.prod` in every target (exact integers; `np.prod` overflows at 25!).
* **Logic.** `and`, `or`, `not` in Python targets; `sp.And`, `sp.Or`, `sp.Not`, `sp.Implies`,
  `sp.Equivalent` in SymPy. In SymPy a relation cannot be an operand of another relation.
* **Bound variables.** A nested operator may not rebind the name of an enclosing one in the SymPy
  target (SymPy identifies symbols by name); the exporter raises `EditError` and asks for a new name.
* **Sup/inf/max/min over a limit** (`limop`) is refused, not approximated.

## Domain errors differ between the targets

These differences come from the targets, not from the exporter; the edge-case table records them.

| Case | math | numpy | sympy |
|---|---|---|---|
| `sqrt(-4)` | `ValueError` | `nan` | `2*I` |
| `ln 0` | `ValueError` | `-inf` | `zoo` |
| `1/0` | `ZeroDivisionError` | `ZeroDivisionError` | `zoo` |
| `cot 0` | `ZeroDivisionError` | `inf` | `zoo` |
| `(-1)!` | `ValueError` | `ValueError` | `zoo` |
| `Σ_{k=3}^{1} k` | `0` | `0` | `-2` (Karr convention) |

## Loss policy

Each report entry has a severity.

| Severity | Meaning | Examples | Behaviour |
|---|---|---|---|
| typographic | the value cannot change | color, size, weight; stroke through a single symbol; polygon without satellites; matrix divider | exported, listed |
| convention | a documented naming or tolerance convention | `x̄` exported as `x_bar` (rebindable); `approx` | exported, listed |
| semantic | content that the base expression does not carry | prescripts (isotopes, tensor indices); angle; stroke through a compound; polygon with satellites; mark on a compound | **refused** in strict mode (default) |

`to_python(tree, strict=False)` exports the base expression and lists the semantic loss anyway. In
the editor, *Settings → Allow semantic loss in Python export* does the same. `SemanticLossError`
is a subclass of `EditError`. `bindings={"x_dot": "sp.diff(x(t), t)"}` replaces a convention-class
name by an expression of the user's choosing.

## Edge cases (generated by `paper/verify.py`)

See `paper/results.json`, key `edge_cases`, for the observed value of each of the 40 cases in each
target.
