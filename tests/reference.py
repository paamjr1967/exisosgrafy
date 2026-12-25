"""Independent numerical oracle for the three Python targets.

The oracle interprets an expression tree directly with mpmath at 40 digits.  It shares no code with
``exg.emit_py``: it does not build source, does not use precedence, and implements arrays with its
own determinant, inverse and cross product.  A value outside the real domain (square root of a
negative number, logarithm of zero, division by zero, ...) raises ``Undefined``.
"""
import mpmath as mp
from fractions import Fraction

mp.mp.dps = 40


class Undefined(Exception):
    """The expression has no real value for the given inputs."""


def mpf(x):
    if isinstance(x, Fraction):
        return mp.mpf(x.numerator) / x.denominator
    return mp.mpf(x)


def _is_int(v):
    return mp.isfinite(v) and v == mp.floor(v)


# ------------------------------------------------------------------ small linear algebra
def _shape(a):
    return (len(a), len(a[0]))


def _matmul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(len(b))) for j in range(len(b[0]))] for i in range(len(a))]


def _det(a):
    n = len(a)
    if n == 1:
        return a[0][0]
    return sum((-1) ** j * a[0][j] * _det([r[:j] + r[j + 1:] for r in a[1:]]) for j in range(n))


def _inv(a):
    n, d = len(a), _det(a)
    if d == 0:
        raise Undefined("singular matrix")
    if n == 1:
        return [[1 / d]]
    cof = [[(-1) ** (i + j) * _det([r[:j] + r[j + 1:] for k, r in enumerate(a) if k != i]) for j in range(n)] for i in range(n)]
    return [[cof[j][i] / d for j in range(n)] for i in range(n)]


def _is_arr(v):
    return isinstance(v, list)


def _map(a, f):
    return [[f(x) for x in r] for r in a]


def _zip(a, b, f):
    return [[f(x, y) for x, y in zip(r, s)] for r, s in zip(a, b)]


def _flat(a):
    return [x for r in a for x in r]


# ------------------------------------------------------------------ interpreter
FUNC = {
    "sin": mp.sin, "cos": mp.cos, "tan": mp.tan, "exp": mp.exp, "sinh": mp.sinh, "cosh": mp.cosh,
    "tanh": mp.tanh, "atan": mp.atan, "asinh": mp.asinh,
}


def ev(n, env):
    k, c = n.kind, n.kids
    E = lambda i: ev(c[i], env)
    if k == "num":
        return mp.mpf(n.text)
    if k == "sym":
        name = n.text + (f"_{n.attr('font')}" if n.attr("font") else "")
        return env[name]
    if k == "const":
        return {"pi": mp.pi, "e": mp.e}[n.text]
    if k == "paren":
        return E(0)
    if k == "subs":
        return env[f"{c[0].text}_{c[1].text}"]
    if k == "accent":
        return env[f"{c[0].text}_{n.attr('kind')}"]
    if k in ("style", "strike", "polygon", "angle"):
        return E(0)
    if k == "matrix":
        r, cc = n.attr("rows"), n.attr("cols")
        cells = [E(i) for i in range(len(c))]
        return [cells[i * cc:(i + 1) * cc] for i in range(r)]
    if k in ("add", "sub"):
        a, b = E(0), E(1)
        s = 1 if k == "add" else -1
        return _zip(a, b, lambda x, y: x + s * y) if _is_arr(a) else a + s * b
    if k == "neg":
        a = E(0)
        return _map(a, lambda x: -x) if _is_arr(a) else -a
    if k in ("mul", "dot", "cross"):
        a, b = E(0), E(1)
        if not _is_arr(a) and not _is_arr(b):
            return a * b
        if not _is_arr(a):
            return _map(b, lambda x: a * x)
        if not _is_arr(b):
            return _map(a, lambda x: x * b)
        if k == "cross":
            u, v = _flat(a), _flat(b)
            w = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
            return [[x] for x in w] if len(a[0]) == 1 else [w]
        va, vb = 1 in _shape(a), 1 in _shape(b)
        if k == "dot" and va and vb and len(_flat(a)) == len(_flat(b)):
            return sum(x * y for x, y in zip(_flat(a), _flat(b)))
        return _matmul(a, b)
    if k in ("frac", "sfrac", "ldiv"):
        a, b = E(0), E(1)
        if b == 0:
            raise Undefined("division by zero")
        return _map(a, lambda x: x / b) if _is_arr(a) else a / b
    if k == "pow":
        b = E(0)
        if _is_arr(b):
            if n.kids[1].kind == "sym":
                return [list(r) for r in zip(*b)]           # transpose
            if n.kids[1].kind == "neg":
                return _inv(b)
            e = E(1)
            out = [[mp.mpf(int(i == j)) for j in range(len(b))] for i in range(len(b))]
            for _ in range(int(e)):
                out = _matmul(out, b)
            return out
        e = E(1)
        if b == 0 and e < 0:
            raise Undefined("zero to a negative power")
        if b < 0 and not _is_int(e):
            raise Undefined("negative base, fractional exponent")
        return mp.power(b, e)
    if k == "sqrt":
        a = E(0)
        if a < 0:
            raise Undefined("sqrt of a negative number")
        return mp.sqrt(a)
    if k == "root":
        m, a = E(0), E(1)
        if int(m) % 2 == 1:
            return mp.sign(a) * mp.power(abs(a), mp.mpf(1) / m)
        if a < 0:
            raise Undefined("even root of a negative number")
        return mp.power(a, mp.mpf(1) / m)
    if k == "func":
        a, f = E(0), n.text
        if f in FUNC:
            return FUNC[f](a)
        if f in ("log", "ln"):
            if a <= 0:
                raise Undefined("log of a non-positive number")
            return mp.log(a)
        if f in ("sec", "csc", "cot"):
            d = {"sec": mp.cos, "csc": mp.sin, "cot": mp.tan}[f](a)
            if abs(d) < mp.mpf(10) ** -30:
                raise Undefined("pole")
            return 1 / d
        if f == "asin" or f == "acos":
            if abs(a) > 1:
                raise Undefined("outside [-1, 1]")
            return mp.asin(a) if f == "asin" else mp.acos(a)
        if f == "acosh":
            if a < 1:
                raise Undefined("acosh below 1")
            return mp.acosh(a)
        if f == "atanh":
            if abs(a) >= 1:
                raise Undefined("atanh outside (-1, 1)")
            return mp.atanh(a)
        raise KeyError(f)
    if k == "logb":
        b, a = E(0), E(1)
        if b <= 0 or b == 1 or a <= 0:
            raise Undefined("logarithm domain")
        return mp.log(a) / mp.log(b)
    if k == "fact":
        a = E(0)
        if a < 0 or not _is_int(a):
            raise Undefined("factorial domain")
        return mp.factorial(int(a))
    if k == "abs":
        a = E(0)
        return _det(a) if _is_arr(a) else abs(a)
    if k == "norm":
        a = E(0)
        return mp.sqrt(sum(x * x for x in _flat(a))) if _is_arr(a) else abs(a)
    if k == "floor":
        return mp.floor(E(0))
    if k == "ceil":
        return mp.ceil(E(0))
    if k in ("sum", "prod"):
        v, lo, hi = c[0], E(1), E(2)
        if not (_is_int(lo) and _is_int(hi)):
            raise Undefined("non-integer bounds")
        acc = mp.mpf(0) if k == "sum" else mp.mpf(1)
        for i in range(int(lo), int(hi) + 1):
            term = ev(c[3], {**env, v.text: mp.mpf(i)})
            acc = acc + term if k == "sum" else acc * term
        return acc
    if k == "integral":
        lo, hi, var = E(0), E(1), c[3].text
        try:
            return mp.quad(lambda t: ev(c[2], {**env, var: t}), [lo, hi])
        except (ValueError, ZeroDivisionError, Undefined) as ex:
            raise Undefined(str(ex))
    if k in ("eq", "ne", "lt", "gt", "le", "ge"):
        a, b = E(0), E(1)
        if _is_arr(a):
            same = a == b
            return same if k == "eq" else not same
        if abs(a - b) <= mp.mpf("1e-12") * max(abs(a), abs(b), 1):
            # operands tie to within double-precision rounding: the answer depends on rounding
            # noise, so the comparison cannot be checked against a floating-point target
            raise Undefined("tie within rounding")
        return {"eq": a == b, "ne": a != b, "lt": a < b, "gt": a > b, "le": a <= b, "ge": a >= b}[k]
    if k == "approx":
        a, b = E(0), E(1)
        return abs(a - b) <= mp.mpf("1e-9") * max(abs(a), abs(b))
    if k == "land":
        return bool(E(0)) and bool(E(1))
    if k == "lor":
        return bool(E(0)) or bool(E(1))
    if k == "lnot":
        return not E(0)
    if k == "implies":
        return (not E(0)) or bool(E(1))
    if k == "iff":
        return bool(E(0)) == bool(E(1))
    if k == "cases":
        return tuple(E(i) for i in range(len(c)))
    if k in ("pm", "mp"):
        raise Undefined("branches are evaluated by the caller")
    raise KeyError(k)


def branches(n):
    """Resolve each plus-minus with one shared sign; return a tuple of the two oracle trees."""
    from exg import Node

    def pick(x, sign):
        kids = tuple(pick(y, sign) for y in x.kids)
        if x.kind in ("pm", "mp"):
            plus = (x.kind == "pm") == (sign > 0)
            return Node("add" if plus else "sub", "", kids)
        return Node(x.kind, x.text, kids, x.attrs)
    return pick(n, 1), pick(n, -1)


def oracle(n, env):
    """Value of a tree, or a tuple of two values when it contains a plus-minus sign."""
    from exg.emit_py import has_pm
    if has_pm(n):
        a, b = branches(n)
        return (ev(a, env), ev(b, env))
    return ev(n, env)


# ------------------------------------------------------------------ comparison with a target value
def close(ref, got, rel=1e-8, absol=1e-9):
    """Compare an oracle value with a value produced by generated code (float, ndarray, sympy)."""
    import numpy as np
    if isinstance(ref, tuple):
        return isinstance(got, tuple) and len(ref) == len(got) and all(close(a, b, rel, absol) for a, b in zip(ref, got))
    if isinstance(ref, bool):
        return bool(got) == ref
    if isinstance(ref, list):
        arr = np.array(got.tolist() if hasattr(got, "tolist") else got, dtype=object)
        flat = _flat(ref)
        vals = list(arr.reshape(-1))
        return len(flat) == len(vals) and all(close(a, b, rel, absol) for a, b in zip(flat, vals))
    if hasattr(got, "item") and not hasattr(got, "evalf"):
        got = got.item()                      # numpy scalar -> Python scalar
    try:
        if isinstance(got, complex):
            return False
        g = mp.mpf(str(got.evalf(30))) if hasattr(got, "evalf") else mp.mpf(got)
    except (TypeError, ValueError):
        return False
    if isinstance(g, mp.mpc):
        return False
    return abs(ref - g) <= max(absol, rel * abs(ref))
