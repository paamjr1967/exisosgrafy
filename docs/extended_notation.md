# Extended notation, chemistry, right-to-left layout and catalogue

Secondary features, documented here to keep the article short. Every one is part of version 1.1.0 and
is covered by `tests/` (and, for the registry as a whole, `tests/test_all_kinds.py`).

## Registry categories (17) and the ten groups of the article table

| Article group | Registry categories | Kinds |
|---|---|---|
| Atoms and number sets | atom, sets | 6 |
| Arithmetic and fractions | arithmetic, fractions | 11 |
| Scripts and radicals | scripts, radicals | 6 |
| Relations | relations | 19 |
| Logic and sets | logic | 12 |
| Functions and delimiters | functions, delimiters | 8 |
| Calculus and large operators | calculus, large operators | 10 |
| Arrays | arrays | 3 |
| Geometry and decorations | geometry, decorations | 5 |
| Custom glyphs and chemistry | custom, chemistry | 10 |

## Recursive polygon annotations

Satellites sit on the vertices of a regular n-gon (n ≥ 3) around any subtree. Vertex k is at angle
π/2 + φ − 2πk/n. The radius is `max(R0 + ρ + g, (ρ + g/2) / sin(π/n))`, with R0 the bounding radius of
the base, ρ that of the largest satellite and g the gap, so satellites clear the base and each other.
A satellite can itself be a polygon node; each level is drawn at a reduced size. For export, a polygon
without satellites is *typographic*; with satellites it is *semantic* (see the loss policy).

## Strokes and marks

A stroke crosses a symbol in one of four directions with a short, medium or long bar. Sixteen over- and
under-marks are available: vector arrow, bar, double bar, hat, tilde, one to three dots, check,
breve, left and right arrows, over- and under-brace, underline, double underline. On an identifier a
mark exports as a suffix (`x_bar`, `q_ddot`), which the user can rebind.

## Pixel glyphs

A glyph is a binary matrix with a baseline and an advance width. It is drawn as filled rectangles. Three
exact covers are computed (horizontal runs, vertical runs and merged rectangles) and the smallest is
kept. `greedy_rectangles` is a heuristic that merges repeated row runs; it is not claimed to give an
optimal rectangle partition. All three covers reproduce the glyph exactly (checked on 1,000 random
grids in `paper/verify.py`). A glyph is exported to Python only through an explicit binding.

## Chemistry

Interactive periodic table (118 elements), formula, count, group, charge, state, coefficient, side and
reaction nodes. `chem.parse_formula` and `chem.parse_reaction` accept `Fe2(SO4)3`, `SO4^2-(aq)` and
`H2O(l)`, and raise `EditError` (never another exception) on malformed input: more than one caret, an
invalid charge, unbalanced parentheses, a missing or repeated arrow, an empty term. Balancing solves
the element and charge conservation system exactly over the rationals. Export to mhchem
(`SO4^{2-}(aq)`), MathML, OMML and a structured `Reaction`.

## Right-to-left layout

The tree is laid out left to right and the root box is mirrored. Mirroring is an involution; the test
suite checks that it restores size, drawing operations and hit regions of random trees. Digits can be
Western, Arabic-Indic or Eastern Arabic-Indic. Logical operand order is unchanged, so the Python export
is identical in both directions. MathML is written with `dir="rtl"`.

## Symbol catalogue

1,382 symbols from the Unicode blocks used in mathematics whose glyphs the bundled fonts can draw,
searchable by name. No claim is made about a target size: the catalogue is what the fonts provide.

## Keyboard shortcuts

| Keys | Action | Keys | Action |
|---|---|---|---|
| `/` | Fraction with the selection as numerator | `Ctrl+R` | Square root |
| `^` / `_` | Superscript / subscript | `Ctrl+I` | Definite integral |
| `Ctrl+S` | Sum | `Ctrl+M` | Matrix |
| `Tab` / `Shift+Tab` | Next / previous hole | `↑` | Select parent |
| `\` + name | Symbol by LaTeX name | `Ctrl+E` | Copy the Python export |
| `Ctrl+Z` / `Ctrl+Y` | Undo / redo | `Ctrl+Shift+C` | Copy LaTeX |

## Not implemented

Handwriting and optical character recognition, add-ins for Word, PowerPoint, Google Docs and Slides,
Moodle and Canvas, and browser-based accessibility (ARIA) are **planned and not part of this
software**. What exists today for accessibility is structured MathML and a spoken-text export.
