"""Random expression generators and reference implementations shared by the tests."""
import math
import random
from exg import N

SEED = 20261130
R = random.Random(SEED)


def reseed(seed=SEED):
    R.seed(seed)
VARS = ["x", "y", "z", "a", "b", "t"]
FUN = ["sin", "cos", "exp", "log", "atan", "tanh"]


def leaf():
    r = R.random()
    if r < 0.4:
        return N("num", text=str(R.choice([1, 2, 3, 5, 7, 10])) if R.random() < 0.8 else f"{R.randint(1, 9)}.{R.randint(0, 9)}")
    if r < 0.9:
        return N("sym", text=R.choice(VARS))
    return N("const", text=R.choice(["pi", "e"]))


def scalar(depth):
    if depth == 0 or R.random() < 0.12:
        return leaf()
    k = R.choice(["add", "sub", "mul", "dot", "frac", "sfrac", "pow", "neg", "sqrt", "root", "func", "abs", "paren", "subs"])
    d = depth - 1
    if k in ("add", "sub", "mul", "dot", "frac", "sfrac"):
        return N(k, scalar(d), scalar(d))
    if k == "pow":
        return N("pow", scalar(d), N("num", text=str(R.choice([2, 3]))) if R.random() < 0.6 else scalar(min(d, 1)))
    if k == "root":
        return N("root", N("num", text=str(R.choice([3, 4]))), scalar(d))
    if k == "func":
        return N("func", scalar(d), text=R.choice(FUN))
    if k == "subs":
        return N("subs", N("sym", text=R.choice(VARS)), N("num", text=str(R.randint(1, 3))))
    return N(k, scalar(d))


def sized(n):
    """Random binary tree with exactly n nodes (n odd) from arithmetic templates."""
    if n <= 1:
        return leaf()
    if n == 2:
        return N(R.choice(["neg", "sqrt", "abs"]), leaf())
    left = R.randrange(1, n - 1, 2) if (n - 1) % 2 == 0 else R.randrange(1, n - 1)
    return N(R.choice(["add", "sub", "mul", "frac", "dot"]), sized(left), sized(n - 1 - left))


def full_parens(n):
    """Reference emitter: every operation bracketed (the v0.1 strategy)."""
    k = n.kind
    if k in ("num",):
        return n.text
    if k == "sym":
        return n.text
    if k == "const":
        return {"pi": "math.pi", "e": "math.e"}[n.text]
    ops = {"add": "+", "sub": "-", "mul": "*", "dot": "*", "frac": "/", "sfrac": "/", "pow": "**"}
    if k in ops:
        return f"({full_parens(n.kids[0])} {ops[k]} {full_parens(n.kids[1])})"
    if k == "neg":
        return f"(-{full_parens(n.kids[0])})"
    if k == "sqrt":
        return f"math.sqrt({full_parens(n.kids[0])})"
    if k == "root":
        x, m = full_parens(n.kids[1]), n.kids[0].text
        if int(m) % 2 == 1:     # odd integer index: real root, as the emitter writes it
            return f"math.copysign(abs({x}) ** (1 / {m}), {x})"
        return f"({x} ** (1 / {m}))"
    if k == "func":
        return f"math.{n.text}({full_parens(n.kids[0])})"
    if k == "abs":
        return f"abs({full_parens(n.kids[0])})"
    if k == "paren":
        return full_parens(n.kids[0])
    if k == "subs":
        return f"{n.kids[0].text}_{n.kids[1].text}"
    raise ValueError(k)


def evaluate(n, env):
    """Independent tree interpreter used as numeric oracle."""
    k, c = n.kind, n.kids
    E = lambda i: evaluate(c[i], env)
    if k == "num": return float(n.text)
    if k == "sym": return env[n.text]
    if k == "const": return {"pi": math.pi, "e": math.e}[n.text]
    if k == "add": return E(0) + E(1)
    if k == "sub": return E(0) - E(1)
    if k in ("mul", "dot"): return E(0) * E(1)
    if k in ("frac", "sfrac"): return E(0) / E(1)
    if k == "pow": return E(0) ** E(1)
    if k == "neg": return -E(0)
    if k == "sqrt": return math.sqrt(E(0))
    if k == "root":
        m, x = E(0), E(1)
        return math.copysign(abs(x) ** (1 / m), x) if int(m) % 2 == 1 else x ** (1 / m)
    if k == "func": return getattr(math, n.text)(E(0))
    if k == "abs": return abs(E(0))
    if k == "paren": return E(0)
    if k == "subs": return env[f"{c[0].text}_{c[1].text}"]
    raise ValueError(k)


def broad(depth):
    """Generator over the full template catalogue for markup round trips."""
    if depth == 0 or R.random() < 0.2:
        return leaf() if R.random() < 0.9 else N("sym", text=R.choice(["alpha", "theta", "omega", "Gamma"]))
    d = depth - 1
    k = R.choice(["scalar", "integral", "sum", "prod", "bigcup", "lim", "deriv", "matrix", "cases", "accent",
                  "strike", "polygon", "style", "presc", "subsup", "rel", "logic", "delim", "logb", "fact",
                  "forall", "mapsto", "cfrac", "numset", "font", "pm"])
    v = N("sym", text=R.choice(["k", "i", "j", "n"]))
    if k == "scalar": return scalar(min(d, 3))
    if k == "integral": return N("integral", broad(0), broad(0), broad(d), N("sym", text="x"), kind=R.choice(["int", "iint", "oint", "iiint"]))
    if k in ("sum", "prod", "bigcup"): return N(k, v, broad(0), broad(0), broad(d))
    if k == "lim": return N("lim", N("sym", text="x"), broad(0), broad(d))
    if k == "deriv": return N("deriv", broad(d), N("sym", text="t"), partial=True) if R.random() < 0.5 else N("deriv", broad(d), N("sym", text="t"))
    if k == "matrix":
        r, cc = R.randint(1, 3), R.randint(1, 3)
        attrs = dict(rows=r, cols=cc)
        if cc > 1 and R.random() < 0.3:
            attrs["aug"] = cc - 1
        else:
            attrs["delim"] = R.choice(["p", "b", "v", "V", "B"])
        return N("matrix", *[broad(min(d, 1)) for _ in range(r * cc)], **attrs)
    if k == "cases": return N("cases", *[N("eq", broad(min(d, 1)), broad(0)) for _ in range(R.randint(2, 3))])
    if k == "accent": return N("accent", broad(min(d, 1)), kind=R.choice(["vec", "bar", "dbar", "hat", "tilde", "dot", "ddot", "obrace", "ubrace", "ubar", "udbar", "oarrow"]))
    if k == "strike": return N("strike", broad(min(d, 1)), dir=R.choice("vhrf"), len=R.choice("SML"))
    if k == "polygon":
        nv = R.randint(3, 7)
        return N("polygon", broad(min(d, 1)), *[broad(0) for _ in range(nv)], n=nv, rot=0)
    if k == "style": return N("style", broad(d), color=R.choice(["red", "blue", "teal"]))
    if k == "presc": return N("presc", N("sym", text="C"), N("num", text="6"), N("num", text="14"))
    if k == "subsup": return N("subsup", N("sym", text="T"), N("sym", text="i"), N("sym", text="j"))
    if k == "rel": return N(R.choice(["eq", "ne", "le", "ge", "approx", "equiv", "propto", "in", "subseteq", "perp"]), broad(min(d, 2)), broad(min(d, 2)))
    if k == "logic": return N(R.choice(["land", "lor", "implies", "iff", "union", "inter", "setminus"]), broad(min(d, 2)), broad(min(d, 2)))
    if k == "delim":
        kk = R.choice(["paren", "abs", "norm", "floor", "ceil"])
        if kk == "paren" and R.random() < 0.5:
            return N("paren", broad(d), shape=R.choice(["[", "{"]))
        return N(kk, broad(d))
    if k == "logb": return N("logb", N("num", text="2"), broad(d))
    if k == "fact": return N("fact", N("sym", text="n"))
    if k == "forall": return N(R.choice(["forall", "exists"]), N("sym", text="x"), N("numset", text="R"), N("ge", broad(min(d, 1)), N("num", text="0")))
    if k == "mapsto": return N("mapsto", N("sym", text="x"), broad(d))
    if k == "cfrac": return N("frac", N("num", text="1"), N("add", N("num", text="1"), broad(min(d, 1))), style="c")
    if k == "numset": return N("numset", text=R.choice("NZQRC"))
    if k == "font": return N("sym", text=R.choice("LFHR"), font=R.choice(["cal", "frak", "bf"]))
    if k == "pm": return N(R.choice(["pm", "mp"]), broad(min(d, 2)), broad(min(d, 2)))


