"""Editor commands, hit testing, layout geometry and image export."""
import math
import random

import pytest

from exg import N, Editor, EditError, get, to_python, parse_latex
from exg.layout import render_tree, hit_test, polygon_radius, polygon_slots, mirror_box


def build_radical():
    ed = Editor()
    for kind in ("sqrt", "frac", "add", "pow"):
        ed.apply(kind)
    for leaf in (N("sym", text="x"), N("num", text="2"), N("num", text="1"), N("num", text="2")):
        ed.put(leaf)
    return ed


def test_build_undo_redo():
    ed = build_radical()
    assert to_python(ed.root)[0] == "math.sqrt((x ** 2 + 1) / 2)"
    ed.undo()
    assert get(ed.root, (0, 1)).kind == "hole"
    ed.redo()
    assert to_python(ed.root)[0] == "math.sqrt((x ** 2 + 1) / 2)"


@pytest.mark.parametrize("name", ["class", "lambda", "math", "np", "sp"])
def test_reserved_identifiers_are_rejected(name):
    ed = Editor()
    with pytest.raises(EditError):
        ed.put(N("sym", text=name))
    assert ed.root.kind == "hole" and not ed.undo_stack


def test_hit_test_selects_deepest_node():
    box = render_tree(build_radical().root)
    region = [h for h in box.hits if h[0] == (0, 0, 0, 1)][0]
    assert hit_test(box, (region[1] + region[3]) / 2, (region[2] + region[4]) / 2) == (0, 0, 0, 1)


def test_polygon_clearance():
    rng = random.Random(3)
    for n in range(3, 13):
        for _ in range(30):
            R0, rho, gap = rng.uniform(5, 30), rng.uniform(3, 15), rng.uniform(1, 4)
            r = polygon_radius(R0, rho, n, gap)
            pts = polygon_slots(0, 0, r, n, rng.uniform(0, 1))
            for i in range(n):
                assert math.hypot(*pts[i]) >= R0 + rho + gap - 1e-9
                assert math.dist(pts[i], pts[(i + 1) % n]) >= 2 * rho + gap - 1e-9


def test_recursive_polygon_and_rtl():
    s = lambda c: N("sym", text=c)
    inner = N("polygon", s("q"), s("r"), s("u"), s("v"), n=3, rot=0)
    deep = N("polygon", s("X"), N("polygon", s("b"), inner, s("c"), s("d"), s("e"), n=4, rot=0),
             s("f"), s("g"), s("h"), s("i"), s("j"), n=6, rot=0)
    assert render_tree(deep).w > 0
    b = render_tree(parse_latex(r"\sum_{k=1}^{n} \frac{x_{k}}{2} \leq \sqrt{y}"))
    bb = mirror_box(mirror_box(b))
    assert all(abs(p - q) < 1e-9 for o1, o2 in zip(b.ops, bb.ops) for p, q in zip(o1[1:3], o2[1:3]) if isinstance(p, float))


@pytest.mark.parametrize("ext", ["svg", "pdf", "eps", "png", "gif"])
def test_image_export(tmp_path, ext):
    from exg.render import export_image
    out = tmp_path / f"f.{ext}"
    export_image(parse_latex(r"\int_{0}^{1} x^{2} \,\mathrm{d}x"), str(out))
    assert out.stat().st_size > 200
