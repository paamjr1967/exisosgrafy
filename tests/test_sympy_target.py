"""SymPy dialect: the generated source is executed with SymPy when it is installed."""
import pytest

sp = pytest.importorskip("sympy")
from exg import parse_latex, to_python  # noqa: E402


def run(tex):
    src, head, _ = to_python(parse_latex(tex), "sympy")
    env = {}
    exec(head, env)
    return eval(src, env), env


def test_integral_sum_product_limit_derivative():
    v, _ = run(r"\int_{0}^{1} x^{2} \,\mathrm{d}x")
    assert v.doit() == sp.Rational(1, 3)
    v, env = run(r"\sum_{k=1}^{n} k")
    assert sp.simplify(v.doit() - env["n"] * (env["n"] + 1) / 2) == 0
    v, _ = run(r"\prod_{k=1}^{4} k")
    assert v.doit() == 24
    v, _ = run(r"\lim_{x \to 0} \frac{\sin(x)}{x}")
    assert v.doit() == 1
    v, env = run(r"\frac{\mathrm{d}}{\mathrm{d}x} x^{3}")
    assert sp.simplify(v.doit() - 3 * env["x"] ** 2) == 0


def test_rationals_relations_arrays():
    v, _ = run(r"\frac{1}{3} + \frac{1}{6}")
    assert v == sp.Rational(1, 2)
    v, _ = run(r"\begin{cases} 2 \, x + y = 5 \\ x - y = 1 \end{cases}")
    sol = sp.solve(v, list(v[0].free_symbols | v[1].free_symbols), dict=True)[0]
    assert {str(k): val for k, val in sol.items()} == {"x": 2, "y": 1}
    v, _ = run(r"\begin{pmatrix} 1 & 2 \\ 3 & 4 \end{pmatrix}")
    assert v.det() == -2
