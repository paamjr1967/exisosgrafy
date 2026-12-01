"""Builds the Tkinter window against a stand-in toolkit and triggers every button and key."""
import importlib
import sys

import pytest

from fake_tk import make_modules, Widget


@pytest.fixture
def app(monkeypatch):
    for name, mod in make_modules().items():
        monkeypatch.setitem(sys.modules, name, mod)
    monkeypatch.delitem(sys.modules, "exg.gui.app", raising=False)
    Widget.registry.clear()
    mod = importlib.import_module("exg.gui.app")
    yield mod.App(), mod
    sys.modules.pop("exg.gui.app", None)


class Ev:
    def __init__(self, char="", x=20, y=20, state=0):
        self.char, self.x, self.y, self.state = char, x, y, state


def test_every_button_runs(app):
    a, mod = app
    buttons = [w for w in Widget.registry if "command" in w.kw]
    assert len(buttons) > 80
    for w in list(buttons):
        a.c.clear()
        a.c.atom("x")
        if type(w).__name__ == "Scale":
            w.kw["command"]("30")      # Tk passes the new value to Scale callbacks
        else:
            w.kw["command"]()          # errors are caught by App.run and shown in the status bar
    assert a.status.get()


def test_keys_and_click(app):
    a, mod = app
    for seq, fn in a.canvas.bindings.items():
        if fn is not None and seq != "<Key>":
            fn(Ev())
    a.c.clear()
    a._key(Ev("1")); a._key(Ev("2"))
    assert a.c.root.text == "12"
    a._click(Ev(x=30, y=30))
    for seq, fn in a.root.bindings.items():
        fn(Ev())


def test_glyph_editor_and_periodic_table(app):
    a, mod = app
    g = mod.GlyphEditor(a)
    g.toggle(Ev(x=5, y=5)); g.toggle(Ev(x=30, y=5))
    g.gid.set("star"); g.bind.set("s")
    g.insert()
    assert a.c.python_source() == "s"
    a._periodic_table()
    a.query.set("integral"); a._search(); a._insert_found()
