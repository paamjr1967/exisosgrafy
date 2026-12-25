# Verification

`python paper/verify.py` regenerates `paper/results.json` (about two minutes; needs NumPy, SciPy,
SymPy, mpmath; the SymPy comparison needs `antlr4-python3-runtime`). `python -m pytest` runs the
test suite (about 2,100 tests).

## What is compared with what

* **Independent oracle** (`tests/reference.py`). Interprets a tree with mpmath at 40 digits, with its
  own determinant, inverse, cross product and matrix product. It shares no code with the exporters.
  It raises `Undefined` where the real-valued formula is undefined, and for a relation whose
  operands tie to within 1e-12 (a floating-point answer there depends on rounding noise).
* **Scalar trees** (`tests/semantic_gen.py`): arithmetic, powers, roots, functions, sums, products,
  integrals, relations, logic, floor and ceiling, factorial, absolute value. The generated code of each
  target is executed and compared with the oracle.
* **Array trees**: matrix and tensor literals and declared shapes, all operations of the shape table.
* **Edge cases** (`tests/edge_cases.py`): 40 curated cases, each with the documented result in each
  target.
* **All 90 kinds** (`tests/kinds.py`, `tests/test_all_kinds.py`): layout, LaTeX fixed point (the
  text re-exported from the parsed tree is identical), tree recovery, MathML and OMML well-formedness,
  Typst, UnicodeMath and speech, and export. The four chemistry building blocks `elem`, `csub`,
  `cgroup` and `cterm` have no standalone LaTeX form: they are written as part of their enclosing `\ce{...}`
  and read back as the enclosing molecule, so their trees are recovered only through that molecule.
* **Right-to-left mirroring**: involution on 3,000 random trees, comparing width, ascent, descent,
  drawing operations and hit regions (float tolerance 1e-9).
* **SymPy `parse_latex`**: the same trees are written as LaTeX and parsed by SymPy
  (`tests/compare_parse_latex.py`); the result is evaluated and compared with the oracle.

## Known limits

* A SymPy relation between exact algebraic numbers can take minutes to decide; the harness gives each
  case 10 s and reports the rest as `timeout`, not as agreement.
* Domain behaviour (square root of a negative number, logarithm of zero, division by zero) is a property
  of each target; see `docs/export_semantics.md`.
* The comparison with `parse_latex` measures the interoperability of the LaTeX that the editor writes
  with that parser. It is not a user study.
* The tests that need SymPy, mpmath or SciPy are skipped when the package is missing; CI installs them.

## Baseline

`paper/baseline_v1.0.0.py` runs the same harness against the exporter of version 1.0.0 (tag `v1.0.0`);
`paper/baseline_v1.0.0.json` stores the outcome (800 scalar trees: 31, 91 and 73 trees disagreed with
the oracle in the math, NumPy and SymPy targets; 800 array trees: 684, 480 and 302).
