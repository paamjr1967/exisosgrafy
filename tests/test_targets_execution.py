"""Execution-based verification: generated code is run and compared with an independent oracle.

The oracle (tests/reference.py) interprets the tree with mpmath and shares no code with the
emitters.  Scalar trees cover the whole scalar catalogue including large operators, factorials,
roots, relations and logic; array trees use declared shapes; the edge-case table records the
behaviour of each target at singular points.
"""
import pytest

pytest.importorskip("mpmath")
pytest.importorskip("sympy")
pytest.importorskip("scipy")

import semantic_gen as G   # noqa: E402
import targets as T        # noqa: E402
import edge_cases as EC    # noqa: E402

G.reseed(101)
SCALAR = [(G.rich_top(), G.scalar_env()) for _ in range(250)]
ARRAYS = [(G.array_top(), G.array_env()) for _ in range(250)]


@pytest.mark.parametrize("dialect", ["math", "numpy", "sympy"])
def test_scalar_targets_agree_with_the_oracle(dialect):
    out, bad = T.tally(SCALAR, dialects=(dialect,))
    assert not bad, bad[:3]
    assert out[dialect]["agree"] >= 150            # the rest lies outside the real domain


@pytest.mark.parametrize("dialect", ["numpy", "sympy"])
def test_array_targets_agree_with_the_oracle(dialect):
    out, bad = T.tally(ARRAYS, dialects=(dialect,), shapes=G.SHAPES)
    assert not bad, bad[:3]
    assert out[dialect]["agree"] >= 240


def test_math_target_rejects_array_arithmetic_instead_of_guessing():
    out, bad = T.tally(ARRAYS, dialects=("math",), shapes=G.SHAPES)
    assert not bad and out["math"]["rejected"] > 100


@pytest.mark.parametrize("row", EC.run_all(), ids=lambda r: r["id"])
def test_edge_case_table(row):
    assert row["ok"], row
