"""Pixel glyph covers, chemistry parsing and balancing, symbol catalogue."""
import random

import pytest

from exg import glyphs, chem, to_python, to_latex
from exg.symbols import build_catalogue
from exg.layout import has_glyph


def test_covers_are_exact():
    rng = random.Random(5)
    for _ in range(300):
        g = [[1 if rng.random() < 0.45 else 0 for _ in range(rng.randint(3, 16))]]
        g += [[1 if rng.random() < 0.45 else 0 for _ in range(len(g[0]))] for _ in range(rng.randint(2, 15))]
        target = {(x, y) for y, row in enumerate(g) for x, v in enumerate(row) if v}
        for cover in (glyphs.horizontal_runs(g), glyphs.vertical_runs(g), glyphs.greedy_rectangles(g)):
            assert glyphs.pixels(cover, 0) == target


def test_merged_rectangles_example():
    g = glyphs.from_strings(["###...###", "###...###", ".#######.", "...###...", "...###...", ".#######.", "###...###", "###...###"])
    assert (len(glyphs.horizontal_runs(g)), len(glyphs.vertical_runs(g)), len(glyphs.greedy_rectangles(g))) == (12, 15, 7)


REACTIONS = {"Fe + O2 -> Fe2O3": [4, 3, 2], "CH4 + O2 -> CO2 + H2O": [1, 2, 1, 2],
             "C3H8 + O2 -> CO2 + H2O": [1, 5, 3, 4], "Al + O2 -> Al2O3": [4, 3, 2],
             "KMnO4 + HCl -> KCl + MnCl2 + H2O + Cl2": [2, 16, 2, 2, 8, 5],
             "Cu + HNO3 -> Cu(NO3)2 + NO + H2O": [3, 8, 3, 2, 4],
             "Ca(OH)2 + H3PO4 -> Ca3(PO4)2 + H2O": [3, 2, 1, 6],
             "MnO4^- + Fe^2+ + H^+ -> Mn^2+ + Fe^3+ + H2O": [1, 5, 8, 1, 5, 4]}


@pytest.mark.parametrize("text,coeffs", REACTIONS.items())
def test_balancing(text, coeffs):
    assert chem.balance(chem.parse_reaction(text))[0] == coeffs


def test_periodic_table_and_export():
    assert len(chem.SYMBOLS) == 118
    assert len({chem.position(z)[:2] for z in range(1, 119)}) == 118
    r = chem.parse_reaction("Fe + O2 -> Fe2O3")
    r = chem.with_coefficients(r, chem.balance(r)[0])
    assert to_latex(r) == r"\ce{4Fe + 3O2 -> 2Fe2O3}"
    assert to_python(r)[0] == "Reaction([(4, 'Fe'), (3, 'O2')], [(2, 'Fe2O3')], arrow='->')"


def test_catalogue_has_more_than_500_symbols():
    cat = build_catalogue(lambda ch: has_glyph(ch, "rm") or has_glyph(ch, "dvs"))
    assert sum(len(v) for v in cat.values()) > 500


def test_exported_reaction_runs():
    r = chem.parse_reaction("Cu + HNO3 -> Cu(NO3)2 + NO + H2O")
    src, head, _ = to_python(chem.with_coefficients(r, chem.balance(r)[0]))
    env = {}
    exec(head, env)
    assert eval(src, env).is_balanced()
    src, head, _ = to_python(r)
    exec(head, env)
    assert not eval(src, env).is_balanced()
