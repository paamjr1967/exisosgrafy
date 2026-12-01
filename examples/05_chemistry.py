"""Chemistry toolbar back end: parse, balance and export reactions."""
from exg import chem, to_latex, to_python
from exg.render import export_image

for text in ["KMnO4 + HCl -> KCl + MnCl2 + H2O + Cl2", "MnO4^- + Fe^2+ + H^+ -> Mn^2+ + Fe^3+ + H2O"]:
    r = chem.parse_reaction(text)
    coeffs, _, _ = chem.balance(r)
    balanced = chem.with_coefficients(r, coeffs)
    print(coeffs, to_latex(balanced), to_python(balanced)[0], sep="\n  ")
export_image(balanced, "reaction.png")
