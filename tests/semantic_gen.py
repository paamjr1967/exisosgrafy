"""Generators and runners for execution-based verification of the three Python targets."""
import math
import random
from fractions import Fraction

from exg import N, to_python

SEED = 20261201
R = random.Random(SEED)
VARS = ["x", "y", "z", "a", "b", "t"]
SHAPES = {"A": (2, 2), "B": (2, 2), "C": (2, 3), "D": (3, 2), "u": (2, 1), "v": (3, 1), "w": (3, 1)}


def reseed(seed=SEED):
    R.seed(seed)


def num(v):
    return N("num", text=str(v))


def sym(s):
    return N("sym", text=s)


# ------------------------------------------------------------------ scalar trees, richer than the first generator
def leaf(extra=()):
    r = R.random()
    if r < 0.35:
        return num(R.choice([1, 2, 3, 4, 5, 7])) if R.random() < 0.85 else num(f"{R.randint(1, 9)}.{R.randint(1, 9)}")
    if r < 0.9:
        return sym(R.choice(list(VARS) + list(extra)))
    return N("const", text=R.choice(["pi", "e"]))


def smooth(d, var="u"):
    """Smooth integrand on [0, 2]: no singularities."""
    if d == 0 or R.random() < 0.2:
        return sym(var) if R.random() < 0.6 else leaf()
    k = R.choice(["add", "sub", "mul", "pow", "sin", "cos", "exp", "atan", "neg"])
    if k in ("add", "sub", "mul"):
        return N(k, smooth(d - 1, var), smooth(d - 1, var))
    if k == "pow":
        return N("pow", smooth(d - 1, var), num(R.choice([2, 3])))
    if k == "neg":
        return N("neg", smooth(d - 1, var))
    return N("func", smooth(d - 1, var), text=k)


def rich(d):
    if d == 0 or R.random() < 0.15:
        return leaf()
    k = R.choice(["add", "sub", "mul", "dot", "frac", "sfrac", "ldiv", "pow", "neg", "sqrt", "root", "func", "abs",
                  "paren", "fact", "floor", "ceil", "logb", "sec", "sum", "prod", "integral", "oddroot", "ipow",
                  "subs"])
    e = d - 1
    if k in ("add", "sub", "mul", "dot", "frac", "sfrac", "ldiv"):
        return N(k, rich(e), rich(e))
    if k == "pow":
        return N("pow", rich(e), num(R.choice([2, 3])) if R.random() < 0.7 else rich(min(e, 1)))
    if k == "ipow":
        return N("pow", num(R.choice([2, 3, 4])), N("neg", num(R.choice([1, 2, 3]))))
    if k == "neg":
        return N("neg", rich(e))
    if k in ("sqrt", "abs", "paren", "floor", "ceil"):
        return N(k, rich(e))
    if k == "root":
        return N("root", num(R.choice([2, 4, 5])), rich(e))
    if k == "oddroot":
        return N("root", num(R.choice([3, 5, 7])), N("sub", rich(min(e, 2)), rich(min(e, 2))))
    if k == "func":
        return N("func", rich(e), text=R.choice(["sin", "cos", "exp", "log", "atan", "tanh", "sinh", "cosh", "asin", "acos", "acosh", "atanh", "ln"]))
    if k == "sec":
        return N("func", rich(e), text=R.choice(["sec", "csc", "cot"]))
    if k == "fact":
        return N("fact", num(R.randint(0, 9)))
    if k == "logb":
        return N("logb", num(R.choice([2, 3, 10])), rich(e))
    if k in ("sum", "prod"):
        lo = R.randint(0, 2)
        hi = num(lo + R.randint(0, 4)) if R.random() < 0.7 else sym("n")
        body = N("add", sym("k"), rich(min(e, 1))) if k == "prod" else N("mul", rich(min(e, 1)), N("pow", sym("k"), num(2)))
        return N(k, sym("k"), num(lo), hi, body)
    if k == "integral":
        return N("integral", num(0), num(R.randint(1, 2)), smooth(min(e, 3)), sym("u"), kind="int")
    if k == "subs":
        return N("subs", sym(R.choice(VARS)), num(R.randint(1, 3)))
    raise AssertionError(k)


def rich_top():
    """A rich scalar tree, a relation or logical combination, an approximation or a plus-minus tree."""
    r = R.random()
    d = R.randint(2, 5)
    if r < 0.70:
        return rich(d)
    if r < 0.78:
        return N(R.choice(["lt", "gt", "le", "ge"]), rich(min(d, 3)), rich(min(d, 3)))
    if r < 0.84:
        rel = lambda: N(R.choice(["lt", "gt", "le", "ge"]), rich(2), rich(2))
        k = R.choice(["land", "lor", "implies", "iff", "lnot"])
        return N("lnot", rel()) if k == "lnot" else N(k, rel(), rel())
    if r < 0.88:
        a = rich(min(d, 3))
        return N("approx", a, N("add", a, N("mul", num("0.0000000001"), a))) if R.random() < 0.5 else N("approx", a, rich(2))
    if r < 0.94:
        return N("pm", N("neg", sym("b")), N("sqrt", N("sub", N("pow", sym("b"), num(2)), N("mul", num(4), N("mul", sym("a"), sym("z"))))))
    return N("cases", N("eq", N("add", sym("x"), sym("y")), rich(2)), N("eq", N("sub", sym("x"), sym("y")), rich(2)))


def scalar_env():
    env = {v: Fraction(R.randint(4, 16), 8) for v in VARS}
    env.update({f"{v}_{i}": Fraction(R.randint(4, 16), 8) for v in VARS for i in (1, 2, 3)})
    env["n"] = R.randint(2, 6)
    return env


# ------------------------------------------------------------------ array trees with declared shapes
def sample_matrix(shape, invertible=False):
    while True:
        m = [[R.randint(-3, 3) for _ in range(shape[1])] for _ in range(shape[0])]
        if not invertible:
            return m
        a = m
        if len(a) == 2 and a[0][0] * a[1][1] - a[0][1] * a[1][0] != 0:
            return m


def array_env():
    env = {}
    for name, shape in SHAPES.items():
        env[name] = sample_matrix(shape, invertible=shape == (2, 2))
    env.update({v: Fraction(R.randint(4, 16), 8) for v in VARS})
    return env


def mat_literal(shape):
    cells = []
    for _ in range(shape[0] * shape[1]):
        cells.append(num(R.randint(0, 4)) if R.random() < 0.7 else N("neg", num(R.randint(1, 3))) if R.random() < 0.5 else sym(R.choice(["x", "y"])))
    return N("matrix", *cells, rows=shape[0], cols=shape[1], delim="p")


def arr(shape, d):
    """Random array-valued tree of the given shape."""
    names = [n for n, s in SHAPES.items() if s == shape]
    if d == 0 or R.random() < 0.2:
        return sym(R.choice(names)) if names and R.random() < 0.6 else mat_literal(shape)
    ops = ["add", "sub", "neg", "scale", "div", "paren"]
    r, c = shape
    if shape == (2, 2) or shape == (3, 3):
        ops += ["pow", "inv"] if shape == (2, 2) else ["pow"]
    ops += ["T", "matmul", "matmul"]
    if shape in ((3, 1), (1, 3)):
        ops.append("cross")
    k = R.choice(ops)
    e = d - 1
    if k in ("add", "sub"):
        return N(k, arr(shape, e), arr(shape, e))
    if k == "neg":
        return N("neg", arr(shape, e))
    if k == "paren":
        return N("paren", arr(shape, e))
    if k == "scale":
        return N(R.choice(["mul", "dot"]), rich_small(), arr(shape, e)) if R.random() < 0.5 else N("mul", arr(shape, e), rich_small())
    if k == "div":
        return N("frac", arr(shape, e), num(R.choice([2, 3, 4])))
    if k == "pow":
        return N("pow", sym("A") if shape == (2, 2) else mat_literal(shape), num(R.choice([0, 1, 2, 3])))
    if k == "inv":
        return N("pow", sym(R.choice(["A", "B"])), N("neg", num(1)))
    if k == "T":
        return N("pow", arr((c, r), e), sym("T"))
    if k == "cross":
        return N("cross", arr(shape, e), arr(shape, e))
    inner = R.choice([1, 2, 3])
    return N("mul", arr((r, inner), e), arr((inner, c), e))


def rich_small():
    return N(R.choice(["add", "sub", "mul"]), leaf(), leaf()) if R.random() < 0.5 else leaf()


def array_top():
    """A tree whose value is an array or a scalar built from arrays."""
    r = R.random()
    shape = R.choice(list(SHAPES.values()))
    if r < 0.55:
        return arr(shape, R.randint(1, 3))
    if r < 0.70:
        return N("abs", arr(R.choice([(2, 2), (2, 2)]), R.randint(1, 2)))
    if r < 0.82:
        return N("norm", arr(shape, R.randint(1, 2)))
    if r < 0.92:
        s = R.choice([(2, 1), (3, 1)])
        return N("dot", arr(s, R.randint(0, 2)), arr(s, R.randint(0, 2)))
    return N("eq", arr(shape, 1), arr(shape, 1))


# ------------------------------------------------------------------ execution of generated code
def namespace(dialect, env, arrays=False):
    import numpy as np
    ns = {}
    if dialect == "math":
        ns["math"] = math
    elif dialect == "numpy":
        ns.update(np=np, math=math)
    else:
        import sympy as sp
        ns["sp"] = sp
    try:
        import scipy
        import scipy.integrate
        ns["scipy"] = scipy
    except ImportError:
        pass
    for name, v in env.items():
        if isinstance(v, list):
            ns[name] = np.array(v) if dialect == "numpy" else (v if dialect == "math" else __import__("sympy").Matrix(v))
        elif isinstance(v, Fraction):
            ns[name] = __import__("sympy").Rational(v.numerator, v.denominator) if dialect == "sympy" else float(v)
        else:
            ns[name] = v
    return ns


def run(tree, dialect, env, shapes=None, finalize=True, **kw):
    """Export a tree and execute it; returns (value, source)."""
    src, head, _ = to_python(tree, dialect, shapes=shapes, **kw)
    ns = namespace(dialect, env)
    exec(head, ns)                      # imports and, for SymPy, the symbols of the bound variables
    ns.update({k: v for k, v in namespace(dialect, env).items() if k in env})   # numeric values for free names
    val = eval(src, ns)
    if dialect == "sympy" and finalize:
        val = finalize_sympy(val)
    return val, src


def finalize_sympy(v):
    """Numeric or Boolean value of a SymPy result (relations are kept unevaluated by the target)."""
    import sympy as sp
    if isinstance(v, tuple):
        return tuple(finalize_sympy(x) for x in v)
    if isinstance(v, sp.MatrixBase):
        return v.applyfunc(finalize_sympy)
    if isinstance(v, (bool, int, float)):
        return v
    if isinstance(v, sp.logic.boolalg.Boolean) or getattr(v, "is_Relational", False):
        if v in (sp.true, sp.false):
            return bool(v)
        truth = {}
        for rel in v.atoms(sp.core.relational.Relational):
            l, r = (sp.N(finalize_sympy(x), 30) for x in (rel.lhs, rel.rhs))
            truth[rel] = bool(rel.func(l, r))
        out = v.xreplace({rel: sp.true if t else sp.false for rel, t in truth.items()}) if truth else v
        return bool(out) if out in (sp.true, sp.false) else bool(sp.simplify(out))
    if hasattr(v, "doit"):
        v = v.doit()
    return sp.N(v, 30)
