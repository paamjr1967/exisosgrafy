"""Toolkit-independent state of the editor window.

The Tkinter view (``app.py``) only forwards user actions to this class and displays what it
returns, so every behaviour of the window can be tested without a display.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field

from ..core import Node, N, HOLE, Editor, EditError, REGISTRY, get
from ..emit_py import to_python, SemanticLossError
from ..emit_markup import to_latex, to_mathml, omml_document, to_typst, to_unicodemath, to_speech
from ..parse_latex import parse_latex
from ..layout import render_tree, hit_test
from ..symbols import GREEK, LETTERLIKE, build_catalogue, search
from .. import chem, glyphs

NUMBER = re.compile(r"^(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")
GREEK_BY_CHAR = {v: k for k, v in {**GREEK, **LETTERLIKE}.items()}
CONSTANT_WORDS = {"pi": "pi", "π": "pi", "e": None, "inf": "inf", "∞": "inf"}

# ribbon definition: tab -> list of (label, command, attributes)
PALETTES = {
    "Templates": [
        ("a/b", "frac", {}), ("a⁄b", "sfrac", {}), ("a÷b", "ldiv", {}), ("xⁿ", "pow", {}),
        ("xₙ", "subs", {}), ("xₙⁿ", "subsup", {}), ("√", "sqrt", {}), ("ⁿ√", "root", {}),
        ("( )", "paren", {}), ("|x|", "abs", {}), ("‖x‖", "norm", {}), ("⌊x⌋", "floor", {}),
        ("⌈x⌉", "ceil", {}), ("+", "add", {}), ("−", "sub", {}), ("·", "dot", {}),
        ("×", "cross", {}), ("±", "pm", {}), ("−x", "neg", {}), ("=", "eq", {}), ("≠", "ne", {}),
        ("≤", "le", {}), ("≥", "ge", {}), ("≈", "approx", {}), ("n!", "fact", {}),
    ],
    "Calculus": [
        ("∫", "integral", {"kind": "int"}), ("∬", "integral", {"kind": "iint"}),
        ("∭", "integral", {"kind": "iiint"}), ("∮", "integral", {"kind": "oint"}),
        ("∯", "integral", {"kind": "oiint"}), ("∰", "integral", {"kind": "oiiint"}),
        ("∫ dx", "intindef", {}), ("∑", "sum", {}), ("∏", "prod", {}), ("∐", "coprod", {}),
        ("⋃", "bigcup", {}), ("⋂", "bigcap", {}), ("lim", "lim", {}), ("d/dx", "deriv", {}),
        ("∂/∂x", "deriv", {"partial": True}),
        ("sin", "func", {"_text": "sin"}), ("cos", "func", {"_text": "cos"}), ("tan", "func", {"_text": "tan"}),
        ("exp", "func", {"_text": "exp"}), ("ln", "func", {"_text": "ln"}), ("logₓ", "logb", {}),
    ],
    "Logic": [
        ("∈", "in", {}), ("∉", "notin", {}), ("⊂", "subset", {}), ("⊆", "subseteq", {}),
        ("∪", "union", {}), ("∩", "inter", {}), ("∖", "setminus", {}), ("∧", "land", {}),
        ("∨", "lor", {}), ("¬", "lnot", {}), ("⇒", "implies", {}), ("⇔", "iff", {}),
        ("∀", "forall", {}), ("∃", "exists", {}), ("↦", "mapsto", {}), ("∝", "propto", {}),
        ("≡", "equiv", {}), ("⟂", "perp", {}), ("∥", "parallel", {}), ("≅", "cong", {}),
        ("∠", "angle", {}), ("→", "to", {}),
    ],
}
ACCENTS = ["vec", "bar", "dbar", "hat", "tilde", "dot", "ddot", "dddot", "check", "breve", "oarrow",
           "larrow", "obrace", "ubrace", "ubar", "udbar"]
OUTPUT_TABS = ["Python", "NumPy", "SymPy", "LaTeX", "MathML", "OMML", "Typst", "UnicodeMath", "Speech"]


@dataclass
class Settings:
    size: float = 30.0
    rtl: bool = False
    digits: str = "western"
    dpi: int = 110
    allow_loss: bool = False      # False: a semantic loss stops the Python export (strict mode)


@dataclass
class Rendered:
    png: bytes
    box: object
    margin: float
    dpi: int

    def to_box(self, px: float, py: float):
        """Convert a pixel position in the PNG to layout coordinates."""
        k = self.dpi / 72.0
        return px / k - self.margin, (self.box.a + self.margin) - py / k


class Controller:
    def __init__(self):
        self.editor = Editor()
        self.settings = Settings()
        self.bindings: dict = {}
        self.recent: list = []
        self._catalogue = None
        self.last: Rendered | None = None

    # ------------------------------------------------------------ state
    @property
    def root(self) -> Node:
        return self.editor.root

    @property
    def selection(self):
        return self.editor.sel

    def selected(self) -> Node:
        return get(self.root, self.editor.sel)

    # ------------------------------------------------------------ commands
    def apply(self, _kind, **attrs):
        """Apply a palette template; '_text' sets the token (function names)."""
        kind = _kind
        text = attrs.pop("_text", None)
        if kind == "matrix":
            return self.insert_matrix(attrs.get("rows", 2), attrs.get("cols", 2), attrs.get("delim", "p"), attrs.get("aug"))
        if kind == "polygon":
            return self.decorate_polygon(attrs.get("n", 6))
        if kind == "cases":
            return self.insert_cases(attrs.get("rows", 2))
        if REGISTRY[kind].variadic:
            raise EditError(f"{kind} needs a dedicated command")
        self.editor.apply(kind, text=text or "", **attrs)

    def _set(self, path, node, select=None):
        from ..core import replace, first_hole
        root = replace(self.root, path, node)
        self.editor._commit(root, select if select is not None else (first_hole(root, path) or path))

    def atom(self, text: str):
        """Insert a number, identifier, constant or Greek letter typed in the atom field."""
        t = (text or "").strip()
        if not t:
            raise EditError("Type a number or a name")
        if NUMBER.match(t):
            leaf = N("num", text=t)
        elif t in ("pi", "π"):
            leaf = N("const", text="pi")
        elif t in ("inf", "∞"):
            leaf = N("const", text="inf")
        elif t in GREEK_BY_CHAR:
            leaf = N("sym", text=GREEK_BY_CHAR[t])
        elif t.isidentifier():
            leaf = N("sym", text=t)
        else:
            raise EditError(f"{t!r} is neither a number nor a valid name")
        self.editor.put(leaf)

    def atom_extend(self, ch: str):
        """Append a digit or point to the selected number (typing 1, 2 gives 12)."""
        node = self.selected()
        if node.kind != "num":
            return self.atom(ch)
        text = node.text + ch
        if not NUMBER.match(text) and not text.endswith("."):
            raise EditError(f"{text!r} is not a number")
        self._set(self.editor.sel, N("num", text=text), select=self.editor.sel)

    def symbol(self, ch: str):
        """Insert a catalogue symbol: letters become identifiers, others presentational text."""
        if ch in GREEK_BY_CHAR:
            self.editor.put(N("sym", text=GREEK_BY_CHAR[ch]))
        elif ch == "∞":
            self.editor.put(N("const", text="inf"))
        else:
            self.editor.put(N("text", text=ch))

    def latex(self, src: str):
        """Parse LaTeX into the selected slot (the whole formula if nothing is selected)."""
        tree = parse_latex(src)
        self.editor.put(tree)

    def delete(self):
        self._set(self.editor.sel, HOLE, select=self.editor.sel)

    def clear(self):
        self.editor = Editor()

    def undo(self):
        self.editor.undo()

    def redo(self):
        self.editor.redo()

    def select(self, path):
        self.editor.select(path)

    def select_parent(self):
        if self.editor.sel:
            self.editor.select(self.editor.sel[:-1])

    def select_next_hole(self, backwards=False):
        from ..core import holes
        hs = list(holes(self.root))
        if not hs:
            return
        if backwards:
            earlier = [h for h in hs if h < self.editor.sel]
            self.editor.select(earlier[-1] if earlier else hs[-1])
        else:
            later = [h for h in hs if h > self.editor.sel]
            self.editor.select(later[0] if later else hs[0])

    def click(self, px, py):
        """Select the deepest node under a pixel of the last rendered image."""
        if self.last is None:
            return None
        x, y = self.last.to_box(px, py)
        path = hit_test(self.last.box, x, y)
        if path is not None:
            self.editor.select(path)
        return path

    # ------------------------------------------------------------ structured templates
    def insert_matrix(self, rows, cols, delim="p", aug=None):
        if not (1 <= rows <= 12 and 1 <= cols <= 12):
            raise EditError("Matrices are limited to 12 x 12 in the dialog")
        attrs = dict(rows=rows, cols=cols)
        if aug:
            attrs["aug"] = int(aug)
        else:
            attrs["delim"] = delim
        node = N("matrix", *[HOLE] * (rows * cols), **attrs)
        self._set(self.editor.sel, node)

    def insert_tensor(self, shape):
        size = 1
        for s in shape:
            size *= s
        self._set(self.editor.sel, N("tensor", *[HOLE] * size, shape=tuple(shape)))

    def insert_cases(self, rows=2):
        node = N("cases", *[N("eq", HOLE, HOLE) for _ in range(rows)])
        self._set(self.editor.sel, node)

    def decorate_polygon(self, n=6, rot=0.0):
        if n < 3:
            raise EditError("A polygon needs at least three vertices")
        base = self.selected()
        node = N("polygon", base, *[HOLE] * n, n=n, rot=rot)
        self._set(self.editor.sel, node)

    def decorate_strike(self, direction="r", length="M"):
        self._set(self.editor.sel, N("strike", self.selected(), dir=direction, len=length), select=self.editor.sel)

    def decorate_accent(self, kind):
        if kind not in ACCENTS:
            raise EditError(f"Unknown mark {kind}")
        self._set(self.editor.sel, N("accent", self.selected(), kind=kind), select=self.editor.sel)

    def decorate_style(self, color=None, bold=False, scale=1.0):
        attrs = {}
        if color:
            attrs["color"] = color
        if bold:
            attrs["bold"] = True
        if scale != 1.0:
            attrs["scale"] = scale
        self._set(self.editor.sel, N("style", self.selected(), **attrs), select=self.editor.sel)

    def prescripts(self):
        self._set(self.editor.sel, N("presc", self.selected(), HOLE, HOLE))

    # ------------------------------------------------------------ chemistry and glyphs
    def chemistry(self, text, balance=False):
        if any(a in text for a in ("->", "<=>", "<-")):
            node = chem.parse_reaction(text)
            if balance:
                coeffs, _, _ = chem.balance(node)
                node = chem.with_coefficients(node, coeffs)
        else:
            node = chem.parse_formula(text.strip())
        self.editor.put(node)
        return node

    def define_glyph(self, gid, grid, below=0, binding=None):
        if not gid.isidentifier():
            raise EditError("Glyph id must be an identifier")
        glyphs.define(gid, grid, below)
        if binding:
            if not binding.isidentifier():
                raise EditError("Binding must be a Python identifier")
            self.bindings[gid] = binding
        self.editor.put(N("glyph", text=gid))

    # ------------------------------------------------------------ outputs
    def outputs(self):
        """All text outputs plus the loss report and the free names."""
        out, report = {}, []
        for tab, dialect in (("Python", "math"), ("NumPy", "numpy"), ("SymPy", "sympy")):
            try:
                src, head, losses = to_python(self.root, dialect, self.bindings, strict=not self.settings.allow_loss)
                out[tab] = f"{head}\n\n{src}"
                if tab == "Python":
                    report = losses
            except EditError as ex:
                hint = "\n# (Settings > allow semantic loss exports the base expression only)" if isinstance(ex, SemanticLossError) else ""
                out[tab] = f"# not available: {ex}{hint}"
        for tab, fn in (("LaTeX", to_latex), ("MathML", lambda n: to_mathml(n, rtl=self.settings.rtl)),
                        ("OMML", omml_document), ("Typst", to_typst), ("UnicodeMath", to_unicodemath),
                        ("Speech", to_speech)):
            try:
                out[tab] = fn(self.root)
            except Exception as ex:          # markup of incomplete trees is still useful
                out[tab] = f"not available: {ex}"
        return out, report

    def python_source(self):
        return to_python(self.root, "math", self.bindings, strict=not self.settings.allow_loss)[0]

    def remember(self):
        """Store the current formula in the recent list (most recent first, no duplicates)."""
        try:
            tex = to_latex(self.root)
        except Exception:
            return
        if self.root.kind == "hole":
            return
        self.recent = [tex] + [t for t in self.recent if t != tex]
        self.recent = self.recent[:20]

    def restore(self, index):
        self.editor = Editor(parse_latex(self.recent[index]))

    # ------------------------------------------------------------ rendering
    def render(self, margin=8.0) -> Rendered:
        from ..render import figure_for
        import matplotlib.pyplot as plt
        s = self.settings
        box = render_tree(self.root, size=s.size, rtl=s.rtl, digits=s.digits, sel=self.editor.sel)
        fig = figure_for(box, margin=margin, dpi=s.dpi)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=s.dpi, facecolor="white")
        plt.close(fig)
        self.last = Rendered(buf.getvalue(), box, margin, s.dpi)
        return self.last

    def icon(self, kind, attrs=None, text=None, size=13.0, dpi=96):
        """PNG of a template with empty slots, used for palette buttons."""
        from ..render import figure_for
        import matplotlib.pyplot as plt
        spec = REGISTRY[kind]
        node = Node(kind, text or "", tuple([HOLE] * len(spec.slots)), tuple(sorted((attrs or {}).items())))
        box = render_tree(node, size=size)
        fig = figure_for(box, margin=3.0, dpi=dpi)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=dpi, facecolor="white")
        plt.close(fig)
        return buf.getvalue()

    def export_image(self, filename):
        from ..render import export_image
        s = self.settings
        export_image(self.root, filename, size=s.size, rtl=s.rtl, digits=s.digits)

    # ------------------------------------------------------------ symbol search
    def catalogue(self):
        if self._catalogue is None:
            from ..layout import has_glyph
            self._catalogue = build_catalogue(lambda ch: has_glyph(ch, "rm") or has_glyph(ch, "dvs"))
        return self._catalogue

    def find_symbols(self, query, limit=60):
        return search(self.catalogue(), query)[:limit] if query else []
