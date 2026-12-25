"""Generator that can build every one of the registered node kinds (90 in version 1.1).

``make(kind, depth)`` returns a valid random instance of that kind; ``mixed(depth)`` picks kinds
uniformly from the registry.  The first generator of the test-suite (``generators.broad``) reaches
59 kinds; this one reaches all of them and is used for layout, markup, mirroring and export checks.
"""
import random

from exg import N, REGISTRY
from exg import chem

R = random.Random(20261201)

ELEMENTS = ["H", "C", "N", "O", "Na", "Cl", "Fe", "S"]
FORMULAS = ["H2O", "CO2", "Fe2O3", "Ca(OH)2", "NaCl", "SO4^2-", "H^+", "Fe^3+", "H2O(l)", "NH3(g)"]

MATH_KINDS = [k for k, s in REGISTRY.items() if s.category != "chemistry"]
CHEM_KINDS = [k for k, s in REGISTRY.items() if s.category == "chemistry"]


def reseed(seed=20261201):
    R.seed(seed)


def sym(names="xyzabtkn"):
    return N("sym", text=R.choice(names))


def leaf():
    r = R.random()
    if r < 0.4:
        return N("num", text=str(R.choice([1, 2, 3, 5, 7])))
    if r < 0.9:
        return sym()
    return N("const", text=R.choice(["pi", "e"]))


def sub(depth):
    """A random sub-expression one level shallower (leaf when depth is exhausted)."""
    if depth <= 0:
        return leaf()
    return make(R.choice(MATH_KINDS_FOR_NESTING), depth - 1)


def make(kind, depth=2):
    d = depth
    k = kind
    s = lambda: sub(d)
    if k == "hole":
        return N("hole")
    if k == "num":
        return N("num", text=str(R.choice([0, 1, 12, 3.5])))
    if k == "sym":
        return sym()
    if k == "const":
        return N("const", text=R.choice(["pi", "e", "i", "inf"]))
    if k == "numset":
        return N("numset", text=R.choice("NZQRC"))
    if k == "text":
        return N("text", text=R.choice(["if", "otherwise", "where"]))
    if k in ("add", "sub", "mul", "dot", "cross", "pm", "mp", "frac", "sfrac", "ldiv", "pow", "subs", "eq", "ne", "lt", "gt",
             "le", "ge", "approx", "equiv", "propto", "sim", "cong", "perp", "parallel", "in", "notin", "subset", "subseteq",
             "supset", "supseteq", "union", "inter", "setminus", "land", "lor", "implies", "iff", "to"):
        a, b = s(), s()
        if k == "subs":
            return N("subs", sym(), R.choice([N("num", text="1"), sym("ijk")]))
        return N(k, a, b)
    if k in ("neg", "sqrt", "paren", "abs", "norm", "floor", "ceil", "fact", "lnot", "angle"):
        return N(k, s() if k != "fact" else sym("n"))
    if k == "subsup":
        return N("subsup", sym("TA"), sym("ij"), sym("ab"))
    if k == "presc":
        return N("presc", N("sym", text="C"), N("num", text="6"), N("num", text="14"))
    if k == "root":
        return N("root", N("num", text=str(R.choice([3, 4]))), s())
    if k == "func":
        return N("func", s(), text=R.choice(["sin", "cos", "exp", "ln", "atan", "sec"]))
    if k == "logb":
        return N("logb", N("num", text="2"), s())
    if k in ("forall", "exists"):
        return N(k, sym("x"), N("numset", text="R"), N("ge", s(), N("num", text="0")))
    if k == "mapsto":
        return N("mapsto", sym("x"), s())
    if k == "integral":
        return N("integral", leaf(), leaf(), s(), sym("x"), kind=R.choice(["int", "iint", "oint", "iiint", "oiint", "oiiint"]))
    if k == "intindef":
        return N("intindef", s(), sym("x"))
    if k in ("sum", "prod", "coprod", "bigcup", "bigcap"):
        return N(k, sym("kij"), leaf(), leaf(), s())
    if k == "lim":
        return N("lim", sym("x"), leaf(), s())
    if k == "limop":
        return N("limop", sym("x"), leaf(), s(), text=R.choice(["sup", "inf", "max", "min"]))
    if k == "deriv":
        return N("deriv", s(), sym("t"), **({"partial": True} if R.random() < 0.5 else {}))
    if k == "matrix":
        r, c = R.randint(1, 3), R.randint(1, 3)
        attrs = dict(rows=r, cols=c)
        if c > 1 and R.random() < 0.3:
            attrs["aug"] = c - 1
        else:
            attrs["delim"] = R.choice(["p", "b", "v", "V", "B", ""])
        return N("matrix", *[leaf() for _ in range(r * c)], **attrs)
    if k == "tensor":
        shape = R.choice([(2, 2, 2), (2, 3, 2), (3, 2, 2)])
        total = shape[0] * shape[1] * shape[2]
        return N("tensor", *[leaf() for _ in range(total)], shape=shape)
    if k == "cases":
        return N("cases", *[N("eq", s(), leaf()) for _ in range(R.randint(2, 3))])
    if k == "accent":
        return N("accent", sym(), kind=R.choice(["vec", "bar", "dbar", "hat", "tilde", "dot", "ddot", "dddot", "check", "breve",
                                                 "oarrow", "larrow", "obrace", "ubrace", "ubar", "udbar"]))
    if k == "strike":
        return N("strike", s(), dir=R.choice("vhrf"), len=R.choice("SML"))
    if k == "polygon":
        nv = R.randint(3, 8)
        return N("polygon", s(), *[leaf() for _ in range(nv)], n=nv, rot=0)
    if k == "style":
        return N("style", s(), color=R.choice(["red", "blue", "teal"]))
    if k == "glyph":
        from exg import glyphs
        if "g1" not in glyphs.STORE:
            glyphs.define("g1", glyphs.from_strings(["#.#", ".#.", "#.#"]))
        return N("glyph", text="g1")
    # chemistry
    if k == "elem":
        return N("elem", text=R.choice(ELEMENTS))
    if k == "cmol":
        return chem.parse_formula(R.choice(FORMULAS[:5]))
    if k == "csub":
        return N("csub", N("elem", text=R.choice(ELEMENTS)), N("num", text=str(R.randint(2, 5))))
    if k == "cgroup":
        return N("cgroup", N("elem", text="O"), N("csub", N("elem", text="H"), N("num", text="2")))
    if k == "cion":
        return chem.parse_formula(R.choice(["SO4^2-", "H^+", "Fe^3+"]))
    if k == "cstate":
        return chem.parse_formula(R.choice(["H2O(l)", "NH3(g)", "NaCl(aq)"]))
    if k == "cterm":
        return N("cterm", N("num", text=str(R.randint(1, 4))), chem.parse_formula(R.choice(FORMULAS)))
    if k == "cside":
        return N("cside", *[N("cterm", N("num", text="1"), chem.parse_formula(f)) for f in R.sample(FORMULAS[:5], 2)])
    if k == "reaction":
        return chem.parse_reaction(R.choice(["Fe + O2 -> Fe2O3", "CH4 + O2 -> CO2 + H2O", "N2 + H2 <=> NH3"]))
    raise KeyError(kind)


# kinds that may appear inside other templates (everything except holes, chemistry and bare glyph/text)
MATH_KINDS_FOR_NESTING = [k for k in MATH_KINDS if k not in ("hole", "glyph", "text", "numset", "matrix", "tensor", "cases")]


def mixed(depth=3):
    """A random tree whose root is any registered kind."""
    return make(R.choice(list(REGISTRY)), depth)


def kinds_of(n, acc=None):
    acc = set() if acc is None else acc
    acc.add(n.kind)
    for c in n.kids:
        kinds_of(c, acc)
    return acc


def _close(a, b, tol):
    if isinstance(a, float) or isinstance(b, float):
        return abs(a - b) <= tol
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_close(x, y, tol) for x, y in zip(a, b))
    return a == b


def boxes_close(a, b, tol=1e-9):
    """Two layout boxes agree in size, drawing operations and hit regions (up to rounding)."""
    return (abs(a.w - b.w) <= tol and abs(a.a - b.a) <= tol and abs(a.d - b.d) <= tol
            and _close(list(a.ops), list(b.ops), tol) and _close(list(a.hits), list(b.hits), tol))
