"""Python source emitters (math, numpy, sympy dialects) with precedence-aware parentheses.

Every lowering is decided from two pieces of static information: the precedence of the
sub-expression and its array shape.  Shapes are inferred from matrix and tensor literals and from
optional declarations (``shapes={"A": (2, 2)}``); an identifier without a declaration is a scalar.
"""
import ast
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
SYMPY_LOGIC = {"land": "And", "lor": "Or", "iff": "Equivalent", "implies": "Implies", "lnot": "Not"}
ATOMS = {"num", "sym", "const"}
APPROX_TOL = "1e-9"

# ---------------------------------------------------------------- loss policy
# Three classes of information that a Python target cannot keep.  A construct of class "semantic"
# changes what the formula says, so the export stops unless the caller opts in with strict=False.
TYPOGRAPHIC, CONVENTION, SEMANTIC = "typographic", "convention", "semantic"
LOSS_POLICY = {
    "style": (TYPOGRAPHIC, "colour, size and weight do not change the value"),
    "strike": (TYPOGRAPHIC + " on an atom, " + SEMANTIC + " otherwise",
               "a stroke through a compound term may mean cancellation"),
    "polygon": (TYPOGRAPHIC + " without satellites, " + SEMANTIC + " with satellites",
                "satellites carry content that the base does not contain"),
    "matrix (divider)": (TYPOGRAPHIC, "the augmentation divider does not change the entries"),
    "accent": (CONVENTION + " on an identifier, " + SEMANTIC + " on a compound",
               "the mark becomes a suffix such as x_dot; the relation to x is not encoded"),
    "approx": (CONVENTION, "lowered to a relative tolerance of 1e-9"),
    "presc": (SEMANTIC, "isotope and index positions are not representable"),
    "angle": (SEMANTIC, "the angle between two rays is not an identifier"),
}


class SemanticLossError(EditError):
    """Raised when a construct would lose meaning (not only appearance) in the target."""


class Loss(str):
    """One entry of the loss report; behaves as text and carries its class."""

    def __new__(cls, text, severity):
        obj = super().__new__(cls, text)
        obj.severity = severity
        return obj


class Report(list):
    """Collects every construct that a target cannot preserve."""

    def __init__(self, strict=True):
        super().__init__()
        self.strict = strict

    def lose(self, node, why, severity=TYPOGRAPHIC):
        entry = Loss(f"{node.kind}: {why}", severity)
        if severity == SEMANTIC and self.strict:
            raise SemanticLossError(f"{entry}. Export stopped because this changes the meaning; "
                                    f"declare a binding or export with strict=False to keep the base only")
        self.append(entry)

    def counts(self):
        out = {TYPOGRAPHIC: 0, CONVENTION: 0, SEMANTIC: 0}
        for item in self:
            out[item.severity] += 1
        return out


def _isint(n):
    """True for a closed expression built from integer literals (exact in the SymPy target)."""
    k = n.kind
    if k == "num":
        return n.text.isdigit()
    if k in ("add", "sub", "mul", "dot"):
        return all(_isint(c) for c in n.kids)
    if k in ("neg", "paren"):
        return _isint(n.kids[0])
    if k == "pow":
        return _isint(n.kids[0]) and n.kids[1].kind == "num" and n.kids[1].text.isdigit()
    return False


def _is_vec(s):
    return len(s) == 2 and 1 in s


def product_kind(kind, sa, sb):
    """Classify a product from the shapes of its operands."""
    if not sa and not sb:
        return "scalar"
    if not sa or not sb:
        return "scale"
    if len(sa) != 2 or len(sb) != 2:
        raise EditError("Products of arrays of rank above 2 are not supported")
    if kind == "dot" and _is_vec(sa) and _is_vec(sb) and max(sa) == max(sb):
        return "inner"             # two vectors of equal length; other shapes follow the matrix rule
    if sa[1] != sb[0]:
        raise EditError(f"Shape mismatch in the matrix product: {sa} and {sb}")
    return "matmul"


class PyEmitter:
    def __init__(self, dialect="math", bindings=None, shapes=None, strict=True):
        self.d, self.name = DIALECTS[dialect], dialect
        self.bindings = bindings or {}
        self.shapes = {k: tuple(v) for k, v in (shapes or {}).items()}
        self.report = Report(strict)
        self.free, self.bound, self.allbound = set(), [], set()
        self._sh, self._root = {}, None

    # ------------------------------------------------------------ shapes
    def sh(self, n):
        hit = self._sh.get(id(n))
        if hit is None:
            hit = (n, self._shape(n))
            self._sh[id(n)] = hit          # the node is kept alive, so its id cannot be reused
        return hit[1]

    def _sym_name(self, n):
        return n.text + (f"_{n.attr('font')}" if n.attr("font") else "")

    def _shape(self, n):
        k = n.kind
        if k == "sym":
            return self.shapes.get(self._sym_name(n), ())
        if k == "accent":
            base = n.kids[0]
            if base.kind == "sym":
                return self.shapes.get(f"{base.text}_{n.attr('kind')}", ())
            return self.sh(base)
        if k in ("style", "strike", "polygon", "angle", "paren", "presc"):
            return self.sh(n.kids[0])
        if k == "matrix":
            r, c = n.attr("rows"), n.attr("cols")
            if r * c != len(n.kids):
                raise EditError("Matrix shape does not match its cells")
            if any(self.sh(x) for x in n.kids):
                raise EditError("Block matrices are not supported")
            return (r, c)
        if k == "tensor":
            if any(self.sh(x) for x in n.kids):
                raise EditError("Tensor entries must be scalars")
            return tuple(n.attr("shape"))
        if k in ("add", "sub", "pm", "mp"):
            a, b = self.sh(n.kids[0]), self.sh(n.kids[1])
            if a != b:
                raise EditError(f"Shape mismatch in {k}: {a} and {b}")
            return a
        if k == "neg":
            return self.sh(n.kids[0])
        if k in ("mul", "dot"):
            sa, sb = self.sh(n.kids[0]), self.sh(n.kids[1])
            pk = product_kind(k, sa, sb)
            return {"scalar": (), "inner": (), "scale": sa or sb, "matmul": (sa[0], sb[1]) if pk == "matmul" else ()}[pk]
        if k == "cross":
            sa, sb = self.sh(n.kids[0]), self.sh(n.kids[1])
            if not sa and not sb:
                return ()
            if _is_vec(sa) and sa == sb and max(sa) == 3:
                return sa
            raise EditError(f"The cross product needs two 3-vectors, not {sa} and {sb}")
        if k in ("frac", "sfrac", "ldiv"):
            sa, sb = self.sh(n.kids[0]), self.sh(n.kids[1])
            if sb:
                raise EditError("Division by an array is not defined")
            return sa
        if k == "pow":
            sb, se = self.sh(n.kids[0]), self.sh(n.kids[1])
            if se:
                raise EditError("An array cannot be an exponent")
            if not sb:
                return ()
            op = self._array_power(n)
            if op == "T":
                return tuple(reversed(sb)) if len(sb) == 2 else sb
            if len(sb) != 2 or sb[0] != sb[1]:
                raise EditError("Matrix powers need a square matrix")
            return sb
        if k == "abs":
            s = self.sh(n.kids[0])
            if not s:
                return ()
            if len(s) == 2 and s[0] == s[1] and s[0] > 1:
                return ()
            raise EditError("|A| is the determinant and needs a square matrix; use the norm for vectors")
        if k == "norm":
            self.sh(n.kids[0])
            return ()
        if k in ("eq", "ne"):
            a, b = self.sh(n.kids[0]), self.sh(n.kids[1])
            if a != b:
                raise EditError(f"Shape mismatch in {k}: {a} and {b}")
            return ()
        for c in n.kids:                         # every other kind is defined for scalars only
            if self.sh(c):
                raise EditError(f"{k} is not defined for array operands")
        return ()

    def _array_power(self, n):
        """Meaning of base ** exponent for an array base: 'T', 'inv' or a non-negative integer."""
        e = n.kids[1]
        if e.kind == "sym" and e.text in ("T", "\u22a4"):
            return "T"
        if e.kind == "neg" and e.kids[0].kind == "num" and e.kids[0].text == "1":
            return "inv"
        if e.kind == "num" and e.text.isdigit():
            return int(e.text)
        raise EditError("Array powers must be T (transpose), -1 (inverse) or a non-negative integer")

    # ------------------------------------------------------------ helpers
    def wrap(self, node, need):
        src, prec = self.e(node)
        return f"({src})" if prec < need else src

    def call(self, fn, *args):
        return f"{fn}({', '.join(args)})", ATOM

    def fn(self, name):
        if self.name in ("math", "numpy") and name in {"sec", "csc", "cot"}:
            return {"sec": "1 / ", "csc": "1 / ", "cot": "1 / "}[name] + self.d["f"] + {"sec": "cos", "csc": "sin", "cot": "tan"}[name]
        if name == "ln":
            name = "log"
        if self.name == "numpy" and name in {"asin", "acos", "atan", "asinh", "acosh", "atanh"}:
            name = "arc" + name[1:]
        return self.d["f"] + name

    def e(self, n: Node):
        shape = self.sh(n)             # also validates the shapes of every operation
        if self.name == "math" and n is not self._root and shape:
            raise EditError("Array arithmetic needs the numpy or sympy target")
        return self._e(n)

    def _name_or_binding(self, name, node):
        if name in self.bindings:
            return self.bindings[name], ATOM
        if name not in self.bound:
            self.free.add(name)
        return name, ATOM

    def _e(self, n: Node):
        k = n.kind
        if k == "hole":
            raise EditError("Fill every empty slot before exporting")
        if k == "num":
            if not NUM_RE.match(n.text):
                raise EditError(f"Invalid number {n.text!r}")
            return n.text, ATOM
        if k == "sym":
            name = self._sym_name(n)
            if name not in self.bound:
                self.free.add(name)
            return name, ATOM
        if k == "const":
            return self.d["const"][n.text], ATOM
        if k == "accent":       # naming convention: x with a bar -> x_bar, v with dots -> v_ddot
            base = n.kids[0]
            if base.kind == "sym":
                name = f"{base.text}_{n.attr('kind')}"
                if name in self.bindings:
                    return self.bindings[name], ATOM
                self.report.lose(n, f"mark exported as the identifier {name}; its relation to {base.text} is not encoded",
                                 CONVENTION)
                return self.e(Node("sym", name, (), base.attrs))
            self.report.lose(n, "accent on a compound base is not representable", SEMANTIC)
            return self.e(base)
        if k == "style":
            self.report.lose(n, "colour, size or weight dropped", TYPOGRAPHIC)
            return self.e(n.kids[0])
        if k == "strike":
            atom = n.kids[0].kind in ATOMS
            self.report.lose(n, "stroke dropped" if atom else "stroke through a compound term (cancellation?) dropped",
                             TYPOGRAPHIC if atom else SEMANTIC)
            return self.e(n.kids[0])
        if k == "polygon":
            sats = n.kids[1:]
            self.report.lose(n, "polygon dropped" if not sats else f"{len(sats)} satellite(s) dropped",
                             SEMANTIC if sats else TYPOGRAPHIC)
            return self.e(n.kids[0])
        if k == "angle":
            self.report.lose(n, "angle sign dropped", SEMANTIC)
            return self.e(n.kids[0])
        if k == "glyph":
            if n.text in self.bindings:
                return self.bindings[n.text], ATOM
            raise EditError(f"Custom glyph {n.text!r} needs a semantic binding")
        if k in ("frac", "sfrac", "ldiv") and self.name == "sympy" and all(_isint(c) for c in n.kids):
            return self.call("sp.Rational", self.e(n.kids[0])[0], self.e(n.kids[1])[0])
        if k in SYMPY_REL and self.name == "sympy" and not self.sh(n.kids[0]):
            if any(c.kind in SYMPY_REL or c.kind in SYMPY_LOGIC for c in n.kids):
                raise EditError("In the sympy target a relation cannot be an operand of another relation")
            return self.call(f"sp.{SYMPY_REL[k]}", self.wrap(n.kids[0], LAMBDA + 1), self.wrap(n.kids[1], LAMBDA + 1), "evaluate=False")
        if k in SYMPY_LOGIC and self.name == "sympy":      # Python's and/or/== cannot combine SymPy relations
            return self.call(f"sp.{SYMPY_LOGIC[k]}", *[self.e(c)[0] for c in n.kids])
        if k in ("add", "sub", "mul", "dot", "cross", "frac", "sfrac", "ldiv", "eq", "ne") and (
                self.sh(n.kids[0]) or self.sh(n.kids[1])):
            return self._array_binary(n)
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
            if self.sh(n.kids[0]):
                return self._array_pow(n)
            b, ex = n.kids
            if self.name == "sympy" and _isint(b) and ex.kind == "neg" and _isint(ex.kids[0]):
                return f"sp.Integer({self.e(b)[0]}) ** {self.wrap(ex, UNARY)}", POW
            return f"{self.wrap(b, ATOM)} ** {self.wrap(ex, UNARY)}", POW
        if k == "subs":
            b, i = n.kids
            if b.kind == "sym" and i.kind in ("num", "sym") and i.text.isalnum():
                return self.e(Node("sym", f"{b.text}_{i.text}", (), b.attrs))
            return f"{self.wrap(b, ATOM)}[{self.e(i)[0]}]", ATOM
        if k == "subsup":
            b, i, x = n.kids
            return self.e(Node("pow", "", (Node("subs", "", (b, i)), x)))
        if k == "presc":
            self.report.lose(n, "prescripts (isotope or index positions) are not representable", SEMANTIC)
            return self.e(n.kids[0])
        if k == "sqrt":
            return self.call(self.fn("sqrt"), self.e(n.kids[0])[0])
        if k == "root":
            return self._root_of(n)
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
            s = self.sh(n.kids[0])
            if s:
                inner = self.wrap(n.kids[0], ATOM)
                return (f"{inner}.det()", ATOM) if self.name == "sympy" else self.call("np.linalg.det", self.e(n.kids[0])[0])
            return self.call("sp.Abs" if self.name == "sympy" else "abs", self.e(n.kids[0])[0])
        if k == "norm":
            if not self.sh(n.kids[0]):
                return self.call("sp.Abs" if self.name == "sympy" else "abs", self.e(n.kids[0])[0])
            fn = {"math": "math.hypot(*{})", "numpy": "np.linalg.norm({})", "sympy": "sp.Matrix({}).norm()"}[self.name]
            return fn.format(self.e(n.kids[0])[0]), ATOM
        if k in ("floor", "ceil"):
            fn = {"math": "math.", "numpy": "np.", "sympy": "sp."}[self.name]
            name = {"sympy": {"floor": "floor", "ceil": "ceiling"}}.get(self.name, {"floor": "floor", "ceil": "ceil"})[k]
            return self.call(fn + name, self.e(n.kids[0])[0])
        if k == "approx":
            return self._approx(n)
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

    # ------------------------------------------------------------ pieces
    def _bind(self, var):
        if var.kind != "sym":
            raise EditError("Bound variable must be an identifier")
        if var.text in self.bound and self.name == "sympy":
            # SymPy identifies symbols by name, so a nested operator that rebinds the name of an
            # enclosing one makes the two scopes collide (it can raise InconsistentAssumptions)
            raise EditError(f"Bound variable {var.text!r} is rebound inside its own scope; rename the inner variable for the SymPy target")
        self.bound.append(var.text)
        self.allbound.add(var.text)
        return var.text

    def _root_of(self, n):
        """n-th root.  An odd integer index gives the real root; any other index the principal root."""
        idx, arg = n.kids
        odd = idx.kind == "num" and idx.text.isdigit() and int(idx.text) % 2 == 1 and int(idx.text) >= 3
        if self.name == "sympy":
            return self.call("sp.real_root" if odd else "sp.root", self.e(arg)[0], self.e(idx)[0])
        if odd:
            x, m = self.e(arg)[0], idx.text
            if self.name == "math":
                return f"math.copysign(abs({x}) ** (1 / {m}), {x})", ATOM
            if m == "3":
                return self.call("np.cbrt", x)
            return f"np.sign({x}) * np.abs({x}) ** (1 / {m})", MUL
        return f"{self.wrap(arg, ATOM)} ** (1 / {self.wrap(idx, MUL + 1)})", POW

    def _approx(self, n):
        a, b = n.kids
        self.report.lose(n, f"lowered to a relative tolerance of {APPROX_TOL}", CONVENTION)
        if self.name == "sympy":
            x, y = self.e(a)[0], self.e(b)[0]
            return (f"sp.Abs(({x}) - ({y})) <= sp.Float('{APPROX_TOL}') * sp.Max(sp.Abs({x}), sp.Abs({y}))", CMP)
        if self.name == "math":
            return self.call("math.isclose", self.e(a)[0], self.e(b)[0])
        return self.call("np.isclose", self.e(a)[0], self.e(b)[0], f"rtol={APPROX_TOL}", "atol=0.0")

    def _array_binary(self, n):
        k = n.kind
        a, b = n.kids
        sa, sb = self.sh(a), self.sh(b)
        if self.name == "math":
            raise EditError("Array arithmetic needs the numpy or sympy target")
        np_, sp_ = self.name == "numpy", self.name == "sympy"
        if k in ("add", "sub"):
            op, p = BIN[k]
            return f"{self.wrap(a, p)} {op} {self.wrap(b, p + 1)}", p
        if k in ("eq", "ne"):
            if np_:
                src = f"np.array_equal({self.e(a)[0]}, {self.e(b)[0]})"
                return (src, ATOM) if k == "eq" else (f"not {src}", NOT)
            return f"{self.wrap(a, CMP + 1)} {'==' if k == 'eq' else '!='} {self.wrap(b, CMP + 1)}", CMP
        if k in ("frac", "sfrac", "ldiv"):
            return f"{self.wrap(a, MUL)} / {self.wrap(b, MUL + 1)}", MUL
        if k == "cross":
            if not sa and not sb:
                return f"{self.wrap(a, MUL)} * {self.wrap(b, MUL + 1)}", MUL
            if np_:
                return (f"np.cross(np.ravel({self.e(a)[0]}), np.ravel({self.e(b)[0]})).reshape({sa})", ATOM)
            return f"{self.wrap(a, ATOM)}.cross({self.e(b)[0]})", ATOM
        pk = product_kind(k, sa, sb)
        if pk == "inner":
            if np_:
                return self.call("np.dot", f"np.ravel({self.e(a)[0]})", f"np.ravel({self.e(b)[0]})")
            return f"{self.wrap(a, ATOM)}.dot({self.e(b)[0]})", ATOM
        op = "@" if (np_ and pk == "matmul") else "*"
        return f"{self.wrap(a, MUL)} {op} {self.wrap(b, MUL + 1)}", MUL

    def _array_pow(self, n):
        if self.name == "math":
            raise EditError("Array arithmetic needs the numpy or sympy target")
        base = n.kids[0]
        op = self._array_power(n)
        if self.name == "numpy":
            b = self.e(base)[0]
            if op == "T":
                return f"{self.wrap(base, ATOM)}.T", ATOM
            if op == "inv":
                return self.call("np.linalg.inv", b)
            return self.call("np.linalg.matrix_power", b, str(op))
        if op == "T":
            return f"{self.wrap(base, ATOM)}.T", ATOM
        if op == "inv":
            return f"{self.wrap(base, ATOM)}.inv()", ATOM
        return f"{self.wrap(base, ATOM)} ** {op}", POW

    def _bigop(self, n):
        k = n.kind
        v, lo, hi, body = n.kids
        lo_s, hi_s = self.e(lo)[0], self.wrap(hi, ADD)
        name = self._bind(v)
        b = self.e(body)[0]
        self.bound.pop()
        if self.name == "sympy" and k in ("sum", "prod"):
            return self.call("sp.Sum" if k == "sum" else "sp.Product", b, f"({name}, {lo_s}, {self.e(hi)[0]})")
        gen = f"{b} for {name} in range({lo_s}, {hi_s} + 1)"
        if k == "sum":
            return (f"math.fsum({gen})" if self.name == "math" else f"sum({gen})"), ATOM
        if k == "prod":
            return f"math.prod({gen})", ATOM      # exact for integers; np.prod would wrap at 2**63
        if k == "bigcup":
            return f"set().union(*({gen}))", ATOM
        if k == "bigcap":
            return f"set.intersection(*({gen}))", ATOM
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
        if n.kind == "limop":
            raise EditError("sup, inf, max and min over a neighbourhood have no Python lowering")
        if self.name != "sympy":
            raise EditError(f"{n.kind} requires the sympy target")
        if n.kind == "deriv":
            name = self._bind(n.kids[1]); b = self.e(n.kids[0])[0]; self.bound.pop()
            return self.call("sp.Derivative", b, name)
        v, to, body = n.kids
        t = self.e(to)[0]
        name = self._bind(v); b = self.e(body)[0]; self.bound.pop()
        return self.call("sp.Limit", b, name, t)

    def _rows(self, n):
        r, c = n.attr("rows"), n.attr("cols")
        if r * c != len(n.kids):
            raise EditError("Matrix shape does not match its cells")
        cells = [self.e(x)[0] for x in n.kids]
        return ["[" + ", ".join(cells[i * c:(i + 1) * c]) + "]" for i in range(r)]

    def _matrix(self, n):
        self.sh(n)
        rows = "[" + ", ".join(self._rows(n)) + "]"
        if n.attr("aug") is not None:
            self.report.lose(n, "augmentation divider dropped; the entries are unchanged", TYPOGRAPHIC)
        if self.d["array"] == "list":
            return rows, ATOM
        return self.call(self.d["array"], rows)

    def _tensor(self, n):
        shape = n.attr("shape")
        self.sh(n)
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


def to_python(root: Node, dialect="math", bindings=None, check=True, shapes=None, strict=True):
    """Return (source, prologue, report). The source is checked with ast.parse.

    ``shapes`` declares array-valued identifiers, e.g. {"A": (2, 2), "v": (3, 1)}.  With
    ``strict=True`` (default) a construct whose loss changes the meaning raises SemanticLossError;
    with ``strict=False`` the base is exported and the loss is listed in the report.
    """
    validate(root, complete=True)
    em = PyEmitter(dialect, bindings, shapes, strict)
    if has_pm(root):      # both branches, as a tuple (upper sign first)
        em._root = None
        src = f"({em.e(branch(root, +1))[0]}, {em.e(branch(root, -1))[0]})"
    else:
        em._root = root
        src = em.e(root)[0]
    if check:
        ast.parse(src, mode="eval")
    head = [DIALECTS[dialect]["header"]]
    if dialect == "numpy" and "math." in src:
        head.insert(0, "import math")
    if "scipy.integrate" in src:
        head.append("import scipy.integrate")
    if src.startswith(("Reaction(", "Formula(")):
        head = ["from exg.chem import Reaction, Formula"]
    free = sorted(em.free | em.allbound) if dialect == "sympy" else sorted(em.free)
    if dialect == "sympy" and len(free) == 1:
        head.append(f"{free[0]} = sp.Symbol('{free[0]}')")
    elif dialect == "sympy" and free:
        head.append(f"{', '.join(free)} = sp.symbols('{' '.join(free)}')")
    elif free:
        head.append(f"# bind before evaluation: {', '.join(free)}")
    return src, "\n".join(head), list(em.report)
