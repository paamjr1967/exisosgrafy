"""Tkinter front end of Exisosgrafy (main window).

All editing logic lives in :class:`exg.gui.controller.Controller`; this module only builds widgets,
forwards events and displays the results. The canvas shows a PNG produced by the layout engine,
and clicks are mapped back to tree paths through the engine's hit regions.
"""
from __future__ import annotations

import base64
import tkinter as tk
from tkinter import ttk, filedialog, colorchooser

from .. import __version__
from ..core import EditError
from ..chem import SYMBOLS, position
from .controller import Controller, PALETTES, ACCENTS, OUTPUT_TABS

PAD = 10
STRIKE_DIRS = {"vertical": "v", "horizontal": "h", "rising": "r", "falling": "f"}
STRIKE_LENS = {"short": "S", "medium": "M", "long": "L"}


def photo(png_bytes):
    return tk.PhotoImage(data=base64.b64encode(png_bytes).decode("ascii"), format="png")


class App:
    def __init__(self, root=None):
        self.root = root or tk.Tk()
        self.root.title(f"Exisosgrafy {__version__}")
        self.root.geometry("1220x800")
        self.c = Controller()
        self._icons, self._image = [], None
        self.status = tk.StringVar(value="Select a template or type a number or name, then press Insert.")
        self._build_ribbon()
        self._build_body()
        self._build_footer()
        self._bind_keys()
        self.refresh()

    # ================================================================ layout of the window
    def _build_ribbon(self):
        self.ribbon = ttk.Notebook(self.root)
        self.ribbon.pack(side="top", fill="x", padx=6, pady=(6, 2))
        for tab, items in PALETTES.items():
            frame = ttk.Frame(self.ribbon)
            self.ribbon.add(frame, text=tab)
            for i, (label, kind, attrs) in enumerate(items):
                self._palette_button(frame, label, kind, attrs).grid(row=i // 13, column=i % 13, padx=2, pady=2)
        self._tab_arrays()
        self._tab_symbols()
        self._tab_decorate()
        self._tab_chemistry()
        self._tab_glyph()
        self._tab_settings()

    def _palette_button(self, parent, label, kind, attrs):
        attrs = dict(attrs)
        text = attrs.pop("_text", None)
        try:
            img = photo(self.c.icon(kind, attrs, text))
            self._icons.append(img)
            btn = tk.Button(parent, image=img, width=66, height=40, relief="groove",
                            command=lambda: self.run(self.c.apply, kind, _text=text, **attrs))
        except Exception:                       # icon rendering is cosmetic; fall back to text
            btn = tk.Button(parent, text=label, width=6, relief="groove",
                            command=lambda: self.run(self.c.apply, kind, _text=text, **attrs))
        return btn

    def _tab_arrays(self):
        f = ttk.Frame(self.ribbon)
        self.ribbon.add(f, text="Arrays")
        self.rows, self.cols = tk.IntVar(value=2), tk.IntVar(value=2)
        self.delim, self.aug = tk.StringVar(value="p"), tk.IntVar(value=0)
        ttk.Label(f, text="Rows").grid(row=0, column=0, padx=4)
        tk.Spinbox(f, from_=1, to=12, width=4, textvariable=self.rows).grid(row=0, column=1)
        ttk.Label(f, text="Columns").grid(row=0, column=2, padx=4)
        tk.Spinbox(f, from_=1, to=12, width=4, textvariable=self.cols).grid(row=0, column=3)
        ttk.Label(f, text="Delimiter").grid(row=0, column=4, padx=4)
        ttk.Combobox(f, width=4, values=["p", "b", "v", "V", "B", ""], textvariable=self.delim, state="readonly").grid(row=0, column=5)
        ttk.Label(f, text="Divider before column (0 = none)").grid(row=0, column=6, padx=4)
        tk.Spinbox(f, from_=0, to=11, width=4, textvariable=self.aug).grid(row=0, column=7)
        ttk.Button(f, text="Insert matrix", command=lambda: self.run(
            self.c.insert_matrix, self.rows.get(), self.cols.get(), self.delim.get(), self.aug.get() or None)).grid(row=0, column=8, padx=6)
        ttk.Button(f, text="Insert aligned system", command=lambda: self.run(self.c.insert_cases, self.rows.get())).grid(row=1, column=8, padx=6, pady=2)
        self.shape = tk.StringVar(value="2,2,2")
        ttk.Label(f, text="Tensor shape").grid(row=1, column=0, columnspan=2)
        ttk.Entry(f, width=10, textvariable=self.shape).grid(row=1, column=2, columnspan=2)
        ttk.Button(f, text="Insert tensor", command=lambda: self.run(
            self.c.insert_tensor, [int(s) for s in self.shape.get().split(",")])).grid(row=1, column=4, columnspan=2)

    def _tab_symbols(self):
        f = ttk.Frame(self.ribbon)
        self.ribbon.add(f, text="Symbols")
        self.query = tk.StringVar()
        ttk.Label(f, text="Search").grid(row=0, column=0, padx=4)
        e = ttk.Entry(f, width=24, textvariable=self.query)
        e.grid(row=0, column=1, sticky="w")
        e.bind("<KeyRelease>", lambda ev: self._search())
        self.results = tk.Listbox(f, height=4, width=60, font=("Cambria Math", 12))
        self.results.grid(row=0, column=2, rowspan=2, padx=6, pady=2)
        self.results.bind("<Double-Button-1>", lambda ev: self._insert_found())
        greek = "αβγδεθλμπρστφωΓΔΘΛΣΦΨΩℏℓ∇∂∞"
        g = ttk.Frame(f)
        g.grid(row=1, column=0, columnspan=2, sticky="w")
        for i, ch in enumerate(greek):
            tk.Button(g, text=ch, width=2, font=("Cambria Math", 11), relief="groove",
                      command=lambda ch=ch: self.run(self.c.symbol, ch)).grid(row=i // 14, column=i % 14)

    def _tab_decorate(self):
        f = ttk.Frame(self.ribbon)
        self.ribbon.add(f, text="Decorate")
        self.nvert = tk.IntVar(value=6)
        ttk.Label(f, text="Polygon vertices").grid(row=0, column=0, padx=4)
        tk.Spinbox(f, from_=3, to=24, width=4, textvariable=self.nvert).grid(row=0, column=1)
        ttk.Button(f, text="Surround selection", command=lambda: self.run(self.c.decorate_polygon, self.nvert.get())).grid(row=0, column=2, padx=6)
        self.sdir, self.slen = tk.StringVar(value="rising"), tk.StringVar(value="medium")
        ttk.Combobox(f, width=10, values=list(STRIKE_DIRS), textvariable=self.sdir, state="readonly").grid(row=1, column=0)
        ttk.Combobox(f, width=8, values=list(STRIKE_LENS), textvariable=self.slen, state="readonly").grid(row=1, column=1)
        ttk.Button(f, text="Strike selection", command=lambda: self.run(
            self.c.decorate_strike, STRIKE_DIRS[self.sdir.get()], STRIKE_LENS[self.slen.get()])).grid(row=1, column=2, padx=6)
        self.mark = tk.StringVar(value="vec")
        ttk.Label(f, text="Mark").grid(row=0, column=3, padx=4)
        ttk.Combobox(f, width=8, values=ACCENTS, textvariable=self.mark, state="readonly").grid(row=0, column=4)
        ttk.Button(f, text="Add mark", command=lambda: self.run(self.c.decorate_accent, self.mark.get())).grid(row=0, column=5, padx=6)
        ttk.Button(f, text="Colour…", command=self._colour).grid(row=1, column=3, padx=4)
        ttk.Button(f, text="Bold", command=lambda: self.run(self.c.decorate_style, None, True)).grid(row=1, column=4)
        ttk.Button(f, text="Prescripts", command=lambda: self.run(self.c.prescripts)).grid(row=1, column=5)

    def _tab_chemistry(self):
        f = ttk.Frame(self.ribbon)
        self.ribbon.add(f, text="Chemistry")
        self.chem = tk.StringVar(value="Fe + O2 -> Fe2O3")
        ttk.Label(f, text="Formula or reaction").grid(row=0, column=0, padx=4)
        ttk.Entry(f, width=44, textvariable=self.chem).grid(row=0, column=1, padx=4)
        ttk.Button(f, text="Insert", command=lambda: self.run(self.c.chemistry, self.chem.get())).grid(row=0, column=2)
        ttk.Button(f, text="Insert balanced", command=lambda: self.run(self.c.chemistry, self.chem.get(), True)).grid(row=0, column=3, padx=4)
        ttk.Button(f, text="Periodic table…", command=self._periodic_table).grid(row=0, column=4)
        ttk.Label(f, text="Examples: Ca(OH)2 + H3PO4 -> Ca3(PO4)2 + H2O;  MnO4^- + Fe^2+ + H^+ -> Mn^2+ + Fe^3+ + H2O;  N2(g) + 3H2(g) <=> 2NH3(g)").grid(row=1, column=0, columnspan=5, sticky="w", padx=4)

    def _tab_glyph(self):
        f = ttk.Frame(self.ribbon)
        self.ribbon.add(f, text="Glyph")
        ttk.Label(f, text="Draw a new symbol on a pixel grid and use it like any other symbol.").grid(row=0, column=0, padx=4, pady=6)
        ttk.Button(f, text="Open glyph editor…", command=self._glyph_editor).grid(row=0, column=1, padx=6)

    def _tab_settings(self):
        f = ttk.Frame(self.ribbon)
        self.ribbon.add(f, text="Settings")
        self.rtl, self.digits = tk.BooleanVar(value=False), tk.StringVar(value="western")
        self.allow_loss = tk.BooleanVar(value=False)
        self.size = tk.DoubleVar(value=self.c.settings.size)
        ttk.Checkbutton(f, text="Right-to-left (Arabic notation)", variable=self.rtl, command=self._settings).grid(row=0, column=0, padx=4)
        ttk.Label(f, text="Digits").grid(row=0, column=1)
        cb = ttk.Combobox(f, width=10, values=["western", "arabic"], textvariable=self.digits, state="readonly")
        cb.grid(row=0, column=2)
        cb.bind("<<ComboboxSelected>>", lambda ev: self._settings())
        ttk.Label(f, text="Font size").grid(row=0, column=3, padx=4)
        tk.Scale(f, from_=14, to=60, orient="horizontal", variable=self.size, command=lambda v: self._settings()).grid(row=0, column=4)
        ttk.Checkbutton(f, text="Allow semantic loss in Python export", variable=self.allow_loss,
                        command=self._settings).grid(row=0, column=5, padx=8)

    def _build_body(self):
        body = ttk.Frame(self.root)
        body.pack(side="top", fill="both", expand=True, padx=6, pady=2)
        left = ttk.Frame(body)
        left.pack(side="left", fill="both", expand=True)
        row = ttk.Frame(left)
        row.pack(side="top", fill="x")
        self.atom = tk.StringVar()
        ttk.Label(row, text="Atom").pack(side="left")
        a = ttk.Entry(row, width=14, textvariable=self.atom)
        a.pack(side="left", padx=4)
        a.bind("<Return>", lambda ev: self._insert_atom())
        ttk.Button(row, text="Insert", command=self._insert_atom).pack(side="left")
        self.tex = tk.StringVar()
        ttk.Label(row, text="   LaTeX").pack(side="left")
        t = ttk.Entry(row, width=46, textvariable=self.tex)
        t.pack(side="left", padx=4, fill="x", expand=True)
        t.bind("<Return>", lambda ev: self.run(self.c.latex, self.tex.get()))
        ttk.Button(row, text="Parse", command=lambda: self.run(self.c.latex, self.tex.get())).pack(side="left")
        frame = ttk.Frame(left)
        frame.pack(side="top", fill="both", expand=True, pady=4)
        self.canvas = tk.Canvas(frame, bg="white", highlightthickness=1, takefocus=1)
        xs = ttk.Scrollbar(frame, orient="horizontal", command=self.canvas.xview)
        ys = ttk.Scrollbar(frame, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=xs.set, yscrollcommand=ys.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        self.canvas.bind("<Button-1>", self._click)
        right = ttk.Frame(body, width=430)
        right.pack(side="right", fill="both", padx=(6, 0))
        self.outputs = ttk.Notebook(right)
        self.outputs.pack(side="top", fill="both", expand=True)
        self.texts = {}
        for tab in OUTPUT_TABS:
            txt = tk.Text(self.outputs, width=52, height=18, wrap="word", font=("Consolas", 10))
            self.outputs.add(txt, text=tab)
            self.texts[tab] = txt
        line = ttk.Frame(right)
        line.pack(side="top", fill="x", pady=4)
        ttk.Button(line, text="Copy", command=self._copy).pack(side="left")
        self.loss = tk.StringVar(value="Loss report: none")
        ttk.Label(line, textvariable=self.loss, foreground="#2a6f73").pack(side="left", padx=8)

    def _build_footer(self):
        bar = ttk.Frame(self.root)
        bar.pack(side="bottom", fill="x", padx=6, pady=(2, 6))
        for label, fn in (("Undo", self.c_undo), ("Redo", self.c_redo), ("Delete", lambda: self.run(self.c.delete)),
                          ("Parent", lambda: self.run(self.c.select_parent)), ("Next hole", lambda: self.run(self.c.select_next_hole)),
                          ("Clear", lambda: self.run(self.c.clear)), ("Export image…", self._export),
                          ("Remember", self._remember)):
            ttk.Button(bar, text=label, command=fn).pack(side="left", padx=2)
        self.recent = tk.Listbox(bar, height=3, width=48)
        self.recent.pack(side="right")
        self.recent.bind("<Double-Button-1>", lambda ev: self._restore())
        ttk.Label(bar, text="Recent equations").pack(side="right", padx=4)
        ttk.Label(self.root, textvariable=self.status, anchor="w").pack(side="bottom", fill="x", padx=8)

    def _bind_keys(self):
        r = self.root
        r.bind("<Control-z>", lambda ev: self.c_undo())
        r.bind("<Control-y>", lambda ev: self.c_redo())
        r.bind("<Control-r>", lambda ev: self.run(self.c.apply, "sqrt"))
        r.bind("<Control-i>", lambda ev: self.run(self.c.apply, "integral", kind="int"))
        r.bind("<Control-s>", lambda ev: self.run(self.c.apply, "sum"))
        r.bind("<Control-m>", lambda ev: self.run(self.c.insert_matrix, 2, 2))
        r.bind("<Control-e>", lambda ev: self._copy("Python"))
        r.bind("<Control-C>", lambda ev: self._copy("LaTeX"))
        cv = self.canvas
        cv.bind("<Tab>", lambda ev: (self.run(self.c.select_next_hole), "break")[1])
        cv.bind("<Shift-Tab>", lambda ev: (self.run(self.c.select_next_hole, True), "break")[1])
        cv.bind("<slash>", lambda ev: self.run(self.c.apply, "frac"))
        cv.bind("<asciicircum>", lambda ev: self.run(self.c.apply, "pow"))
        cv.bind("<underscore>", lambda ev: self.run(self.c.apply, "subs"))
        cv.bind("<plus>", lambda ev: self.run(self.c.apply, "add"))
        cv.bind("<minus>", lambda ev: self.run(self.c.apply, "sub"))
        cv.bind("<asterisk>", lambda ev: self.run(self.c.apply, "dot"))
        cv.bind("<equal>", lambda ev: self.run(self.c.apply, "eq"))
        cv.bind("<BackSpace>", lambda ev: self.run(self.c.delete))
        cv.bind("<Up>", lambda ev: self.run(self.c.select_parent))
        cv.bind("<Key>", self._key)

    # ================================================================ actions
    def run(self, fn, *args, **kwargs):
        """Execute a controller command; errors leave the state unchanged and appear in the status bar."""
        try:
            fn(*args, **kwargs)
            self.status.set(f"Selection: {self.c.selection}")
        except (EditError, ValueError, KeyError, IndexError) as ex:
            self.status.set(f"Not applied: {ex}")
            self.root.bell()
        self.refresh()

    def c_undo(self):
        self.run(self.c.undo)

    def c_redo(self):
        self.run(self.c.redo)

    def _insert_atom(self):
        self.run(self.c.atom, self.atom.get())
        self.atom.set("")

    def _key(self, ev):
        ch = ev.char
        if ch and (ch.isalnum() or ch == ".") and not (ev.state & 0x4):
            node = self.c.selected()
            if node.kind == "num" and (ch.isdigit() or ch == "."):
                self.run(self.c.atom_extend, ch)
            else:
                self.run(self.c.atom, ch)

    def _click(self, ev):
        self.canvas.focus_set()
        px = self.canvas.canvasx(ev.x) - PAD
        py = self.canvas.canvasy(ev.y) - PAD
        path = self.c.click(px, py)
        self.status.set(f"Selection: {path}" if path is not None else "Click on a part of the formula")
        self.refresh()

    def _search(self):
        self.results.delete(0, "end")
        self._found = self.c.find_symbols(self.query.get())
        for ch, name in self._found:
            self.results.insert("end", f"{ch}   {name}")

    def _insert_found(self):
        sel = self.results.curselection()
        if sel:
            self.run(self.c.symbol, self._found[sel[0]][0])

    def _colour(self):
        rgb, hexcolor = colorchooser.askcolor(title="Colour of the selection")
        if hexcolor:
            self.run(self.c.decorate_style, hexcolor)

    def _settings(self):
        s = self.c.settings
        s.rtl, s.digits, s.size = bool(self.rtl.get()), self.digits.get(), float(self.size.get())
        s.allow_loss = bool(self.allow_loss.get())
        self.refresh()

    def _copy(self, tab=None):
        tab = tab or self.outputs.tab(self.outputs.select(), "text")
        self.root.clipboard_clear()
        self.root.clipboard_append(self.texts[tab].get("1.0", "end-1c"))
        self.status.set(f"{tab} copied to the clipboard")

    def _export(self):
        name = filedialog.asksaveasfilename(defaultextension=".svg", filetypes=[
            ("SVG", "*.svg"), ("PDF", "*.pdf"), ("EPS", "*.eps"), ("PNG", "*.png"), ("GIF", "*.gif")])
        if name:
            self.run(self.c.export_image, name)

    def _remember(self):
        self.c.remember()
        self.recent.delete(0, "end")
        for tex in self.c.recent:
            self.recent.insert("end", tex)

    def _restore(self):
        sel = self.recent.curselection()
        if sel:
            self.run(self.c.restore, sel[0])

    def _periodic_table(self):
        win = tk.Toplevel(self.root)
        win.title("Periodic table")
        colours = {"s": "#cfe3f7", "p": "#d7efe6", "d": "#fde3cf", "f": "#f7dbe8"}
        for z, sym in enumerate(SYMBOLS, start=1):
            r, col, block = position(z)
            tk.Button(win, text=sym, width=3, bg=colours[block],
                      command=lambda s=sym: self.chem.set(self.chem.get() + s)).grid(row=r + (1 if r > 7 else 0), column=col, padx=1, pady=1)
        tk.Label(win, text="").grid(row=8, column=0)

    def _glyph_editor(self):
        GlyphEditor(self)

    # ================================================================ display
    def refresh(self):
        r = self.c.render()
        self._image = photo(r.png)
        self.canvas.delete("all")
        self.canvas.create_image(PAD, PAD, anchor="nw", image=self._image)
        self.canvas.configure(scrollregion=(0, 0, self._image.width() + 2 * PAD, self._image.height() + 2 * PAD))
        out, losses = self.c.outputs()
        for tab, txt in self.texts.items():
            txt.configure(state="normal")
            txt.delete("1.0", "end")
            txt.insert("1.0", out.get(tab, ""))
            txt.configure(state="disabled")
        if losses:
            counts = {}
            for item in losses:
                counts[getattr(item, "severity", "typographic")] = counts.get(getattr(item, "severity", "typographic"), 0) + 1
            tally = ", ".join(f"{n} {k}" for k, n in sorted(counts.items()))
            self.loss.set(f"Loss report ({tally}): " + "; ".join(losses))
        else:
            self.loss.set("Loss report: none")

    def mainloop(self):
        self.root.mainloop()


class GlyphEditor:
    """Pixel grid with independent width and height; clicking toggles a cell."""

    CELL = 22

    def __init__(self, app: App):
        self.app = app
        self.win = tk.Toplevel(app.root)
        self.win.title("Glyph editor")
        self.rows, self.cols = tk.IntVar(value=8), tk.IntVar(value=9)
        self.gid, self.bind = tk.StringVar(value="myglyph"), tk.StringVar(value="")
        top = ttk.Frame(self.win)
        top.pack(side="top", fill="x", padx=6, pady=4)
        for label, var in (("Rows", self.rows), ("Columns", self.cols)):
            ttk.Label(top, text=label).pack(side="left")
            tk.Spinbox(top, from_=2, to=32, width=4, textvariable=var, command=self.resize).pack(side="left", padx=4)
        ttk.Label(top, text="Id").pack(side="left")
        ttk.Entry(top, width=10, textvariable=self.gid).pack(side="left", padx=4)
        ttk.Label(top, text="Python binding").pack(side="left")
        ttk.Entry(top, width=8, textvariable=self.bind).pack(side="left", padx=4)
        ttk.Button(top, text="Insert", command=self.insert).pack(side="left", padx=4)
        self.canvas = tk.Canvas(self.win, bg="white")
        self.canvas.pack(side="top", padx=6, pady=6)
        self.canvas.bind("<Button-1>", self.toggle)
        self.grid = []
        self.resize()

    def resize(self):
        r, c = int(self.rows.get()), int(self.cols.get())
        old = self.grid
        self.grid = [[old[y][x] if y < len(old) and x < len(old[0]) else 0 for x in range(c)] for y in range(r)]
        self.draw()

    def draw(self):
        k = self.CELL
        r, c = len(self.grid), len(self.grid[0])
        self.canvas.configure(width=c * k + 2, height=r * k + 2)
        self.canvas.delete("all")
        for y in range(r):
            for x in range(c):
                self.canvas.create_rectangle(x * k + 1, y * k + 1, (x + 1) * k + 1, (y + 1) * k + 1,
                                             fill="#2a6f73" if self.grid[y][x] else "white", outline="#c9d3d4")

    def toggle(self, ev):
        x, y = int(ev.x // self.CELL), int(ev.y // self.CELL)
        if 0 <= y < len(self.grid) and 0 <= x < len(self.grid[0]):
            self.grid[y][x] ^= 1
            self.draw()

    def insert(self):
        self.app.run(self.app.c.define_glyph, self.gid.get(), self.grid, 0, self.bind.get() or None)
        self.win.destroy()


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
