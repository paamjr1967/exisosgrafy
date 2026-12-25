"""Regenerates the figures of the article from the package (run paper/verify.py first for the results figure).

The window figure (fig2_interface.png) is a composite of two screenshots and is not generated here."""
import json, math, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, FancyArrowPatch
from PIL import Image
from exg import *
from exg.parse_latex import parse_latex as P
from exg.layout import render_tree, polygon_radius
from exg.render import draw_box
from exg import glyphs, chem

TEAL, INK, GREY, LIGHT = "#2a6f73", "#1b1b1b", "#6b7b80", "#e8f1f1"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
OUT = str(HERE / "figures") + "/"
(HERE / "figures").mkdir(exist_ok=True)


def put(ax, node, x, y, size=20, anchor="c", **kw):
    """Draw a rendered expression on a data-coordinate axes (1 unit = 1 pt)."""
    b = render_tree(node, size=size, **kw)
    dx = {"c": -b.w / 2, "l": 0, "r": -b.w}[anchor]
    draw_box(ax, b, x + dx, y)
    return b


def canvas(w, h, figw):
    fig = plt.figure(figsize=(figw, figw * h / w), dpi=300)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w); ax.set_ylim(0, h); ax.set_aspect("equal"); ax.axis("off")
    return fig, ax


def card(ax, x, y, w, h, title, lines, fc=LIGHT, ec=TEAL, tsize=10, lsize=8, step=21):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=8", fc=fc, ec=ec, lw=1.2))
    ax.text(x + w / 2, y + h - 20, title, ha="center", va="center", fontsize=tsize, weight="bold", color=INK)
    for i, ln in enumerate(lines):
        ax.text(x + w / 2, y + h - 46 - i * step, ln, ha="center", va="center", fontsize=lsize, color="#33474b")


def arrow(ax, x0, y0, x1, y1, text=None, color=TEAL, rad=0.0):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=12, lw=1.3, color=color,
                                 connectionstyle=f"arc3,rad={rad}"))
    if text:
        ax.text((x0 + x1) / 2, (y0 + y1) / 2 + 8, text, ha="center", fontsize=8, color=GREY, style="italic")


# ------------------------------------------------------------------ Fig. 1 architecture
def fig_architecture():
    fig, ax = canvas(1000, 500, 7.2)
    ax.set_ylim(20, 500)
    card(ax, 10, 275, 195, 215, "Input", ["templates and palettes", "keyboard shortcuts", "LaTeX / TeX parser", "chemistry toolbar",
         "pixel glyph editor"])
    card(ax, 255, 365, 195, 125, "Command layer", ["selection path", "atomic template apply", "undo / redo", "validation guard"])
    card(ax, 255, 200, 195, 125, "Expression tree", ["immutable and typed", "explicit holes", "registry of 90 kinds"], fc="#d6eaea")
    card(ax, 545, 365, 215, 125, "Layout engine", ["TeX box model", "stretchy delimiters", "decorations, RTL mirror", "hit region per path"])
    card(ax, 545, 200, 215, 125, "Exporters", ["Python (three dialects)", "LaTeX, MathML, OMML", "Typst, UnicodeMath, speech"], lsize=7.6)
    card(ax, 810, 365, 180, 125, "Renderers", ["Tkinter canvas", "SVG, PDF, EPS", "PNG, GIF"])
    card(ax, 810, 200, 180, 125, "Loss policy", ["typographic: reported", "convention: reported", "semantic: refused"], fc="#fbeede", ec="#c27a1a", lsize=7.6)
    card(ax, 255, 25, 735, 125, "Verification (tests/, paper/verify.py)", ["independent mpmath oracle: execution of the math, NumPy and SymPy targets",
         "scalar and array trees, 40 edge cases, all 90 kinds, LaTeX fixed point, XML well-formedness",
         "right-to-left mirroring is an involution; comparison with SymPy parse_latex"], fc="#f4f6f6", ec=GREY, lsize=7.4, step=19)
    arrow(ax, 205, 400, 255, 440)
    arrow(ax, 352, 365, 352, 325)
    arrow(ax, 450, 285, 545, 285)
    arrow(ax, 450, 320, 545, 385)
    arrow(ax, 760, 440, 810, 440)
    arrow(ax, 760, 262, 810, 262)
    arrow(ax, 545, 415, 450, 415, color=GREY)
    ax.text(497, 428, "hit test", fontsize=7, color=GREY, style="italic", ha="center")
    arrow(ax, 352, 200, 352, 150, color=GREY)
    fig.savefig(OUT + "fig1_architecture.png"); plt.close(fig)


# ------------------------------------------------------------------ Fig. 2 interface
def fig_interface():
    fig = plt.figure(figsize=(7.2, 6.4), dpi=300)
    a1 = fig.add_axes([0.0, 0.62, 1.0, 0.335])
    a1.imshow(Image.open(HERE / "assets" / "v0.1_screenshot.png")); a1.axis("off")
    a1.set_title("(a) Scalar front end (Tkinter), first release", fontsize=9.5, loc="left", color=INK)
    ax = fig.add_axes([0.0, 0.0, 1.0, 0.6])
    W, H = 1000, 600
    ax.set_xlim(0, W); ax.set_ylim(0, H); ax.set_aspect("equal"); ax.axis("off")
    ax.set_title("(b) Extended main window: ribbon tabs, canvas, synchronized outputs", fontsize=9.5, loc="left", color=INK)
    ax.add_patch(Rectangle((5, 5), 990, 590, fc="white", ec="#9aa7aa", lw=1))
    ax.add_patch(Rectangle((5, 560), 990, 35, fc="#eef2f2", ec="#9aa7aa", lw=0.8))
    tabs = ["Templates", "Calculus", "Logic", "Arrays", "Symbols", "Decorate", "Chemistry", "Glyph", "Settings"]
    x = 15
    for i, t in enumerate(tabs):
        w = 8.2 * len(t) + 22
        ax.add_patch(FancyBboxPatch((x, 566), w, 23, boxstyle="round,pad=0,rounding_size=4",
                                    fc=TEAL if i == 1 else "white", ec="#9aa7aa", lw=0.7))
        ax.text(x + w / 2, 577.5, t, ha="center", va="center", fontsize=7.5, color="white" if i == 1 else INK)
        x += w + 6
    tools = [r"\int_{\square}^{\square} \square \,\mathrm{d}\square", r"\oint_{\square}^{\square} \square \,\mathrm{d}\square",
             r"\iint_{\square}^{\square} \square \,\mathrm{d}\square", r"\sum_{\square=\square}^{\square} \square",
             r"\prod_{\square=\square}^{\square} \square", r"\lim_{\square \to \square} \square",
             r"\frac{\partial}{\partial t} \square", r"\sqrt[\square]{\square}"]
    for i, src in enumerate(tools):
        bx = 15 + i * 121
        ax.add_patch(FancyBboxPatch((bx, 478), 112, 76, boxstyle="round,pad=0,rounding_size=5", fc="#f7f9f9", ec="#b7c3c5", lw=0.7))
        b = render_tree(P(src), size=17)
        sc = min(1.0, 100 / b.w)
        draw_box(ax, b, bx + 56 - b.w * sc / 2, 512, scale=sc)
    ax.add_patch(Rectangle((15, 140), 620, 325, fc="white", ec="#b7c3c5", lw=0.8))
    eq = P(r"u(x) = \int_{0}^{\pi} \frac{\sin(x \, t)}{\sqrt{1 + t^{2}}} \,\mathrm{d}t + \sum_{k=1}^{n} \frac{x^{k}}{k!}")
    eq = N("eq", N("sym", text="u"), eq.kids[1])
    b = render_tree(eq, size=21, sel=(1, 0, 2))
    draw_box(ax, b, 325 - b.w / 2, 300)
    ax.text(25, 450, "Canvas (click a slot to select; Tab moves to next hole)", fontsize=7.5, color=GREY)
    ax.text(25, 150, "Selection path: (1, 0, 2)  →  integrand", fontsize=7.5, color=TEAL)
    ax.add_patch(Rectangle((650, 140), 335, 325, fc="#fbfcfc", ec="#b7c3c5", lw=0.8))
    for i, t in enumerate(["Python", "SymPy", "LaTeX", "MathML", "OMML"]):
        ax.add_patch(Rectangle((655 + i * 66, 440), 62, 20, fc=TEAL if i == 0 else "white", ec="#b7c3c5", lw=0.6))
        ax.text(686 + i * 66, 450, t, ha="center", va="center", fontsize=7, color="white" if i == 0 else INK)
    src, head, _ = to_python(eq.kids[1])
    lines = [head.split("\n")[0], head.split("\n")[1], "", "u = (scipy.integrate.quad(", "    lambda t: math.sin(x * t)",
             "    / math.sqrt(1 + t ** 2),", "    0, math.pi)[0]", "  + math.fsum(x ** k", "    / math.factorial(k)",
             "    for k in range(1, n + 1)))"]
    for i, ln in enumerate(lines):
        ax.text(662, 420 - i * 19, ln, family="DejaVu Sans Mono", fontsize=7.2, color=INK)
    ax.text(662, 150, "Loss report: none   |   free names: n, x", fontsize=7.2, color=TEAL)
    ax.add_patch(Rectangle((15, 15), 970, 115, fc="#f4f6f6", ec="#b7c3c5", lw=0.8))
    ax.text(25, 112, "Symbol search:  “arrow”", fontsize=7.5, color=GREY)
    syms = "←↑→↓↔↕↦⇒⇔⟶⟹⇌↼⇀⤳⟼"
    for i, ch in enumerate(syms):
        ax.add_patch(Rectangle((25 + i * 44, 30), 38, 60, fc="white", ec="#c9d3d4", lw=0.6))
        b = render_tree(N("text", text=ch), size=18)
        draw_box(ax, b, 44 + i * 44 - b.w / 2, 52)
    ax.text(745, 112, "Recent equations:", fontsize=7.5, color=GREY)
    b = render_tree(P(r"e^{\mathrm{i} \, \pi} + 1 = 0"), size=16); draw_box(ax, b, 750, 72)
    b = render_tree(P(r"\nabla \cdot \vec{E} = \frac{\rho}{\varepsilon}"), size=16); draw_box(ax, b, 870, 72)
    b = render_tree(P(r"x = \frac{-b \pm \sqrt{b^{2} - 4 \, a \, c}}{2 \, a}"), size=13); draw_box(ax, b, 750, 30)
    fig.savefig(OUT + "fig2_interface.png"); plt.close(fig)


# ------------------------------------------------------------------ Fig. 3 tree and boxes
def fig_tree():
    x, two, one = N("sym", text="x"), N("num", text="2"), N("num", text="1")
    f = N("sqrt", N("frac", N("add", N("pow", x, two), one), two))
    fig = plt.figure(figsize=(7.2, 3.1), dpi=300)
    ax = fig.add_axes([0, 0, 0.52, 1]); ax.set_xlim(0, 520); ax.set_ylim(0, 322); ax.axis("off")
    pos = {(): (260, 280), (0,): (260, 225), (0, 0): (170, 170), (0, 1): (350, 170), (0, 0, 0): (110, 115),
           (0, 0, 1): (230, 115), (0, 0, 0, 0): (60, 60), (0, 0, 0, 1): (160, 60)}
    labels = {(): "sqrt", (0,): "frac", (0, 0): "add", (0, 1): "num 2", (0, 0, 0): "pow", (0, 0, 1): "num 1",
              (0, 0, 0, 0): "sym x", (0, 0, 0, 1): "num 2"}
    for p, (px, py) in pos.items():
        if p:
            qx, qy = pos[p[:-1]]
            ax.plot([px, qx], [py + 12, qy - 12], color="#9fb3b5", lw=1)
    for p, (px, py) in pos.items():
        ax.add_patch(FancyBboxPatch((px - 34, py - 12), 68, 24, boxstyle="round,pad=0,rounding_size=6",
                                    fc="#d6eaea" if len(p) < 4 else "white", ec=TEAL, lw=1))
        ax.text(px, py + 1, labels[p], ha="center", va="center", fontsize=8.5)
        ax.text(px, py - 21, str(p).replace(",)", ")"), ha="center", fontsize=7, color=GREY)
    ax.text(5, 300, "(a) Typed tree with index paths", fontsize=9.5)
    ax2 = fig.add_axes([0.52, 0, 0.48, 1]); ax2.axis("off")
    b = render_tree(f, size=40)
    ax2.set_xlim(-30, b.w + 30); ax2.set_ylim(-b.d - 40, b.a + 45); ax2.set_aspect("equal")
    cols = ["#9fb3b5", "#2a6f73", "#257de0", "#f47230", "#00b894"]
    for p, x0, y0, x1, y1 in b.hits:
        if len(p) <= 4:
            ax2.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec=cols[len(p)], lw=0.9, ls=(0, (3, 2))))
    draw_box(ax2, b)
    ax2.text(-25, b.a + 30, "(b) Laid-out boxes = hit regions (colour = depth)", fontsize=9.5)
    fig.savefig(OUT + "fig3_tree_boxes.png"); plt.close(fig)


# ------------------------------------------------------------------ Fig. 4 template gallery
def fig_gallery():
    items = [
        ("(a) Fractions", r"\frac{a+b}{c} + \cfrac{1}{1+\cfrac{1}{x}} + a / b"),
        ("(b) Scripts and prescripts", r"x_{1}^{2} + T_{i}^{j} + {}_{6}^{14}C"),
        ("(c) Radicals", r"\sqrt{x} + \sqrt[3]{y} + \sqrt[n]{z}"),
        ("(d) Integrals", r"\int_{0}^{1} f \,\mathrm{d}x + \iint_{D}^{} g \,\mathrm{d}A + \oint_{C}^{} h \,\mathrm{d}s"),
        ("(e) N-ary operators", r"\sum_{k=1}^{n} a_{k} + \prod_{j=1}^{m} b_{j} + \coprod_{i=1}^{p} G_{i}"),
        ("(f) Indexed sets", r"\bigcup_{i=1}^{n} A_{i} \setminus \bigcap_{j=1}^{m} B_{j}"),
        ("(g) Limits and derivatives", r"\lim_{x \to 0} \frac{\sin(x)}{x} = \frac{\mathrm{d}}{\mathrm{d}x} \sin(x)"),
        ("(h) Delimiters", r"\left| x \right| + \left\| v \right\| + \left\lfloor y \right\rfloor + \left\lceil z \right\rceil"),
        ("(i) Matrices", r"\begin{bmatrix} 1 & 0 & 0 \\ 0 & 1 & 0 \\ 0 & 0 & 1 \end{bmatrix} \left(\begin{array}{cc|c} 2 & 1 & 5 \\ 1 & -1 & 1 \end{array}\right)"),
        ("(j) Aligned system", r"\begin{cases} 2 \, x + y = 5 \\ x - y = 1 \\ z = 2 \end{cases}"),
        ("(k) Logic and sets", r"\forall x \in \mathbb{R} \colon x^{2} \geq 0 \land \mathbb{N} \subseteq \mathbb{Z}"),
        ("(l) Styled letters", r"\alpha + \Gamma + \mathcal{L} + \mathfrak{R} + \hbar + \ell + \wp + \nabla"),
    ]
    items[3] = ("(d) Integrals", r"\int_{0}^{1} f \,\mathrm{d}x + \iint_{D}^{} g \,\mathrm{d}A + \oint_{C}^{} h \,\mathrm{d}s")
    fig, axes = plt.subplots(6, 2, figsize=(7.2, 7.4), dpi=300)
    for ax, (lab, src) in zip(axes.flat, items):
        n = P(src)
        b = render_tree(n, size=16)
        ax.set_xlim(-8, 300); ax.set_ylim(-50, 58); ax.set_aspect("equal"); ax.axis("off")
        sc = min(1.0, 290 / b.w, 84 / (b.a + b.d))
        draw_box(ax, b, 4, -4 - (b.a - b.d) / 2 * sc, scale=sc)
        ax.text(-6, 57, lab, fontsize=8.5, color=TEAL, va="top")
    fig.subplots_adjust(left=0.02, right=0.98, top=0.99, bottom=0.01, hspace=0.02, wspace=0.05)
    fig.savefig(OUT + "fig4_gallery.png"); plt.close(fig)


# ------------------------------------------------------------------ Fig. 5 decorations
def fig_decorations():
    fig = plt.figure(figsize=(7.2, 4.6), dpi=300)
    ax = fig.add_axes([0, 0.0, 0.42, 1]); ax.axis("off")
    s = lambda c: N("sym", text=c)
    inner = N("polygon", s("q"), s("r"), s("u"), s("v"), n=3, rot=0)
    mid = N("polygon", N("sym", text="b"), inner, N("const", text="pi"), s("c"), s("d"), n=4, rot=0)
    deep = N("polygon", N("sym", text="X"), mid, s("e"), s("f"), N("num", text="2"), s("g"), s("h"), n=6, rot=0, scale=0.7)
    b = render_tree(deep, size=30)
    ax.set_xlim(-10, b.w + 10); ax.set_ylim(-b.d - 30, b.a + 40); ax.set_aspect("equal")
    draw_box(ax, b)
    ax.text(0, b.a + 25, "(a) Recursive polygons (n = 6 → 4 → 3)", fontsize=9)
    ax2 = fig.add_axes([0.44, 0.5, 0.56, 0.5]); ax2.axis("off")
    ax2.set_xlim(0, 400); ax2.set_ylim(0, 200); ax2.set_aspect("equal")
    ax2.text(0, 190, "(b) Crossing strokes: 4 directions × 3 lengths", fontsize=9)
    names = {"v": "vertical", "h": "horizontal", "r": "rising", "f": "falling"}
    for j, ln in enumerate("SML"):
        ax2.text(10, 135 - j * 50, {"S": "short", "M": "medium", "L": "long"}[ln], fontsize=8, color=GREY, va="center")
    for i, d in enumerate("vhrf"):
        ax2.text(110 + i * 75, 170, names[d], fontsize=8, color=GREY, ha="center")
        for j, ln in enumerate("SML"):
            put(ax2, N("strike", N("sym", text="A"), dir=d, len=ln), 110 + i * 75, 128 - j * 50, size=26)
    ax3 = fig.add_axes([0.44, 0.0, 0.56, 0.48]); ax3.axis("off")
    ax3.set_xlim(0, 400); ax3.set_ylim(0, 190); ax3.set_aspect("equal")
    ax3.text(0, 180, "(c) Over/under marks on any symbol", fontsize=9)
    kinds = [("vec", "v"), ("bar", "x"), ("dbar", "x"), ("hat", "y"), ("tilde", "w"), ("dot", "q"), ("ddot", "q"),
             ("dddot", "q"), ("check", "c"), ("breve", "u"), ("oarrow", "AB"), ("larrow", "AB"), ("obrace", "abc"),
             ("ubrace", "abc"), ("ubar", "x"), ("udbar", "x")]
    for i, (k, base) in enumerate(kinds):
        cx, cy = 35 + (i % 8) * 47, 115 - (i // 8) * 75
        put(ax3, N("accent", N("sym", text=base), kind=k), cx, cy, size=22)
        ax3.text(cx, cy - 32, k, fontsize=6.5, color=GREY, ha="center")
    fig.savefig(OUT + "fig5_decorations.png"); plt.close(fig)


# ------------------------------------------------------------------ Fig. 6 pixel glyph
def fig_glyph():
    g = glyphs.from_strings(["###...###", "###...###", ".#######.", "...###...", "...###...", ".#######.", "###...###", "###...###"])
    glyphs.define("bowtie", g)
    fig = plt.figure(figsize=(7.2, 2.7), dpi=300)
    titles = ["(a) Editor grid 9 \u00d7 8", "(b) Horizontal runs", "(c) Vertical runs", "(d) Merged rectangles"]
    covers = [None, glyphs.horizontal_runs(g), glyphs.vertical_runs(g), glyphs.greedy_rectangles(g)]
    pal = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#7a5af8", "#c0392b", "#2a6f73", "#555"]
    for k in range(4):
        ax = fig.add_axes([0.01 + k * 0.165, 0.12, 0.155, 0.7]); ax.axis("off")
        ax.set_xlim(-0.5, 9.5); ax.set_ylim(-0.5, 8.5); ax.set_aspect("equal")
        for y in range(8):
            for x in range(9):
                ax.add_patch(Rectangle((x, 7 - y), 1, 1, fc="white", ec="#c9d3d4", lw=0.5))
        if k == 0:
            for y, row in enumerate(g):
                for x, v in enumerate(row):
                    if v:
                        ax.add_patch(Rectangle((x, 7 - y), 1, 1, fc=TEAL, ec="white", lw=0.5))
        else:
            for i, (x, y, w, h) in enumerate(covers[k]):
                ax.add_patch(Rectangle((x + 0.06, 8 - y - h + 0.06), w - 0.12, h - 0.12, fc=pal[i % len(pal)], ec="none", alpha=0.9))
        n_r = f"\n{sum(map(sum, g))} pixels" if k == 0 else f"\n{len(covers[k])} rectangles"
        ax.set_title(titles[k] + n_r, fontsize=7.4, pad=3)
    ax = fig.add_axes([0.68, 0.05, 0.32, 0.85]); ax.axis("off")
    eq = N("eq", N("subs", N("glyph", text="bowtie"), N("sym", text="i")),
           N("add", N("pow", N("glyph", text="bowtie"), N("num", text="2")), N("sym", text="x")))
    b = render_tree(eq, size=24)
    ax.set_xlim(-5, b.w + 5); ax.set_ylim(-60, 50); ax.set_aspect("equal")
    draw_box(ax, b, 0, 0)
    ax.text(0, 40, "(e) Glyph inside an equation", fontsize=7.6)
    ax.text(0, -35, "binding: compass → c", fontsize=7, color=TEAL)
    src, _, _ = to_python(eq, bindings={"bowtie": "c"})
    ax.text(0, -52, src, fontsize=7, family="DejaVu Sans Mono")
    fig.savefig(OUT + "fig6_glyph.png"); plt.close(fig)


# ------------------------------------------------------------------ Fig. 7 chemistry
def fig_chem():
    fig = plt.figure(figsize=(7.2, 4.9), dpi=300)
    ax = fig.add_axes([0.0, 0.36, 1.0, 0.64]); ax.axis("off")
    ax.set_xlim(0, 19.2); ax.set_ylim(-0.4, 10.4); ax.set_aspect("equal")
    colors = {"s": "#cfe3f7", "p": "#d7efe6", "d": "#fde3cf", "f": "#f7dbe8"}
    for z, sym in enumerate(chem.SYMBOLS, start=1):
        r, c, blk = chem.position(z)
        yy = 10 - r if r <= 7 else 10 - r - 0.4
        xx = c - 1 + (0.6 if r > 7 else 0) + 0.1
        ax.add_patch(Rectangle((xx, yy), 0.94, 0.94, fc=colors[blk], ec="#8fa3a6", lw=0.5))
        ax.text(xx + 0.47, yy + 0.42, sym, ha="center", va="center", fontsize=6.2, weight="bold" if sym in ("Fe", "O") else None)
        ax.text(xx + 0.08, yy + 0.8, str(z), fontsize=3.4, color=GREY, va="center")
    for z in (26, 8):
        r, c, _ = chem.position(z)
        ax.add_patch(Rectangle((c - 1 + 0.1, 10 - r), 0.94, 0.94, fill=False, ec="#c0392b", lw=1.3))
    for i, (k, lab) in enumerate([("s", "s-block"), ("p", "p-block"), ("d", "d-block"), ("f", "f-block")]):
        ax.add_patch(Rectangle((3.5 + i * 2.3, 8.25), 0.5, 0.5, fc=colors[k], ec="#8fa3a6", lw=0.5))
        ax.text(4.1 + i * 2.3, 8.5, lab, fontsize=6.5, va="center")
    ax.text(0.1, 10.15, "(a) Interactive periodic table (118 elements, IUPAC symbols); click inserts an element node",
            fontsize=8.5, va="center")
    ax2 = fig.add_axes([0.0, 0.0, 1.0, 0.36]); ax2.axis("off")
    ax2.set_xlim(0, 1000); ax2.set_ylim(0, 360); ax2.set_aspect("equal")
    ax2.text(5, 345, "(b) Reaction templates, balancing and export", fontsize=8.5)
    r1 = chem.parse_reaction("KMnO4 + HCl -> KCl + MnCl2 + H2O + Cl2")
    co, _, _ = chem.balance(r1)
    put(ax2, r1, 10, 285, size=23, anchor="l")
    ax2.text(990, 290, "typed", fontsize=7, color=GREY, ha="right")
    put(ax2, chem.with_coefficients(r1, co), 10, 222, size=23, anchor="l")
    ax2.text(990, 230, "balanced", fontsize=7, color=TEAL, ha="right")
    r2 = chem.parse_reaction("MnO4^- + Fe^2+ + H^+ -> Mn^2+ + Fe^3+ + H2O")
    put(ax2, chem.with_coefficients(r2, chem.balance(r2)[0]), 10, 157, size=23, anchor="l")
    ax2.text(990, 165, "ionic, charge balanced", fontsize=7, color=TEAL, ha="right")
    put(ax2, chem.parse_reaction("N2(g) + 3H2(g) <=> 2NH3(g)"), 10, 92, size=23, anchor="l")
    ax2.text(990, 100, "equilibrium, states", fontsize=7, color=GREY, ha="right")
    ax2.text(10, 30, to_python(chem.with_coefficients(r1, co))[0], fontsize=6.6, family="DejaVu Sans Mono", color=INK)
    fig.savefig(OUT + "fig7_chemistry.png"); plt.close(fig)


# ------------------------------------------------------------------ Fig. 8 Arabic
def fig_arabic():
    t = N("eq", N("sym", text="ص"), N("add", N("sum", N("sym", text="س"), N("num", text="1"), N("num", text="10"),
          N("frac", N("pow", N("sym", text="س"), N("num", text="2")), N("num", text="3"))),
          N("sqrt", N("add", N("sym", text="ع"), N("num", text="25")))))
    fig = plt.figure(figsize=(7.2, 2.0), dpi=300)
    for k, (rtl, dig, title) in enumerate([(False, "western", "(a) Left-to-right, Western digits"),
                                            (True, "arabic", "(b) Right-to-left, mirrored operators, Arabic-Indic digits")]):
        ax = fig.add_axes([k * 0.5, 0, 0.5, 0.86]); ax.axis("off")
        b = render_tree(t, size=22, rtl=rtl, digits=dig)
        ax.set_xlim(-10, b.w + 10); ax.set_ylim(-b.d - 8, b.a + 8); ax.set_aspect("equal")
        draw_box(ax, b)
        ax.set_title(title, fontsize=8.5)
    fig.savefig(OUT + "fig8_arabic.png"); plt.close(fig)


# ------------------------------------------------------------------ Fig. 9 verification
def fig_results():
    res = json.load(open(HERE / "results.json"))
    base = json.load(open(HERE / "baseline_v1.0.0.json"))
    cp = res["parse_latex_comparison"]
    fig = plt.figure(figsize=(7.2, 3.7), dpi=300)
    OK, NO, BAD, GR = "#2a6f73", "#d98e2b", "#b5382f", "#aab4b7"
    # (a) execution against the oracle: 800 scalar and 800 array trees, v1.0.0 versus v1.1.0
    ax = fig.add_axes([0.14, 0.15, 0.33, 0.72])
    rows = []
    for kind, new, old in (("scalar", res["oracle_scalar"], base["scalar"]), ("array", res["oracle_array"], base["array"])):
        for d in ("math", "numpy", "sympy"):
            n_ = new[d]; o_ = old[d]
            rows.append((f"{kind} {d}", o_.get("mismatch", 0), n_.get("mismatch", 0)))
    ys = list(range(len(rows)))[::-1]
    h = 0.34
    for y, (lab, o, n) in zip(ys, rows):
        ax.barh(y + h / 2, o, height=h, color=BAD)
        ax.barh(y - h / 2, n, height=h, color=OK)
        ax.text(o + 8, y + h / 2, str(o), va="center", fontsize=6.5)
        ax.text(n + 8, y - h / 2, str(n), va="center", fontsize=6.5)
    ax.set_yticks(ys); ax.set_yticklabels([r[0] for r in rows], fontsize=7)
    ax.set_xlim(0, 800); ax.set_xlabel("trees whose generated code disagrees with the oracle (of 800)", fontsize=7)
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=BAD), plt.Rectangle((0, 0), 1, 1, color=OK)], ["version 1.0.0", "version 1.1.0"],
              fontsize=6.5, frameon=False, loc="lower right")
    for sp_ in ("top", "right"):
        ax.spines[sp_].set_visible(False)
    ax.tick_params(labelsize=7); fig.text(0.01, 0.95, "(a) Execution against the oracle", fontsize=8.5)
    # (b) SymPy parse_latex versus the exporter on the same trees
    ax1 = fig.add_axes([0.64, 0.55, 0.34, 0.24])
    keys = [("agree", "agrees", OK), ("unparsed", "parser error", NO), ("unmapped_symbol", "symbol left unresolved", GR), ("silent_error", "different value", BAD)]
    for y, (lab, d) in zip((2, 1, 0), (("parse_latex, as written", cp["parse_latex_as_written"]),
                                       ("parse_latex, cleaned", cp["parse_latex_normalised"]),
                                       ("Exisosgrafy, SymPy", {"agree": cp["exisosgrafy_sympy"]["agree"], "rejected": cp["exisosgrafy_sympy"].get("rejected", 0)}))):
        tot = sum(v for k, v in d.items() if k in ("agree", "unparsed", "unmapped_symbol", "silent_error", "rejected"))
        left = 0
        for k, name, col in keys + [("rejected", "refused", "#6a5acd")]:
            v = d.get(k, 0)
            if v:
                ax1.barh(y, 100 * v / tot, left=left, color=col, height=0.62)
                if 100 * v / tot > 9:
                    ax1.text(left + 50 * v / tot, y, f"{100 * v / tot:.0f}", ha="center", va="center", fontsize=6.5, color="white")
                left += 100 * v / tot
    ax1.set_yticks([2, 1, 0]); ax1.set_yticklabels(["parse_latex,\nas written", "parse_latex,\ncleaned", "Exisosgrafy,\nSymPy target"], fontsize=6.5)
    ax1.set_xlim(0, 100); ax1.set_xlabel("share of evaluable trees (%)", fontsize=7)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for _, _, c in keys] + [plt.Rectangle((0, 0), 1, 1, color="#6a5acd")]
    ax1.legend(handles, [n for _, n, _ in keys] + ["refused"], fontsize=6, frameon=False, ncol=3, loc="lower left", bbox_to_anchor=(-0.55, 1.0))
    for sp_ in ("top", "right"):
        ax1.spines[sp_].set_visible(False)
    ax1.tick_params(labelsize=6.5)
    fig.text(0.54, 0.95, "(b) LaTeX into SymPy, same trees", fontsize=8.5)
    # (c) cost
    ax2 = fig.add_axes([0.64, 0.12, 0.30, 0.25])
    t = res["timing"]
    xs = [r["nodes"] for r in t]
    for lab, key, col in (("layout", "layout_ms", "#257de0"), ("Python", "python_ms", "#f47230"), ("LaTeX", "latex_ms", "#00b894")):
        ys2 = [r[key] for r in t]
        ax2.plot(xs, ys2, color=col, lw=1.8, marker="o", ms=3, label=lab)
        ax2.text(xs[-1] * 1.1, ys2[-1], lab, color=INK, fontsize=6.5, va="center")
    ax2.set_xscale("log"); ax2.set_yscale("log"); ax2.set_xlim(8, 3000)
    ax2.set_xlabel("expression size (nodes)", fontsize=7); ax2.set_ylabel("median ms", fontsize=7)
    ax2.grid(True, which="major", color="#e3e8e9", lw=0.6)
    for sp_ in ("top", "right"):
        ax2.spines[sp_].set_visible(False)
    ax2.tick_params(labelsize=6.5)
    fig.text(0.54, 0.43, "(c) Cost of one edit", fontsize=8.5)
    fig.savefig(OUT + "fig9_results.png"); plt.close(fig)




if __name__ == "__main__":
    for f in sys.argv[1:] or ["architecture", "tree", "gallery", "decorations", "glyph", "chem", "arabic", "results"]:
        globals()["fig_" + f]()
        print("done", f)
