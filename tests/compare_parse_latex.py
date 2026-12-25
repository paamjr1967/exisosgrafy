"""Round trip through LaTeX into SymPy: Exisosgrafy's exporter against SymPy's own ``parse_latex``.

The same random trees are written as LaTeX by the editor.  Path A parses that LaTeX with
``sympy.parsing.latex.parse_latex`` (ANTLR backend) and evaluates the result; path B is the
Python exporter of the tree.  Both are compared with the independent oracle of ``reference.py``.
The study is a measure of how often the conventional path fails or silently disagrees on
constructs that a visual editor produces; it is not a statement about the quality of SymPy.
"""
import re
import signal
import warnings
from collections import Counter

import mpmath as mp
import sympy as sp

import reference as REF
import semantic_gen as G
import targets as T
from exg import to_latex


def _numeric(expr, env):
    subs = {}
    for s in expr.free_symbols:
        key = re.sub(r"[{}]", "", s.name)
        if key not in env:
            raise KeyError(key)
        subs[s] = sp.Float(float(env[key]), 20)
    return expr.subs(subs).evalf(20)


class _TO(BaseException):
    pass


def _alarm(seconds):
    def hit(*_):
        raise _TO()
    signal.signal(signal.SIGALRM, hit)
    signal.setitimer(signal.ITIMER_REAL, seconds)


def one(tree, env, normalise=False):
    _alarm(8)
    try:
        return _one(tree, env, normalise)
    except _TO:
        return "timeout"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


def plain(tex):
    """Minimal clean-up that a careful user would apply before handing the LaTeX to SymPy."""
    tex = tex.replace(r"\mathrm{d}", "d").replace(r"\mathrm{e}", r"\exp(1)").replace(r"\,", " ")
    tex = tex.replace(r"\left|", "|").replace(r"\right|", "|")
    tex = tex.replace(r"\left(", "(").replace(r"\right)", ")")
    return tex


def _one(tree, env, normalise=False):
    """Outcome of path A for one tree: agree / outside_domain / unparsed / silent_error."""
    from sympy.parsing.latex import parse_latex
    try:
        ref = REF.oracle(tree, T._env_for_oracle(env))
    except Exception:
        return "outside_domain"
    if isinstance(ref, (bool, list, tuple)):
        return "not_numeric"
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            expr = parse_latex(plain(to_latex(tree)) if normalise else to_latex(tree))
    except Exception:
        return "unparsed"
    try:
        try:
            val = _numeric(expr, env)
        except KeyError:
            return "unmapped_symbol"
        if val.is_real is False or val.has(sp.I, sp.zoo, sp.nan):
            return "silent_error"
        return "agree" if REF.close(ref, complex(val).real) else "silent_error"
    except Exception:
        return "silent_error"          # parsed, but the result cannot be evaluated as the formula intends


def study(n=400, seed=20261130):
    G.reseed(seed)
    out, out2, path_b = Counter(), Counter(), Counter()
    for _ in range(n):
        tree, env = G.rich_top(), G.scalar_env()
        a = one(tree, env)
        out[a] += 1
        out2[one(tree, env, normalise=True)] += 1
        if a not in ("outside_domain", "not_numeric", "timeout"):
            path_b[T.compare(tree, "sympy", env)[0]] += 1
    return dict(trees=n, parse_latex_as_written=dict(out), parse_latex_normalised=dict(out2), exisosgrafy_sympy=dict(path_b))


if __name__ == "__main__":
    print(study())
