"""Curated edge cases: precedence, domain errors, reversed bounds, arrays and exactness.

Each case lists the behaviour that the documentation promises for the three targets.  The same
table is written to paper/results.json and printed by ``python paper/verify.py``.
"""
import math
import warnings
from fractions import Fraction as F

from exg import EditError, parse_latex
import semantic_gen as G

I22 = [[1, 2], [3, 4]]
SING = [[1, 2], [2, 4]]
V3, W3 = [[1], [2], [3]], [[4], [5], [6]]
SH = {"A": (2, 2), "B": (2, 2), "S": (2, 2), "C": (2, 3), "u": (2, 1), "v": (3, 1), "w": (3, 1)}


def val(x):
    return ("value", x)


def case(cid, title, tex, env, math_, numpy_, sympy_, shapes=None):
    return dict(id=cid, title=title, tex=tex, env=env, shapes=shapes, expect=dict(math=math_, numpy=numpy_, sympy=sympy_))


CASES = [
    case("P1", "unary minus below a power", r"-x^{2}", {"x": F(3)}, val(-9), val(-9), val(-9)),
    case("P2", "power of a negation", r"(-x)^{2}", {"x": F(3)}, val(9), val(9), val(9)),
    case("P3", "right-associative power", r"2^{3^{2}}", {}, val(512), val(512), val(512)),
    case("P4", "left grouping of a power", r"(2^{3})^{2}", {}, val(64), val(64), val(64)),
    case("P5", "subtraction is left-associative", r"a - (b - c)", {"a": F(10), "b": F(4), "c": F(3)}, val(9), val(9), val(9)),
    case("P6", "product after a fraction", r"\frac{a}{b} c", {"a": F(6), "b": F(3), "c": F(2)}, val(4), val(4), val(4)),
    case("P7", "negative exponent", r"x^{-2}", {"x": F(4)}, val(1 / 16), val(1 / 16), val(1 / 16)),
    case("P8", "comparison chaining is blocked", r"(x < y) < z", {"x": F(3), "y": F(2), "z": F(1)}, val(True), val(True), ("export_error",)),
    case("P9", "true division of integers", r"\frac{7}{2}", {}, val(3.5), val(3.5), val(3.5)),
    case("R1", "real cube root of a negative number", r"\sqrt[3]{-8}", {}, val(-2), val(-2), val(-2)),
    case("R2", "principal fourth root of a negative number", r"\sqrt[4]{-16}", {},
         ("complex", complex(math.sqrt(2), math.sqrt(2))), ("complex", complex(math.sqrt(2), math.sqrt(2))), ("complex", complex(math.sqrt(2), math.sqrt(2)))),
    case("D1", "square root of a negative number", r"\sqrt{x}", {"x": F(-4)}, ("raises", "ValueError"), ("nan",), ("complex", 2j)),
    case("D2", "logarithm of zero", r"\ln x", {"x": F(0)}, ("raises", "ValueError"), ("inf", -1), ("zoo",)),
    case("D3", "division by zero", r"\frac{1}{x}", {"x": F(0)}, ("raises", "ZeroDivisionError"), ("raises", "ZeroDivisionError"), ("zoo",)),
    case("D4", "cotangent at a pole", r"\cot x", {"x": F(0)}, ("raises", "ZeroDivisionError"), ("inf", 1), ("zoo",)),
    case("D5", "factorial of a negative integer", r"(-1)!", {}, ("raises", "ValueError"), ("raises", "ValueError"), ("zoo",)),
    case("D6", "zero to the zero", r"0^{0}", {}, val(1), val(1), val(1)),
    case("S1", "reversed bounds of a sum", r"\sum_{k=3}^{1} k", {}, val(0), val(0), val(-2)),
    case("S2", "empty product", r"\prod_{k=2}^{1} k", {}, val(1), val(1), val(1)),
    case("S3", "product beyond 64 bits", r"\prod_{k=1}^{25} k", {}, val(15511210043330985984000000), val(15511210043330985984000000), val(15511210043330985984000000)),
    case("S4", "reversed bounds of an integral", r"\int_{1}^{0} x \, \mathrm{d}x", {}, val(-0.5), val(-0.5), val(-0.5)),
    case("E1", "exact rational sum", r"\frac{1}{3} + \frac{1}{6}", {}, val(0.5), val(0.5), ("exact", F(1, 2))),
    case("E2", "exact negative power of an integer", r"2^{-1}", {}, val(0.5), val(0.5), ("exact", F(1, 2))),
    case("E3", "exact fraction of a closed integer expression", r"\frac{1 + 2}{4}", {}, val(0.75), val(0.75), ("exact", F(3, 4))),
    case("E4", "approximate equality, within tolerance", r"x \approx y", {"x": F(1), "y": F(1) + F(1, 10 ** 12)}, val(True), val(True), val(True)),
    case("E5", "approximate equality, outside tolerance", r"x \approx y", {"x": F(1), "y": F(1001, 1000)}, val(False), val(False), val(False)),
    case("E6", "both signs of a quadratic root", r"\frac{-b \pm \sqrt{b^{2} - 4 a c}}{2 a}", {"a": F(1), "b": F(-3), "c": F(2)}, val((2.0, 1.0)), val((2.0, 1.0)), val((2, 1))),
    case("E7", "floor of a negative number", r"\left\lfloor -x \right\rfloor", {"x": F(3, 2)}, val(-2), val(-2), val(-2)),
    case("A1", "matrix product, not element-wise", r"A B", {"A": I22, "B": [[5, 6], [7, 8]]}, ("export_error",), val([[19, 22], [43, 50]]), val([[19, 22], [43, 50]]), shapes=SH),
    case("A2", "transpose", r"C^{T}", {"C": [[1, 2, 3], [4, 5, 6]]}, ("export_error",), val([[1, 4], [2, 5], [3, 6]]), val([[1, 4], [2, 5], [3, 6]]), shapes=SH),
    case("A3", "inverse", r"A^{-1}", {"A": I22}, ("export_error",), val([[-2, 1], [1.5, -0.5]]), val([[-2, 1], [1.5, -0.5]]), shapes=SH),
    case("A4", "inverse of a singular matrix", r"S^{-1}", {"S": SING}, ("export_error",), ("raises", "LinAlgError"), ("raises", "NonInvertibleMatrixError"), shapes=SH),
    case("A5", "determinant", r"\left| A \right|", {"A": I22}, ("export_error",), val(-2), val(-2), shapes=SH),
    case("A6", "cross product", r"v \times w", {"v": V3, "w": W3}, ("export_error",), val([[-3], [6], [-3]]), val([[-3], [6], [-3]]), shapes=SH),
    case("A7", "inner product of two column vectors", r"v \cdot w", {"v": V3, "w": W3}, ("export_error",), val(32), val(32), shapes=SH),
    case("A8", "matrix power", r"A^{2}", {"A": I22}, ("export_error",), val([[7, 10], [15, 22]]), val([[7, 10], [15, 22]]), shapes=SH),
    case("A9", "shape mismatch in a sum", r"A + u", {"A": I22, "u": [[1], [2]]}, ("export_error",), ("export_error",), ("export_error",), shapes=SH),
    case("A10", "incompatible matrix product", r"A v", {"A": I22, "v": V3}, ("export_error",), ("export_error",), ("export_error",), shapes=SH),
    case("A11", "determinant needs a square matrix", r"\left| v \right|", {"v": V3}, ("export_error",), ("export_error",), ("export_error",), shapes=SH),
    case("A12", "Euclidean norm of a vector", r"\left\| v \right\|", {"v": V3}, ("export_error",), val(math.sqrt(14)), val(math.sqrt(14)), shapes=SH),
]


def observe(dialect, tex, env, shapes):
    """Run one case on one target; return a small description of what happened."""
    import numpy as np
    import sympy as sp
    tree = parse_latex(tex)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            v, _ = G.run(tree, dialect, env, shapes, finalize=False)
            if dialect == "sympy" and not (hasattr(v, "is_Rational") and v.is_Rational):
                v = G.finalize_sympy(v)
    except EditError as ex:
        return ("export_error", str(ex))
    except Exception as ex:
        return ("raises", type(ex).__name__)
    return _classify(v, sp, np)


def _classify(v, sp, np):
    if isinstance(v, tuple):
        return ("value", tuple(_num(x, sp)[1] for x in v))
    if isinstance(v, (sp.MatrixBase, np.ndarray, list)):
        a = np.array(v.tolist() if hasattr(v, "tolist") else v, dtype=object)
        return ("value", [[float(x) for x in r] for r in a.reshape(a.shape[0], -1)] if a.ndim > 1 else float(a))
    kind, x = _num(v, sp)
    return (kind, x)


def _num(v, sp):
    if isinstance(v, (bool, np_bool())):
        return "value", bool(v)
    if hasattr(v, "item") and not hasattr(v, "evalf"):
        v = v.item()
    if isinstance(v, complex):
        return ("complex", v) if v.imag != 0 else ("value", v.real)
    if isinstance(v, (int, float)):
        if isinstance(v, float) and math.isnan(v):
            return "nan", None
        if isinstance(v, float) and math.isinf(v):
            return "inf", 1 if v > 0 else -1
        return "value", v
    if v == sp.zoo:
        return "zoo", None
    if v in (sp.true, sp.false):
        return "value", bool(v)
    if v.is_Rational:
        return "exact", F(int(v.p), int(v.q))
    c = complex(sp.N(v, 20))
    return ("complex", c) if abs(c.imag) > 1e-12 else ("value", c.real)


def np_bool():
    import numpy as np
    return np.bool_


def matches(expected, got):
    ek, gk = expected[0], got[0]
    if ek == "exact":
        return gk == "exact" and got[1] == expected[1]
    if ek == "value":
        if gk == "exact":
            got = ("value", float(got[1])); gk = "value"
        if gk != "value":
            return False
        return _close(expected[1], got[1])
    if ek in ("complex",):
        return gk == "complex" and abs(expected[1] - got[1]) <= 1e-9 * max(1, abs(expected[1]))
    if ek in ("raises", "inf", "export_error"):
        return gk == ek and (ek == "export_error" or expected[1] == got[1])
    return gk == ek


def _close(a, b):
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(_close(x, y) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-12)


def run_all():
    rows = []
    for c in CASES:
        row = dict(id=c["id"], title=c["title"], ok=True, observed={})
        for d in ("math", "numpy", "sympy"):
            got = observe(d, c["tex"], c["env"], c["shapes"])
            row["observed"][d] = got
            if not matches(c["expect"][d], got):
                row["ok"] = False
        rows.append(row)
    return rows
