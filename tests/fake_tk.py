"""Minimal stand-in for tkinter so the window code can be exercised without a display.

It records commands and bindings, so tests can trigger every button and key handler.
"""
import types


class Var:
    default = ""

    def __init__(self, master=None, value=None):
        self._v = self.default if value is None else value

    def get(self):
        return self._v

    def set(self, v):
        self._v = v


class Widget:
    registry = []

    def __init__(self, master=None, **kw):
        self.kw, self.bindings, self.items = kw, {}, []
        Widget.registry.append(self)

    def bind(self, seq, fn=None, add=None):
        self.bindings[seq] = fn

    def configure(self, **kw):
        self.kw.update(kw)

    config = configure

    def __getattr__(self, name):          # pack, grid, add, xview, title, geometry ...
        return lambda *a, **k: None

    # widgets with content
    def insert(self, index, value):
        self.items.append(value)

    def delete(self, *a):
        self.items.clear()

    def get(self, *a):
        return "".join(map(str, self.items))

    def curselection(self):
        return (0,) if self.items else ()

    def canvasx(self, x):
        return x

    def canvasy(self, y):
        return y

    def select(self):
        return "tab0"

    def tab(self, tab, option):
        return "Python"

    def create_image(self, *a, **k):
        return 1

    def create_rectangle(self, *a, **k):
        return 1


class PhotoImage:
    def __init__(self, data=None, format=None, **kw):
        assert data, "PNG data expected"

    def width(self):
        return 400

    def height(self):
        return 120


def make_modules():
    tk = types.ModuleType("tkinter")
    for name in ("Tk", "Toplevel", "Frame", "Label", "Button", "Entry", "Text", "Listbox", "Canvas",
                 "Spinbox", "Scale", "Scrollbar"):
        setattr(tk, name, type(name, (Widget,), {}))
    tk.StringVar = Var
    tk.IntVar = type("IntVar", (Var,), {"default": 0})
    tk.BooleanVar = type("BooleanVar", (Var,), {"default": False})
    tk.DoubleVar = type("DoubleVar", (Var,), {"default": 0.0})
    tk.PhotoImage = PhotoImage
    ttk = types.ModuleType("tkinter.ttk")
    for name in ("Notebook", "Frame", "Label", "Button", "Entry", "Combobox", "Checkbutton", "Scrollbar"):
        setattr(ttk, name, type(name, (Widget,), {}))
    fd = types.ModuleType("tkinter.filedialog")
    fd.asksaveasfilename = lambda **k: ""
    cc = types.ModuleType("tkinter.colorchooser")
    cc.askcolor = lambda **k: ((192, 57, 43), "#c0392b")
    tk.ttk, tk.filedialog, tk.colorchooser = ttk, fd, cc
    return {"tkinter": tk, "tkinter.ttk": ttk, "tkinter.filedialog": fd, "tkinter.colorchooser": cc}
