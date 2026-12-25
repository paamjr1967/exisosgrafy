"""Every registered node kind (90 in version 1.1): layout, markup, mirroring and export."""
import xml.etree.ElementTree as ET

import pytest

from exg import (REGISTRY, EditError, parse_latex, to_latex, to_mathml, omml_document, to_typst,
                 to_unicodemath, to_speech, to_python)
from exg.layout import render_tree, mirror_box
import kinds as K

K.reseed()
KINDS = sorted(REGISTRY)
CANONICAL = {"elem", "csub", "cgroup", "cterm"}      # chemistry parts that LaTeX reads back inside a molecule


def test_the_generator_reaches_every_kind():
    seen = set()
    for kind in KINDS:
        seen |= K.kinds_of(K.make(kind, 2))
    assert seen >= set(KINDS) and len(KINDS) == 90


@pytest.mark.parametrize("kind", KINDS)
def test_layout_markup_and_round_trip(kind):
    for _ in range(25):
        t = K.make(kind, 3)
        if kind != "hole":
            render_tree(t)
        back = parse_latex(to_latex(t))
        assert to_latex(back) == to_latex(t)                  # the LaTeX text is a fixed point
        if kind not in CANONICAL:
            assert back == t                                  # and the tree itself is recovered
        ET.fromstring(to_mathml(t))
        ET.fromstring(omml_document(t))
        to_typst(t), to_unicodemath(t), to_speech(t)


@pytest.mark.parametrize("kind", KINDS)
def test_export_either_succeeds_or_explains(kind):
    for _ in range(15):
        t = K.make(kind, 2)
        for dialect in ("math", "numpy", "sympy"):
            try:
                to_python(t, dialect, strict=False, bindings={"g1": "g"})
            except EditError:
                pass                                           # a precise message, never another exception


def test_mirroring_is_an_involution_on_300_random_trees():
    K.reseed(77)
    for _ in range(300):
        t = K.mixed(3)
        if t.kind == "hole":
            continue
        b = render_tree(t)
        assert K.boxes_close(mirror_box(mirror_box(b)), b)
