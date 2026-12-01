"""Recursive polygon satellites, crossing strokes, marks and a user-drawn pixel glyph."""
from exg import N, glyphs, to_python, to_latex
from exg.render import export_image

s = lambda c: N("sym", text=c)
inner = N("polygon", s("q"), s("r"), s("u"), s("v"), n=3, rot=0)
deep = N("polygon", s("X"), N("polygon", s("b"), inner, s("c"), s("d"), s("e"), n=4, rot=0),
         s("f"), s("g"), s("h"), s("i"), s("j"), n=6, rot=0)
export_image(deep, "polygons.svg")
print(to_latex(deep))

struck = N("add", N("strike", s("x"), dir="r", len="L"), N("accent", s("v"), kind="vec"))
print(to_python(struck))                     # base exported, stroke listed in the loss report

grid = glyphs.from_strings(["###...###", "###...###", ".#######.", "...###...", "...###...", ".#######.", "###...###", "###...###"])
glyphs.define("bowtie", grid)
eq = N("eq", N("subs", N("glyph", text="bowtie"), s("i")), N("pow", N("glyph", text="bowtie"), N("num", text="2")))
print(to_python(eq, bindings={"bowtie": "c"})[0])      # c[i] == c ** 2
export_image(eq, "glyph.png")
