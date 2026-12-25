"""Regression tests for defects found by the reviewers and by the execution-based verification."""
import pytest

from exg import N, EditError, parse_latex, to_python, to_latex, chem
from exg.emit_py import SemanticLossError


# ---- chemistry parsing and export
def test_mhchem_keeps_the_state_outside_the_charge():
    t = chem.parse_formula("SO4^2-(aq)")
    assert chem.mhchem(t) == "SO4^{2-}(aq)"
    assert chem.mhchem(chem.parse_formula("Fe^3+")) == "Fe^{3+}"
    assert chem.mhchem(chem.parse_formula("H2O(l)")) == "H2O(l)"


@pytest.mark.parametrize("bad", ["H^bad", "Na^+^2", "H^", "H^2", "(H2O", "H2O)", "", "Xx2", "H^2+3"])
def test_malformed_formulas_raise_edit_error(bad):
    with pytest.raises(EditError):
        chem.parse_formula(bad)


@pytest.mark.parametrize("bad", ["H2 + O2", "H2 -> O2 -> H2O", "-> H2O", "2 -> H2"])
def test_malformed_reactions_raise_edit_error(bad):
    with pytest.raises(EditError):
        chem.parse_reaction(bad)


def test_count_rejects_an_invalid_charge_node():
    with pytest.raises(EditError):
        chem.count(N("cion", N("cmol", N("elem", text="H")), charge="bad"))


def test_mhchem_round_trip_in_latex():
    r = chem.parse_reaction("MnO4^- + Fe^2+ + H^+ -> Mn^2+ + Fe^3+ + H2O(l)")
    assert parse_latex(to_latex(r)) == r


# ---- LaTeX parsing
def test_array_without_a_divider_is_a_plain_matrix():
    t = parse_latex(r"\begin{array}{cc} 1 & 2 \\ 3 & 4 \end{array}")
    assert t.kind == "matrix" and t.attr("aug") is None and t.attr("rows") == 2


def test_tensor_round_trip():
    t = N("tensor", *[N("num", text=str(i)) for i in range(8)], shape=(2, 2, 2))
    assert parse_latex(to_latex(t)) == t


# ---- the SymPy target
def test_sympy_approx_is_a_tolerance_not_an_equation():
    src, _, report = to_python(parse_latex(r"x \approx y"), "sympy")
    assert src.startswith("sp.Abs(") and "Eq(" not in src
    assert report and report[0].severity == "convention"


def test_sympy_uses_boolean_functions_for_logic():
    src = to_python(parse_latex(r"x < y \land y < z"), "sympy")[0]
    assert src.startswith("sp.And(")


def test_sympy_relation_operand_of_relation_is_refused():
    with pytest.raises(EditError):
        to_python(parse_latex(r"(x < y) < z"), "sympy")


# ---- loss classes and strict mode
def test_semantic_loss_stops_the_export_unless_allowed():
    pre = N("presc", N("sym", text="C"), N("num", text="6"), N("num", text="14"))
    with pytest.raises(SemanticLossError):
        to_python(pre)
    src, _, report = to_python(pre, strict=False)
    assert src == "C" and report[0].severity == "semantic"


def test_loss_classes():
    sev = lambda tex: [l.severity for l in to_python(parse_latex(tex), strict=False)[2]]
    assert sev(r"\textcolor{red}{x}") == ["typographic"]
    assert sev(r"\cancel{x}") == ["typographic"]
    assert sev(r"\cancel{x + y}") == ["semantic"]
    assert sev(r"\dot{q}") == ["convention"]
    assert sev(r"\hat{x + y}") == ["semantic"]


def test_marks_can_be_bound_to_a_meaning():
    src, _, report = to_python(parse_latex(r"\dot{q}"), "sympy", bindings={"q_dot": "sp.diff(q(t), t)"})
    assert src == "sp.diff(q(t), t)" and not report


def test_polygon_with_satellites_is_semantic():
    poly = N("polygon", N("sym", text="X"), N("sym", text="a"), N("sym", text="b"), N("sym", text="c"), n=3, rot=0)
    with pytest.raises(SemanticLossError):
        to_python(poly)
    assert to_python(N("polygon", N("sym", text="X"), n=3, rot=0))[2][0].severity == "typographic"


def test_sup_over_a_neighbourhood_is_refused_not_approximated():
    with pytest.raises(EditError):
        to_python(N("limop", N("sym", text="x"), N("num", text="0"), N("sym", text="x"), text="sup"), "sympy")


# ---- roots, products and headers
def test_real_odd_roots_in_all_targets():
    for d, src in (("math", "math.copysign(abs(-8) ** (1 / 3), -8)"), ("numpy", "np.cbrt(-8)"), ("sympy", "sp.real_root(-8, 3)")):
        assert to_python(parse_latex(r"\sqrt[3]{-8}"), d)[0] == src


def test_numpy_product_is_exact_beyond_64_bits():
    src, head, _ = to_python(parse_latex(r"\prod_{k=1}^{25} k"), "numpy")
    assert "np.prod" not in src and "import math" in head
    assert eval(src, {"math": __import__("math")}) == 15511210043330985984000000


def test_numpy_secant_family_exists():
    import numpy as np
    for f in ("sec", "csc", "cot"):
        src = to_python(parse_latex(rf"\{f} x"), "numpy")[0]
        assert "np." + f not in src
        eval(src, {"np": np, "x": 0.5})


# ---- arrays
def test_declared_shapes_select_matrix_semantics():
    shapes = {"A": (2, 2), "B": (2, 2)}
    assert to_python(parse_latex("A B"), "numpy", shapes=shapes)[0] == "A @ B"
    assert to_python(parse_latex("A B"), "sympy", shapes=shapes)[0] == "A * B"
    assert to_python(parse_latex("A B"), "numpy")[0] == "A * B"          # undeclared names are scalars
    with pytest.raises(EditError):
        to_python(parse_latex("A B"), "math", shapes=shapes)


def test_shape_errors_are_reported_at_export():
    with pytest.raises(EditError):
        to_python(parse_latex(r"\begin{pmatrix}1&2\end{pmatrix} + \begin{pmatrix}1\\2\end{pmatrix}"), "numpy")


def test_sympy_refuses_a_rebound_bound_variable():
    nested = parse_latex(r"\sum_{k=0}^{2} (k + \sum_{k=1}^{3} k)")
    with pytest.raises(EditError):
        to_python(nested, "sympy")
    assert to_python(nested, "math")[0].startswith("math.fsum(")     # scoping is correct in Python
