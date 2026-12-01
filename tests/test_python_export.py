"""Python code generation: structure, numerical value and dialect behaviour."""
import ast
import math

import pytest

from exg import N, EditError, parse_latex, to_python
from generators import R, reseed, scalar, full_parens, evaluate, VARS

reseed()
TREES = [scalar(R.randint(2, 7)) for _ in range(600)]


@pytest.mark.parametrize("i", range(0, 600, 1))
def test_syntax_tree_matches_bracketed_reference(i):
    t = TREES[i]
    src, _, _ = to_python(t)
    assert ast.dump(ast.parse(src, mode="eval")) == ast.dump(ast.parse(full_parens(t), mode="eval"))


def test_numeric_oracle():
    rng = __import__("random").Random(7)
    for t in TREES:
        env = {v: rng.uniform(0.5, 2.0) for v in VARS}
        env.update({f"{v}_{i}": rng.uniform(0.5, 2.0) for v in VARS for i in (1, 2, 3)})
        src, _, _ = to_python(t)
        errors = (ValueError, OverflowError, ZeroDivisionError, TypeError)
        try:
            a = evaluate(t, env)
        except errors:
            a = "raise"
        try:
            b = eval(src, {"math": math, "__builtins__": {"abs": abs}}, env)
        except errors:
            b = "raise"
        if a == "raise" or b == "raise":
            assert a == b
        elif isinstance(a, complex) or isinstance(b, complex):
            assert abs(complex(a) - complex(b)) <= 1e-9 * max(1, abs(complex(a)))
        else:
            assert math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12) or (math.isnan(a) and math.isnan(b))


def test_minimal_parentheses():
    x, two, one = N("sym", text="x"), N("num", text="2"), N("num", text="1")
    f = N("sqrt", N("frac", N("add", N("pow", x, two), one), two))
    assert to_python(f)[0] == "math.sqrt((x ** 2 + 1) / 2)"
    assert to_python(N("pow", N("neg", x), two))[0] == "(-x) ** 2"
    assert to_python(N("neg", N("pow", x, two)))[0] == "-x ** 2"
    a, b, c = (N("sym", text=s) for s in "abc")
    assert to_python(N("sub", a, N("sub", b, c)))[0] == "a - (b - c)"
    assert to_python(N("sub", N("sub", a, b), c))[0] == "a - b - c"


def test_plus_minus_gives_both_branches():
    q = parse_latex(r"\frac{-b \pm \sqrt{b^{2} - 4 \, a \, c}}{2 \, a}")
    src = to_python(q)[0]
    assert eval(src, {"math": math, "a": 1, "b": -3, "c": 2}) == (2.0, 1.0)


def test_dialects_and_prologue():
    t = parse_latex(r"\sum_{k=1}^{n} k^{2}")
    src, head, _ = to_python(t)
    assert src == "math.fsum(k ** 2 for k in range(1, n + 1))"
    assert "n" in head and "k" not in head.split(":")[-1]
    assert eval(src, {"math": math, "n": 10}) == 385
    src, head, _ = to_python(t, "sympy")
    assert src == "sp.Sum(k ** 2, (k, 1, n))" and "sp.symbols('k n')" in head
    assert to_python(parse_latex(r"\begin{bmatrix} 1 & 2 \\ 3 & 4 \end{bmatrix}"), "numpy")[0] == "np.array([[1, 2], [3, 4]])"


def test_unsupported_constructs_name_the_target():
    with pytest.raises(EditError, match="sympy"):
        to_python(parse_latex(r"\lim_{x \to 0} x"))
    with pytest.raises(EditError, match="finite domain"):
        to_python(parse_latex(r"\forall x \in \mathbb{R} \colon x \geq 0"), "sympy")
    with pytest.raises(EditError, match="binding"):
        to_python(N("glyph", text="g"))


def test_loss_report_and_naming_convention():
    src, _, losses = to_python(parse_latex(r"\cancel{x} + \dot{q}"))
    assert src == "x + q_dot" and losses and losses[0].startswith("strike")


def test_scipy_targets():
    scipy = pytest.importorskip("scipy.integrate")
    import scipy as sc
    for tex, env, expected in [(r"\int_{0}^{1} x^{2} \,\mathrm{d}x", {}, 1 / 3),
                               (r"\int_{0}^{\pi} \sin(x) \,\mathrm{d}x", {}, 2.0),
                               (r"\prod_{k=1}^{n} k", {"n": 6}, 720.0)]:
        src = to_python(parse_latex(tex))[0]
        assert math.isclose(eval(src, {"math": math, "scipy": sc, **env}), expected, rel_tol=1e-9)
