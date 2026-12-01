"""Right-to-left layout with mirrored operators and Arabic-Indic digits."""
from exg import N, to_python, to_mathml
from exg.render import export_image

t = N("eq", N("sym", text="ص"), N("sum", N("sym", text="س"), N("num", text="1"), N("num", text="10"),
      N("frac", N("pow", N("sym", text="س"), N("num", text="2")), N("num", text="3"))))
export_image(t, "arabic.png", rtl=True, digits="arabic")
print(to_python(t)[0])                       # logical order is unchanged
print(to_mathml(t, rtl=True)[:80], "...")
