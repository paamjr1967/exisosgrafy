"""Python source emitters (math, numpy, sympy dialects) with precedence-aware parentheses."""
import re
from .core import Node, REGISTRY, EditError, validate

LAMBDA, OR, AND, NOT, CMP, BOR, BXOR, BAND, ADD, MUL, UNARY, POW, ATOM = 0, 1, 2, 3, 4, 5, 6, 7, 10, 11, 12, 13, 20
NUM_RE = re.compile(r"^(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")

DIALECTS = {
    "math": dict(f="math.", const={"pi": "math.pi", "e": "math.e", "i": "1j", "inf": "math.inf"},
                 array="list", header="import math"),
    "numpy": dict(f="np.", const={"pi": "np.pi", "e": "np.e", "i": "1j", "inf": "np.inf"},
                  array="np.array", header="import numpy as np"),
    "sympy": dict(f="sp.", const={"pi": "sp.pi", "e": "sp.E", "i": "sp.I", "inf": "sp.oo"},
                  array="sp.Matrix", header="import sympy as sp"),
}
FUNCS = {"sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh", "tanh", "asinh", "acosh",
         "atanh", "exp", "log", "ln", "sec", "csc", "cot"}
BIN = {"add": ("+", ADD), "sub": ("-", ADD), "mul": ("*", MUL), "dot": ("*", MUL),
       "cross": ("*", MUL), "frac": ("/", MUL), "sfrac": ("/", MUL), "ldiv": ("/", MUL),
       "eq": ("==", CMP), "ne": ("!=", CMP), "lt": ("<", CMP), "gt": (">", CMP),
       "le": ("<=", CMP), "ge": (">=", CMP), "in": ("in", CMP), "notin": ("not in", CMP),
       "subset": ("<", CMP), "subseteq": ("<=", CMP), "supset": (">", CMP), "supseteq": (">=", CMP),
       "union": ("|", BOR), "inter": ("&", BAND), "setminus": ("-", ADD),
       "land": ("and", AND), "lor": ("or", OR), "iff": ("==", CMP)}
SYMPY_REL = {"eq": "Eq", "ne": "Ne", "lt": "Lt", "gt": "Gt", "le": "Le", "ge": "Ge"}
PRESENTATIONAL = {"strike", "polygon", "style", "angle"}


class Report(list):
    """Collects every construct that a target cannot preserve."""

    def lose(self, node, why):
        self.append(f"{node.kind}: {why}")


class PyEmitter:
    def __init__(self, dialect="math", bindings=None):
        self.d, self.name = DIALECTS[dialect], dialect
        self.bindings = bindings or {}
        self.report = Report()
        self.free, self.bound, self.allbound = set(), [], set()

    def wrap(self, node, need):
        src, prec = self.e(node)
        return f"({src})" if prec < need else src

    def call(self, fn, *args):
        return f"{fn}({', '.join(args)})", ATOM

    def fn(self, name):
        if self.name == "math" and name in {"sec", "csc", "cot"}:
            return {"sec": "1 / math.cos", "csc": "1 / math.sin", "cot": "1 / math.tan"}[name]
        if name == "ln":
            name = "log"
        if self.name == "numpy" and name in {"asin", "acos", "atan", "asinh", "acosh", "atanh"}:
            name = "arc" + name[1:]
        return self.d["f"] + name

    def e(self, n: Node):
        k = n.kind
        if k == "hole":
            raise EditError("Fill every empty slot before exporting")
        if k == "num":
            if not NUM_RE.match(n.text):
                raise EditError(f"Invalid number {n.text!r}")
            return n.text, ATOM
        if k == "sym":
            name = n.text + (f"_{n.attr('font')}" if n.attr("font") else "")
            if name not in self.bound:
                self.free.add(name)
            return name, ATOM
        if k == "const":
            return self.d["const"][n.text], ATOM
        if k == "accent":       # naming convention: x with a bar -> x_bar, v with dots -> v_ddot
            base = n.kids[0]
            if base.kind == "sym":
                return self.e(Node("sym", f"{base.text}_{n.attr('kind')}", (), base.attrs))
            self.report.lose(n, "accent on a compound base kept only in markup")
            return self.e(base)
        if k in PRESENTATIONAL:
            self.report.lose(n, "presentation only; base expression exported")
            return self.e(n.kids[0])
        if k == "glyph":
            if n.text in self.bindings:
                return self.bindings[n.text], ATOM
            raise EditError(f"Custom glyph {n.text!r} needs a semantic binding")
        if k in ("frac", "sfrac", "ldiv") and self.name == "sympy" and all(c.kind == "num" and c.text.isdigit() for c in n.kids):
            return self.call("sp.Rational", n.kids[0].text, n.kids[1].text)
        if k in SYMPY_REL and self.name == "sympy":
            return self.call(f"sp.{SYMPY_REL[k]}", self.wrap(n.kids[0], LAMBDA + 1), self.wrap(n.kids[1], LAMBDA + 1), "evaluate=False")
        if k in BIN:
            op, p = BIN[k]
            left_need = p + 1 if p == CMP else p
            return f"{self.wrap(n.kids[0], left_need)} {op} {self.wrap(n.kids[1], p + 1)}", p
        if k == "neg":
            return f"-{self.wrap(n.kids[0], UNARY)}", UNARY
        if k == "lnot":
            return f"not {self.wrap(n.kids[0], NOT)}", NOT
        if k == "implies":
            return f"not {self.wrap(n.kids[0], NOT)} or {self.wrap(n.kids[1], OR + 1)}", OR
        if k == "pow":
            return f"{self.wrap(n.kids[0], ATOM)} ** {self.wrap(n.kids[1], UNARY)}", POW
        if k == "subs":
            b, i = n.kids
            if b.kind == "sym" and i.kind in ("num", "sym") and i.text.isalnum():
                return self.e(Node("sym", f"{b.text}_{i.text}", (), b.attrs))
            return f"{self.wrap(b, ATOM)}[{self.e(i)[0]}]", ATOM
        if k == "subsup":
            b, i, x = n.kids
            return self.e(Node("pow", "", (Node("subs", "", (b, i)), x)))
        if k == "presc":
            self.report.lose(n, "prescripts are presentation only")
            return self.e(n.kids[0])
        if k == "sqrt":
            return self.call(self.fn("sqrt"), self.e(n.kids[0])[0])
        if k == "root":
            if self.name == "sympy":
                return self.call("sp.root", self.e(n.kids[1])[0], self.e(n.kids[0])[0])
            return f"{self.wrap(n.kids[1], ATOM)} ** (1 / {self.wrap(n.kids[0], MUL + 1)})", POW
        if k == "func":
            if n.text not in FUNCS:
                raise EditError(f"Unknown function {n.text}")
            arg = self.e(n.kids[0])[0]
            f = self.fn(n.text)
            if f.startswith("1 / "):
                return f"1 / {f[4:]}({arg})", MUL
            return self.call(f, arg)
        if k == "logb":
            if self.name == "sympy":
                return self.call("sp.log", self.e(n.kids[1])[0], self.e(n.kids[0])[0])
            if self.name == "numpy":
                return f"np.log({self.e(n.kids[1])[0]}) / np.log({self.e(n.kids[0])[0]})", MUL
            return self.call("math.log", self.e(n.kids[1])[0], self.e(n.kids[0])[0])
        if k == "fact":
            return self.call("sp.factorial" if self.name == "sympy" else "math.factorial", self.e(n.kids[0])[0])
        if k == "paren":
            return self.e(n.kids[0])
        if k == "abs":
            return self.call("sp.Abs" if self.name == "sympy" else "abs", self.e(n.kids[0])[0])
        if k == "norm":
            fn = {"math": "math.hypot(*{})", "numpy": "np.linalg.norm({})", "sympy": "sp.Matrix({}).norm()"}[self.name]
            return fn.format(self.e(n.kids[0])[0]), ATOM
        if k in ("floor", "ceil"):
            fn = {"math": "math.", "numpy": "np.", "sympy": "sp."}[self.name]
            name = {"sympy": {"floor": "floor", "ceil": "ceiling"}}.get(self.name, {"floor": "floor", "ceil": "ceil"})[k]
            return self.call(fn + name, self.e(n.kids[0])[0])
        if k == "approx":
            if self.name == "sympy":
                return self.call("sp.Eq", self.e(n.kids[0])[0], self.e(n.kids[1])[0], "evaluate=False")
            return self.call("math.isclose" if self.name == "math" else "np.isclose",
                             self.e(n.kids[0])[0], self.e(n.kids[1])[0])
        if k in ("forall", "exists"):
            v, dom, body = n.kids
            if dom.kind == "numset":
                raise EditError("Quantifiers need a finite domain to be lowered")
            name = self._bind(v)
            src = f"{'all' if k == 'forall' else 'any'}({self.e(body)[0]} for {name} in {self.e(dom)[0]})"
            self.bound.pop()
            return src, ATOM
        if k == "mapsto":
            name = self._bind(n.kids[0])
            src = f"lambda {name}: {self.e(n.kids[1])[0]}"
            self.bound.pop()
            return src, LAMBDA
        if k in ("sum", "prod", "bigcup", "bigcap", "coprod"):
            return self._bigop(n)
        if k == "integral":
            return self._integral(n)
        if k == "intindef":
            if self.name != "sympy":
                raise EditError("Indefinite integrals require the sympy target")
            name = self._bind(n.kids[1]); body = self.e(n.kids[0])[0]; self.bound.pop()
            return self.call("sp.Integral", body, name)
        if k in ("lim", "limop", "deriv"):
            return self._calculus(n)
        if k == "matrix":
            return self._matrix(n)
        if k == "tensor":
            return self._tensor(n)
        if k == "cases":
            return "(" + ", ".join(self.e(c)[0] for c in n.kids) + ("," if len(n.kids) == 1 else "") + ")", ATOM
        if k == "numset":
            if self.name == "sympy":
                return {"N": "sp.S.Naturals", "Z": "sp.S.Integers", "Q": "sp.S.Rationals",
                        "R": "sp.S.Reals", "C": "sp.S.Complexes"}[n.text], ATOM
            raise EditError("Number sets require the sympy target")
        if REGISTRY[k].category == "chemistry":
            from .chem import python_source
            return python_source(n), ATOM
        raise EditError(f"No Python lowering for {k}")

    def _bind(self, var):
        if var.kind != "sym":
            raise EditError("Bound variable must be an identifier")
        self.bound.append(var.text)
        self.allbound.add(var.text)
        return var.text

    def _bigop(self, n):
        k = n.kind
        v, lo, hi, body = n.kids
        lo_s, hi_s = self.e(lo)[0], self.e(hi)[0]
        name = self._bind(v)
        b = self.e(body)[0]
        self.bound.pop()
        if self.name == "sympy" and k in ("sum", "prod"):
            return self.call("sp.Sum" if k == "sum" else "sp.Product", b, f"({name}, {lo_s}, {hi_s})")
        gen = f"{b} for {name} in range({lo_s}, {hi_s} + 1)"
        if k == "sum":
            return (f"math.fsum({gen})" if self.name == "math" else f"sum({gen})"), ATOM
        if k == "prod":
            return f"math.prod({gen})" if self.name == "math" else f"np.prod([{gen}])", ATOM
        if k == "bigcup":
            return f"set().union(*({gen}))", ATOM
        if k == "bigcap":
            return f"set.intersection(*({gen}))", ATOM
        self.report.lose(n, "coproduct has no Python lowering")
        raise EditError("Coproducts have no Python lowering")

    def _integral(self, n):
        lo, hi, body, var = n.kids
        kind = n.attr("kind", "int")
        if kind != "int":
            raise EditError(f"{kind} integrals need a parameterization before lowering")
        lo_s, hi_s = self.e(lo)[0], self.e(hi)[0]
        name = self._bind(var)
        b = self.e(body)[0]
        self.bound.pop()
        if self.name == "sympy":
            return self.call("sp.Integral", b, f"({name}, {lo_s}, {hi_s})")
        return f"scipy.integrate.quad(lambda {name}: {b}, {lo_s}, {hi_s})[0]", ATOM

    def _calculus(self, n):
        if self.name != "sympy":
            raise EditError(f"{n.kind} requires the sympy target")
        if n.kind == "deriv":
            name = self._bind(n.kids[1]); b = self.e(n.kids[0])[0]; self.bound.pop()
            return self.call("sp.Derivative", b, name)
        v, to, body = n.kids
        t = self.e(to)[0]
        name = self._bind(v); b = self.e(body)[0]; self.bound.pop()
        if n.kind == "lim":
            return self.call("sp.Limit", b, name, t)
        op = n.text   # sup, inf, max, min over a neighbourhood are kept symbolic
        return self.call(f"sp.{ {'sup': 'Max', 'max': 'Max', 'inf': 'Min', 'min': 'Min'}[op] }", b), ATOM

    def _rows(self, n):
        r, c = n.attr("rows"), n.attr("cols")
        if r * c != len(n.kids):
            raise EditError("Matrix shape does not match its cells")
        cells = [self.e(x)[0] for x in n.kids]
        return ["[" + ", ".join(cells[i * c:(i + 1) * c]) + "]" for i in range(r)]

    def _matrix(self, n):
        rows = "[" + ", ".join(self._rows(n)) + "]"
        if n.attr("aug") is not None:
            self.report.lose(n, "augmentation divider is presentation only")
        if self.d["array"] == "list":
            return rows, ATOM
        return self.call(self.d["array"], rows)

    def _tensor(self, n):
        shape = n.attr("shape")
        flat = "[" + ", ".join(self.e(x)[0] for x in n.kids) + "]"
        if self.name == "sympy":
            return self.call("sp.Array", flat, str(tuple(shape)))
        if self.name == "numpy":
            return f"np.array({flat}).reshape({tuple(shape)})", ATOM
        raise EditError("Tensors require the numpy or sympy target")


def branch(n: Node, sign: int) -> Node:
    """Resolve every \u00b1 (and the opposite \u2213) with one shared sign."""
    kids = tuple(branch(c, sign) for c in n.kids)
    if n.kind in ("pm", "mp"):
        plus = (n.kind == "pm") == (sign > 0)
        return Node("add" if plus else "sub", "", kids)
    return Node(n.kind, n.text, kids, n.attrs)


def has_pm(n: Node) -> bool:
    return n.kind in ("pm", "mp") or any(has_pm(c) for c in n.kids)


def to_python(root: Node, dialect="math", bindings=None, check=True):
    """Return (source, prologue, report). The source is checked with ast.parse."""
    import ast
    validate(root, complete=True)
    em = PyEmitter(dialect, bindings)
    if has_pm(root):      # both branches, as a tuple (upper sign first)
        src = f"({em.e(branch(root, +1))[0]}, {em.e(branch(root, -1))[0]})"
    else:
        src = em.e(root)[0]
    if check:
        ast.parse(src, mode="eval")
    head = [DIALECTS[dialect]["header"]]
    if "scipy.integrate" in src:
        head.append("import scipy.integrate")
    if src.startswith(("Reaction(", "Formula(")):
        head = ["from exg.chem import Reaction, Formula"]
    free = sorted(em.free | em.allbound) if dialect == "sympy" else sorted(em.free)
    if dialect == "sympy" and len(free) == 1:
        head.append(f"{free[0]} = sp.Symbol('{free[0]}')")
    elif dialect == "sympy" and free:
        head.append(f"{', '.join(free)}{',' if len(free) == 1 else ''} = sp.symbols('{' '.join(free)}')")
    elif free:
        head.append(f"# bind before evaluation: {', '.join(free)}")
    return src, "\n".join(head), list(em.report)
