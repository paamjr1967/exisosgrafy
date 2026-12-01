"""LaTeX round trips and well-formed MathML/OMML over the template catalogue."""
import xml.etree.ElementTree as ET

import pytest

from exg import N, parse_latex, to_latex, to_mathml, omml_document, to_typst, to_unicodemath, to_speech
from generators import R, reseed, scalar, broad

reseed(11)
SCALAR = [scalar(R.randint(2, 7)) for _ in range(400)]
BROAD = [broad(R.randint(1, 4)) for _ in range(400)]


@pytest.mark.parametrize("t", SCALAR + BROAD)
def test_latex_round_trip(t):
    assert parse_latex(to_latex(t)) == t


@pytest.mark.parametrize("t", BROAD)
def test_xml_well_formed(t):
    ET.fromstring(to_mathml(t))
    ET.fromstring(omml_document(t))


def test_known_outputs():
    x, two, one = N("sym", text="x"), N("num", text="2"), N("num", text="1")
    f = N("sqrt", N("frac", N("add", N("pow", x, two), one), two))
    assert to_latex(f) == r"\sqrt{\frac{x^{2} + 1}{2}}"
    assert to_typst(f) == "sqrt(frac(x^(2) + 1, 2))"
    assert to_unicodemath(f) == "√((x^(2)+1)/(2))"
    assert to_speech(f).startswith("square root of start fraction x squared")


def test_strike_maps_to_office_and_mathml():
    s = N("strike", N("sym", text="x"), dir="f", len="M")
    assert "strikeTLBR" in omml_document(s)
    assert "downdiagonalstrike" in to_mathml(s)
    assert to_latex(s) == r"\bcancel{x}"
