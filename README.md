# Exisosgrafy

**A graphical equation editor in Python that returns the formula as Python source code.**

Exisosgrafy lets you compose mathematics visually, in the manner of MathType, by clicking templates
(fractions, radicals, integrals, sums, products, matrices, systems) and filling their slots. The
program returns the same formula as a Python expression string, in three dialects:

| Dialect | Example output for √((x² + 1)/2) |
|---|---|
| `math` (standard library) | `math.sqrt((x ** 2 + 1) / 2)` |
| NumPy | `np.sqrt((x ** 2 + 1) / 2)` |
| SymPy | `sp.sqrt((x ** 2 + 1) / 2)` |

The same expression tree is exported to **LaTeX, MathML, OMML (Word), Typst, UnicodeMath** and
**spoken text**, and drawn as **SVG, PDF, EPS, PNG or GIF**.

![Main window](paper/figures/fig2_interface.png)

## Features

- **WYSIWYG templates** on themed palettes: stacked, skewed, linear and continued fractions;
  scripts and prescripts; square and n-th roots; single, double, triple, contour, surface and volume
  integrals; sums, products, coproducts, indexed unions and intersections; limits, derivatives and
  partial derivatives; stretchy delimiters; m × n matrices (five delimiter styles, augmentation
  divider), tensors and aligned systems.
- **1,382 symbols** in a searchable catalogue: Greek letters and variants, arrows, set and logic
  operators, letter-like symbols (ℏ, ℓ, ℘, ∇, ∂), calligraphic, Fraktur and double-struck alphabets.
- **Python export with minimal, verified parentheses**, checked with `ast.parse`. The generated code is
  *executed* in the tests and compared with an independent mpmath oracle (see *Verification*).
  Arrays follow declared shapes (matrix product, transpose, inverse, determinant, cross product).
  A **loss report** classifies what a target cannot keep as typographic, convention or semantic;
  a semantic loss stops the export unless you allow it. `±` produces both branches.
- **LaTeX/TeX input**: type or paste LaTeX and it becomes an editable tree (exact round trip).
- **Recursive regular-polygon annotations**: surround any symbol with satellites on a polygon with any
  number of vertices; any satellite can itself carry a polygon.
- **Crossing strokes** (vertical, horizontal, rising, falling; short, medium, long) and **16 over/under
  marks** (vector, bar, double bar, hat, tilde, dots, braces, arrows, underlines) on any symbol.
- **Pixel-matrix glyph editor** for new symbols, with independent grid width and height.
- **Chemistry toolbar**: interactive periodic table (118 elements), formulas, charges, states,
  coefficients, reaction and equilibrium arrows, exact balancing, mhchem export.
- **Arabic notation**: right-to-left layout, mirrored operators, Arabic-Indic digits.
- **Formatting**: automatic math typography (STIX fonts), colour, weight and size per node.
- **Accessibility**: structured MathML and spoken text for screen readers.

## Scope and status

Everything listed under *Features* is implemented and tested in version 1.1.0. Handwriting/OCR input,
add-ins for Word, PowerPoint, Google Docs/Slides, Moodle and Canvas, and browser-based accessibility
(ARIA) are **planned, not implemented**. The software has not been evaluated in a user study.

## Installation

Python 3.10 or newer.

```bash
git clone https://github.com/paamjr1967/exisosgrafy.git
cd exisosgrafy
pip install -e ".[science]"        # matplotlib, numpy, pillow + scipy, sympy
```

Tkinter is part of the standard Python installers for Windows and macOS. On Debian/Ubuntu install it
with `sudo apt install python3-tk`.

## Usage

### Graphical editor

```bash
exisosgrafy            # or: python -m exg
```

Click a template, type numbers or names in the canvas (or in the *Atom* field), press **Tab** to move
to the next empty slot and read the result in the *Python* tab. Click any part of the formula to
select it. Main shortcuts:

| Keys | Action | Keys | Action |
|---|---|---|---|
| `/` | Fraction with the selection as numerator | `Ctrl+R` | Square root |
| `^` / `_` | Superscript / subscript | `Ctrl+I` | Definite integral |
| `Ctrl+S` | Sum | `Ctrl+M` | 2 × 2 matrix |
| `Tab` / `Shift+Tab` | Next / previous empty slot | `↑` | Select parent |
| `Ctrl+Z` / `Ctrl+Y` | Undo / redo | `Ctrl+E` | Copy the Python export |
| `Backspace` | Empty the selected slot | `Ctrl+Shift+C` | Copy LaTeX |

### Library

```python
from exg import Editor, N, parse_latex, to_python, to_latex
from exg.render import export_image

ed = Editor()
for template in ("sqrt", "frac", "add", "pow"):
    ed.apply(template)
for leaf in (N("sym", text="x"), N("num", text="2"), N("num", text="1"), N("num", text="2")):
    ed.put(leaf)
print(to_python(ed.root)[0])          # math.sqrt((x ** 2 + 1) / 2)

u = parse_latex(r"\int_{0}^{\pi} \frac{\sin(x \, t)}{\sqrt{1 + t^{2}}} \,\mathrm{d}t")
print(to_python(u)[0])                # scipy.integrate.quad(lambda t: ..., 0, math.pi)[0]
print(to_python(u, "sympy")[0])       # sp.Integral(sp.sin(x * t) / sp.sqrt(1 + t ** 2), (t, 0, sp.pi))
export_image(u, "u.svg")              # .pdf .eps .png .gif

# arrays: declare shapes, get matrix semantics
A = parse_latex(r"A^{-1} B^{T}")
print(to_python(A, "numpy", shapes={"A": (2, 2), "B": (2, 2)})[0])   # np.linalg.inv(A) @ B.T

# semantic loss is refused unless allowed
src, prologue, report = to_python(tree, strict=False)   # report entries have .severity
```

More examples are in [`examples/`](examples).

## Tests and reproducibility

```bash
pip install -e ".[test]"
python -m pytest                  # about 2,100 tests, seconds to a minute
python paper/figures.py           # regenerates the figures of the article
python paper/verify.py            # full run reported in the article (writes paper/results.json)
```

The interface logic is in `exg/gui/controller.py` and is tested without a display; the Tkinter view is
exercised against a stand-in toolkit, so the tests also run on headless CI machines.

## Repository layout

```
exg/            core package: tree and registry (core, specs), layout and rendering,
                Python and markup exporters, LaTeX parser, chemistry, glyphs, symbols
exg/gui/        controller (toolkit-independent) and Tkinter window
tests/          pytest suite
examples/       runnable scripts for the examples of the article
paper/          verification script (writes results.json), v1.0.0 baseline
docs/           user manual and developer guide
```

## Documentation

- [User manual](docs/manual.md)
- [Developer guide: adding a template](docs/developer_guide.md)
- [Semantics of the Python export](docs/export_semantics.md): shapes, conventions, loss policy, edge cases
- [Extended notation](docs/extended_notation.md): polygons, strokes, glyphs, chemistry, right-to-left, catalogue
- [Verification](docs/verification.md): what is compared with what, and known limits

## How to cite

If you use Exisosgrafy, please cite the software article (see [`CITATION.cff`](CITATION.cff)):

> Magalhães GMA, Magalhães PHMA, Magalhães ALMA, Magalhães Júnior PAA. Exisosgrafy: A registry-driven
> graphical equation editor in Python that converts visual mathematics into executable source code.

## Licence and support

MIT Licence (see [`LICENSE`](LICENSE)). Questions and bug reports: open an issue or write to
pamerico@pucminas.br.

## Acknowledgements

PUC Minas, CNPq, FAPEMIG and CAPES (Finance Code 001).
