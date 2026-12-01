"""Eq. (16): every plus-minus sign is resolved into both branches."""
import math
from exg import parse_latex, to_python

q = parse_latex(r"\frac{-b \pm \sqrt{b^{2} - 4 \, a \, c}}{2 \, a}")
src = to_python(q)[0]
print(src)
print(eval(src, {"math": math, "a": 1, "b": -3, "c": 2}))      # (2.0, 1.0)
