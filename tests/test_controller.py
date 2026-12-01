"""Window behaviour without a display: every command offered by the interface."""
import pytest

from exg import EditError
from exg.gui.controller import Controller, PALETTES, ACCENTS, OUTPUT_TABS


def test_palette_commands_all_apply():
    for tab, items in PALETTES.items():
        for label, kind, attrs in items:
            c = Controller()
            c.apply(kind, **dict(attrs))
            assert c.root.kind == kind, label


def test_typing_and_outputs():
    c = Controller()
    for kind in ("sqrt", "frac", "add", "pow"):
        c.apply(kind)
    c.atom("x"); c.atom("2"); c.atom("1"); c.atom("2")
    out, losses = c.outputs()
    assert set(OUTPUT_TABS) <= set(out)
    assert out["Python"].endswith("math.sqrt((x ** 2 + 1) / 2)")
    assert not losses


def test_number_extension_and_symbols():
    c = Controller()
    c.atom("1"); c.select(()); c.atom_extend("2"); c.atom_extend(".")
    c.atom_extend("5")
    assert c.root.text == "12.5"
    c = Controller(); c.symbol("α")
    assert c.root.kind == "sym" and c.root.text == "alpha"
    with pytest.raises(EditError):
        Controller().atom("2x+")


def test_structured_templates_and_decorations():
    c = Controller()
    c.insert_matrix(2, 3, aug=2)
    assert c.root.attr("aug") == 2 and len(c.root.kids) == 6
    c = Controller(); c.insert_cases(3)
    assert len(c.root.kids) == 3
    c = Controller(); c.insert_tensor([2, 2, 2])
    assert len(c.root.kids) == 8
    c = Controller(); c.atom("X"); c.decorate_polygon(5)
    assert c.root.kind == "polygon" and len(c.root.kids) == 6
    for kind in ACCENTS:
        c = Controller(); c.atom("v"); c.decorate_accent(kind)
        assert c.root.attr("kind") == kind
    c = Controller(); c.atom("A"); c.decorate_strike("v", "L"); c.decorate_style("#c0392b", True)
    assert c.root.kind == "style" and c.root.kids[0].kind == "strike"


def test_latex_chemistry_glyph():
    c = Controller(); c.latex(r"\int_{0}^{1} x \,\mathrm{d}x")
    assert c.root.kind == "integral"
    c = Controller(); c.chemistry("Fe + O2 -> Fe2O3", balance=True)
    assert [t.kids[0].text for t in c.root.kids[0].kids] == ["4", "3"]
    c = Controller(); c.define_glyph("bowtie", [[1, 0, 1], [0, 1, 0], [1, 0, 1]], binding="c")
    assert c.python_source() == "c"


def test_render_click_navigation_history(tmp_path):
    c = Controller()
    c.latex(r"\frac{a}{b}")
    r = c.render()
    assert r.png[:4] == b"\x89PNG"
    region = [h for h in r.box.hits if h[0] == (1,)][0]
    cx, cy = (region[1] + region[3]) / 2, (region[2] + region[4]) / 2
    k = r.dpi / 72
    assert c.click((cx + r.margin) * k, (r.box.a + r.margin - cy) * k) == (1,)
    c.select_parent(); assert c.selection == ()
    c.remember(); c.clear(); c.restore(0)
    assert c.root.kind == "frac"
    c.export_image(str(tmp_path / "f.svg"))
    assert (tmp_path / "f.svg").exists()
    assert c.icon("integral", {"kind": "oint"})[:4] == b"\x89PNG"
    assert c.find_symbols("arrow")


def test_holes_navigation_and_delete():
    c = Controller(); c.apply("frac")
    first = c.selection
    c.select_next_hole(); assert c.selection != first
    c.select_next_hole(backwards=True); assert c.selection == first
    c.atom("a"); c.select((0,)); c.delete()
    assert c.selected().kind == "hole"
    c.undo(); assert c.selected().kind == "sym"
