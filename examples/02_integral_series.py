"""Eq. (15): an integral plus a finite series, exported to the math and SymPy dialects."""
import math
import scipy.integrate
from exg import parse_latex, to_python

u = parse_latex(r"\int_{0}^{\pi} \frac{\sin(x \, t)}{\sqrt{1 + t^{2}}} \,\mathrm{d}t + \sum_{k=1}^{n} \frac{x^{k}}{k!}")
src, prologue, _ = to_python(u)
print(prologue, src, sep="\n")
print("u(1) with n = 5:", eval(src, {"math": math, "scipy": scipy, "x": 1.0, "n": 5}))
print(to_python(u, "sympy")[0])
