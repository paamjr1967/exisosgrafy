"""Chemistry toolbar back end: periodic table, formula parser, layout, export and balancing."""
import re
from fractions import Fraction
from math import lcm
from .core import Node, N, EditError, layout_rule
from . import layout as LY

SYMBOLS = ("H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr "
           "Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb "
           "Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf "
           "Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og").split()
Z = {s: i + 1 for i, s in enumerate(SYMBOLS)}


def position(z):
    """(row, column, block) in the 18-column table; f-block rows 8 and 9 sit below."""
    if z == 1:
        return 1, 1, "s"
    if z == 2:
        return 1, 18, "s"
    starts = [(3, 2), (11, 3), (19, 4), (37, 5), (55, 6), (87, 7)]
    for i, (start, period) in enumerate(starts):
        end = starts[i + 1][0] - 1 if i + 1 < len(starts) else 118
        if start <= z <= end:
            k = z - start
            if period <= 3:
                col = k + 1 if k < 2 else k + 11
                return period, col, "s" if k < 2 else "p"
            if period <= 5:
                col = k + 1
                return period, col, "s" if col <= 2 else ("d" if col <= 12 else "p")
            if k < 2:
                return period, k + 1, "s"
            if 2 <= k <= 16:
                return period + 2, k + 1, "f"     # La..Lu / Ac..Lr row below the table
            col = k - 13
            return period, col, "d" if col <= 12 else "p"
    raise ValueError(z)


TOKEN = re.compile(r"\s*(<=>|->|<-|\+|\d+|[A-Z][a-z]?|\(|\)|\^|\[|\]|[+-])")
STATE = re.compile(r"\((aq|s|l|g)\)")


def parse_formula(src):
    """Parse 'Fe2(SO4)3', 'SO4^2-', 'H2O(l)' into chemistry nodes."""
    state = None
    m = STATE.search(src)
    if m and m.end() == len(src):
        state, src = m.group(1), src[:m.start()]
    charge = None
    if "^" in src:
        src, charge = src.split("^")
    parts, stack = [], [[]]
    i = 0
    while i < len(src):
        ch = src[i]
        if ch == "(":
            stack.append([]); i += 1; continue
        if ch == ")":
            grp = N("cgroup", *stack.pop()); i += 1
            m = re.match(r"\d+", src[i:])
            if m:
                grp = N("csub", grp, Node("num", m.group())); i += m.end()
            stack[-1].append(grp); continue
        m = re.match(r"[A-Z][a-z]?", src[i:])
        if not m or m.group() not in Z:
            raise EditError(f"Unknown element near {src[i:]!r}")
        el = Node("elem", m.group()); i += m.end()
        m = re.match(r"\d+", src[i:])
        if m:
            el = N("csub", el, Node("num", m.group())); i += m.end()
        stack[-1].append(el)
    mol = N("cmol", *stack[0])
    if charge:
        mol = N("cion", mol, charge=charge)
    if state:
        mol = N("cstate", mol, state=state)
    return mol


def parse_reaction(src):
    arrow = next(a for a in ("<=>", "->", "<-") if a in src)
    lhs, rhs = src.split(arrow)

    def side(txt):
        terms = []
        for t in re.split(r"\s+\+\s+", txt.strip()):
            m = re.match(r"(\d+)\s*(.*)", t)
            coef, f = (m.group(1), m.group(2)) if m else ("1", t)
            terms.append(N("cterm", Node("num", coef), parse_formula(f.strip())))
        return N("cside", *terms)
    return N("reaction", side(lhs), side(rhs), arrow=arrow)


def count(node, mult=1, acc=None):
    acc = {} if acc is None else acc
    k = node.kind
    if k == "elem":
        acc[node.text] = acc.get(node.text, 0) + mult
    elif k == "csub":
        count(node.kids[0], mult * int(node.kids[1].text), acc)
    elif k in ("cmol", "cgroup"):
        for c in node.kids:
            count(c, mult, acc)
    elif k in ("cion", "cstate"):
        count(node.kids[0], mult, acc)
        if k == "cion":
            q = node.attr("charge")
            m = re.match(r"(\d*)([+-])", q)
            acc["e"] = acc.get("e", 0) + mult * (int(m.group(1) or 1)) * (1 if m.group(2) == "+" else -1)
    return acc


def species(side):
    return [t.kids[1] for t in side.kids]


def balance(reaction):
    """Smallest positive integer coefficients from the null space of the composition matrix."""
    lhs, rhs = species(reaction.kids[0]), species(reaction.kids[1])
    mols = lhs + rhs
    comps = [count(m) for m in mols]
    elements = sorted({e for c in comps for e in c})
    A = [[Fraction(comps[j].get(e, 0) * (1 if j < len(lhs) else -1)) for j in range(len(mols))] for e in elements]
    rows, cols = len(A), len(mols)
    piv, r = [], 0
    for c in range(cols):
        p = next((i for i in range(r, rows) if A[i][c] != 0), None)
        if p is None:
            continue
        A[r], A[p] = A[p], A[r]
        A[r] = [v / A[r][c] for v in A[r]]
        for i in range(rows):
            if i != r and A[i][c] != 0:
                A[i] = [a - A[i][c] * b for a, b in zip(A[i], A[r])]
        piv.append(c); r += 1
    free = [c for c in range(cols) if c not in piv]
    if len(free) != 1:
        raise EditError("Reaction has no unique balance")
    x = [Fraction(0)] * cols
    x[free[0]] = Fraction(1)
    for i, c in enumerate(piv):
        x[c] = -A[i][free[0]]
    m = lcm(*[v.denominator for v in x])
    coeffs = [int(v * m) for v in x]
    if any(v <= 0 for v in coeffs):
        raise EditError("No positive balance exists")
    return coeffs, A, elements


def with_coefficients(reaction, coeffs):
    lhs, rhs = reaction.kids
    nl = len(lhs.kids)
    new_l = N("cside", *[N("cterm", Node("num", str(c)), t.kids[1]) for c, t in zip(coeffs[:nl], lhs.kids)])
    new_r = N("cside", *[N("cterm", Node("num", str(c)), t.kids[1]) for c, t in zip(coeffs[nl:], rhs.kids)])
    return Node("reaction", "", (new_l, new_r), reaction.attrs)


def formula_text(n):
    k = n.kind
    if k == "elem":
        return n.text
    if k == "csub":
        return formula_text(n.kids[0]) + n.kids[1].text
    if k == "cgroup":
        return "(" + "".join(formula_text(c) for c in n.kids) + ")"
    if k == "cmol":
        return "".join(formula_text(c) for c in n.kids)
    if k == "cion":
        return formula_text(n.kids[0]) + "^" + n.attr("charge")
    if k == "cstate":
        return formula_text(n.kids[0]) + f"({n.attr('state')})"
    raise EditError(k)


def mhchem(n):
    k = n.kind
    if k == "reaction":
        return f"{mhchem(n.kids[0])} {n.attr('arrow')} {mhchem(n.kids[1])}"
    if k == "cside":
        return " + ".join(mhchem(t) for t in n.kids)
    if k == "cterm":
        c = n.kids[0].text
        return ("" if c == "1" else c) + formula_text(n.kids[1]).replace("^", "^{", 1) + ("}" if "^" in formula_text(n.kids[1]) else "")
    return formula_text(n)


class Formula:
    """Runtime object produced by exported code: Formula('Fe2(SO4)3').counts()."""

    def __init__(self, text):
        self.text = text
        self.node = parse_formula(text)

    def counts(self):
        return count(self.node)

    def __repr__(self):
        return f"Formula({self.text!r})"


class Reaction:
    """Runtime object produced by exported code; checks element and charge conservation."""

    def __init__(self, lhs, rhs, arrow="->"):
        self.lhs = [(int(c), Formula(f)) for c, f in lhs]
        self.rhs = [(int(c), Formula(f)) for c, f in rhs]
        self.arrow = arrow

    def totals(self, side):
        acc = {}
        for c, f in side:
            for e, n in f.counts().items():
                acc[e] = acc.get(e, 0) + c * n
        return acc

    def is_balanced(self):
        return self.totals(self.lhs) == self.totals(self.rhs)

    def __repr__(self):
        side = lambda s: " + ".join(f"{c} {f.text}" for c, f in s)
        return f"{side(self.lhs)} {self.arrow} {side(self.rhs)}"


def python_source(n):
    if n.kind == "reaction":
        def side(s):
            return "[" + ", ".join(f"({t.kids[0].text}, {formula_text(t.kids[1])!r})" for t in s.kids) + "]"
        return f"Reaction({side(n.kids[0])}, {side(n.kids[1])}, arrow={n.attr('arrow')!r})"
    return f"Formula({formula_text(n)!r})"


# ------------------------------------------------------------------ layout rules (upright symbols)

@layout_rule("elem")
def _lay_elem(n, ctx, path):
    return LY.text_run(n.text, ctx, "rm")


@layout_rule("csub")
def _lay_csub(n, ctx, path):
    base = LY.L(n, ctx, path, 0)
    sub = LY.text_run(n.kids[1].text, ctx.child(size=ctx.size * LY.SCRIPT), "rm")
    return LY.scripts(base, sub, None, ctx)


@layout_rule("cgroup")
def _lay_cgroup(n, ctx, path):
    inner = LY.hbox([LY.layout(k, ctx, path + (i,)) for i, k in enumerate(n.kids)])
    return LY.hbox([LY.glyph("(", ctx, "rm"), inner, LY.glyph(")", ctx, "rm")])


@layout_rule("cmol")
def _lay_cmol(n, ctx, path):
    return LY.hbox([LY.layout(k, ctx, path + (i,)) for i, k in enumerate(n.kids)])


@layout_rule("cion")
def _lay_cion(n, ctx, path):
    q = n.attr("charge").replace("-", "−")
    sup = LY.text_run(q if q not in ("+", "−") else q, ctx.child(size=ctx.size * LY.SCRIPT), "rm")
    return LY.scripts(LY.L(n, ctx, path, 0), None, sup, ctx)


@layout_rule("cstate")
def _lay_cstate(n, ctx, path):
    st = LY.text_run(f"({n.attr('state')})", ctx.child(size=ctx.size * 0.8), "rm")
    return LY.hbox([LY.L(n, ctx, path, 0), LY.kern(0.05 * ctx.size), st])


@layout_rule("cterm")
def _lay_cterm(n, ctx, path):
    c = n.kids[0].text
    mol = LY.L(n, ctx, path, 1)
    if c == "1":
        return mol
    return LY.hbox([LY.text_run(c, ctx, "rm"), LY.kern(0.06 * ctx.size), mol])


@layout_rule("cside")
def _lay_cside(n, ctx, path):
    parts = []
    for i, k in enumerate(n.kids):
        if i:
            parts += [LY.kern(0.22 * ctx.size), LY.glyph("+", ctx, "rm"), LY.kern(0.22 * ctx.size)]
        parts.append(LY.layout(k, ctx, path + (i,)))
    return LY.hbox(parts)


@layout_rule("reaction")
def _lay_reaction(n, ctx, path):
    s = ctx.size
    w = 1.6 * s
    ax = LY.axis(ctx)
    arrow = LY.Box(w, ax + 0.2 * s, 0)
    lw = max(0.05 * s, 0.8)
    c = ctx.color
    kind = n.attr("arrow")
    if kind == "<=>":
        y1, y2 = ax + 0.13 * s, ax - 0.13 * s
        arrow.ops += [LY.line(0.1 * s, y1, w - 0.1 * s, y1, lw, c), LY.line(w - 0.1 * s, y1, w - 0.35 * s, y1 + 0.16 * s, lw, c),
                      LY.line(0.1 * s, y2, w - 0.1 * s, y2, lw, c), LY.line(0.1 * s, y2, 0.35 * s, y2 - 0.16 * s, lw, c)]
    else:
        x0, x1 = (0.1 * s, w - 0.1 * s) if kind == "->" else (w - 0.1 * s, 0.1 * s)
        sg = 1 if kind == "->" else -1
        arrow.ops += [LY.line(x0, ax, x1, ax, lw, c), LY.line(x1, ax, x1 - sg * 0.2 * s, ax + 0.1 * s, lw, c),
                      LY.line(x1, ax, x1 - sg * 0.2 * s, ax - 0.1 * s, lw, c)]
    return LY.hbox([LY.L(n, ctx, path, 0), LY.kern(0.25 * s), arrow, LY.kern(0.25 * s), LY.L(n, ctx, path, 1)])
