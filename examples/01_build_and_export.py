"""Listing 6 of the article: build f(x) = sqrt((x^2 + 1)/2) with editor commands and export it."""
from exg import Editor, N, to_python, to_latex, to_mathml, omml_document
from exg.render import export_image

ed = Editor()
for template in ("sqrt", "frac", "add", "pow"):
    ed.apply(template)                      # wrap the selection, focus the first hole
for leaf in (N("sym", text="x"), N("num", text="2"), N("num", text="1"), N("num", text="2")):
    ed.put(leaf)                            # fill the hole, focus the next hole

src, prologue, losses = to_python(ed.root)
print(prologue, src, sep="\n")              # math.sqrt((x ** 2 + 1) / 2)
print(to_python(ed.root, "sympy")[0])
print(to_latex(ed.root))
print(to_mathml(ed.root))
export_image(ed.root, "f.svg")
print("f(3) =", eval(src, {"math": __import__("math"), "x": 3}))
