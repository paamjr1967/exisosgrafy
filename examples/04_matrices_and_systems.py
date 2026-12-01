"""Augmented matrix to NumPy, aligned system to SymPy equations, rank-3 tensor."""
import numpy as np
from exg import N, parse_latex, to_python

aug = parse_latex(r"\left(\begin{array}{cc|c} 2 & 1 & 5 \\ 1 & -1 & 1 \end{array}\right)")
src, _, losses = to_python(aug, "numpy")
M = eval(src, {"np": np})
print(src, losses)
print("solution:", np.linalg.solve(M[:, :2], M[:, 2]))
print(to_python(parse_latex(r"\begin{cases} 2 \, x + y = 5 \\ x - y = 1 \end{cases}"), "sympy")[0])
T = N("tensor", *[N("num", text=str(i)) for i in range(1, 9)], shape=(2, 2, 2))
print(to_python(T, "numpy")[0])
