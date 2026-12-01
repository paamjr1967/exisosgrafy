# User manual

## Starting

```bash
exisosgrafy        # after pip install -e .
python -m exg      # equivalent
```

## The main window

| Area | Purpose |
|---|---|
| Ribbon tabs | **Templates** (fractions, scripts, radicals, delimiters, operators, relations), **Calculus** (integrals, n-ary operators, limits, derivatives, functions), **Logic** (sets, logic, quantifiers, lambda), **Arrays** (matrices, systems, tensors), **Symbols** (search over 1,382 symbols, Greek row), **Decorate** (polygons, strokes, marks, colour, bold, prescripts), **Chemistry** (formulas, reactions, balancing, periodic table), **Glyph** (pixel editor), **Settings** (right-to-left, digits, size) |
| Atom and LaTeX fields | Type a number or a name and press Insert, or type LaTeX and press Parse |
| Canvas | The formula drawn by the layout engine; the selection is highlighted; click any part to select it |
| Output tabs | Python, NumPy, SymPy, LaTeX, MathML, OMML, Typst, UnicodeMath, spoken text; **Copy** copies the visible tab |
| Loss report | Presentation that the Python export cannot keep (strokes, satellites, colours, dividers) |
| Footer | Undo, Redo, Delete, Parent, Next hole, Clear, Export image, Remember, recent equations |

## Building a formula

1. Choose a template. It wraps the current selection and moves the focus to the first empty slot.
2. Type digits or letters with the canvas focused; consecutive digits extend the selected number.
3. Press **Tab** to move to the next empty slot, **↑** to select the parent.
4. Read or copy the Python string. The prologue lists imports and the names that must be bound.

## Templates that need parameters

- **Matrix**: rows, columns, delimiter (`p` parentheses, `b` brackets, `v` bars, `V` double bars,
  `B` braces) and an optional divider column for augmented matrices.
- **Polygon**: number of vertices (3–24). Select a satellite and apply another polygon to recurse.
- **Strike**: direction (vertical, horizontal, rising, falling) and length (short, medium, long).
- **Mark**: vec, bar, dbar, hat, tilde, dot, ddot, dddot, check, breve, oarrow, larrow, obrace,
  ubrace, ubar, udbar.

## Chemistry

Type a formula (`Fe2(SO4)3`, `SO4^2-`, `H2O(l)`) or a reaction with `->`, `<-` or `<=>`, then press
**Insert** or **Insert balanced**. The periodic table appends element symbols to the field. The Python
export is a `Reaction(...)` call; import it with `from exg.chem import Reaction` and call
`is_balanced()`.

## Custom glyphs

Open the glyph editor, choose rows and columns, click cells to toggle them, give the glyph an id and,
if it has a computational meaning, a Python binding (for example `c`). The glyph then behaves like any
symbol: it takes scripts, marks and strokes, and it is exported through its binding.

## Right-to-left notation

Tick *Right-to-left* in Settings and choose *arabic* digits. The code export is unchanged because the
logical order of the operands is preserved.

## Exporting images

**Export image** writes SVG, PDF or EPS (vector) or PNG or GIF (300 dpi) according to the file
extension.

## Keyboard shortcuts

| Keys | Action |
|---|---|
| `/`, `^`, `_` | Fraction, superscript, subscript |
| `+`, `-`, `*`, `=` | Sum, difference, product, equation |
| `Ctrl+R`, `Ctrl+I`, `Ctrl+S`, `Ctrl+M` | Root, integral, sum, matrix |
| `Tab`, `Shift+Tab`, `↑`, `Backspace` | Next/previous slot, parent, empty the slot |
| `Ctrl+Z`, `Ctrl+Y` | Undo, redo |
| `Ctrl+E`, `Ctrl+Shift+C` | Copy Python, copy LaTeX |
