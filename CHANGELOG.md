# Changelog

## 1.1.0 (2026-12-25)

Response to peer review. Every item below was found by running the generated code against an
independent oracle (`tests/reference.py`, mpmath at 40 digits) or was reported by the reviewers.

Behaviour changes in the Python exporter
- Array semantics from declared shapes (`to_python(..., shapes={"A": (2, 2)})`) and from matrix/tensor
  literals: matrix product (`@` in NumPy), transpose, inverse, integer matrix power, determinant,
  inner and cross product, `np.array_equal`. Shape errors are reported at export time. The math
  dialect refuses array arithmetic instead of emitting code that fails at run time.
- Real odd roots: `\sqrt[3]{-8}` is -2 in all three targets (v1.0.0: complex in `math`, mismatched in SymPy).
- SymPy target keeps exact arithmetic (`sp.Rational`, `sp.Integer(b) ** -e`) and uses
  `sp.And/Or/Not/Implies/Equivalent` for logic; relation operands of relations are refused.
- `approx` is a relative tolerance (1e-9) in all targets and is reported as a convention.
- `limop` (sup, inf, max, min over a limit) is refused rather than approximated.
- `prod` always uses `math.prod` (NumPy `prod` overflowed 64 bits at 25!).
- NumPy `sec`, `csc`, `cot` are written as `1 / np.cos` and so on; `import math` is added when needed.
- Loss classes: typographic, convention, semantic. Strict mode is the default: a semantic loss raises
  `SemanticLossError`; `strict=False` exports the base expression and lists the loss. The GUI has a
  Settings checkbox and shows counts by class.

Fixes
- `chem.mhchem` wrote `SO4^{2-(aq)}`; now `SO4^{2-}(aq)`. New `chem.from_mhchem` and `\ce{}` parsing.
- `chem.parse_formula`, `parse_reaction` and `count` raise `EditError` (never `StopIteration` or
  `KeyError`) on several carets, invalid charges, missing arrows and unbalanced parentheses.
- `parse_latex` reads `\begin{array}{cc}` without a divider as a plain matrix, reads tensors and `\ce`.
- Removed the duplicate `\int` branch, an unreachable ternary in the emitter and an unused regex.

Verification
- New tests: 90 kinds (layout, LaTeX fixed point, XML well-formedness, other markup, export),
  execution-based comparison with the oracle for scalar and array trees, 40 documented edge cases,
  mirroring involution on 300 random trees, regression tests for every reported defect.
- `paper/verify.py` regenerates `paper/results.json` from these tests.

## 1.0.0 (2026-12-01)

- Declarative registry of 90 node kinds driving templates, layout, hit testing and export.
- Python export in the math, NumPy and SymPy dialects with precedence-aware parentheses, `ast.parse`
  check, loss report and two-branch handling of `±`.
- LaTeX/TeX parser with exact round trip; MathML, OMML, Typst, UnicodeMath and spoken-text exporters.
- Vector and raster rendering (SVG, PDF, EPS, PNG, GIF).
- Recursive regular-polygon annotations, crossing strokes, 16 over/under marks, pixel-matrix glyphs.
- Chemistry toolbar with periodic table, reaction parsing and exact balancing.
- Right-to-left layout with mirrored operators and Arabic-Indic digits.
- Searchable catalogue of 1,382 symbols.
- Tkinter main window built on a toolkit-independent controller.
- Test suite (pytest), verification script and figure script of the article.

## 0.1.0

- Scalar prototype: nine operations, Tkinter canvas and read-only Python field.
