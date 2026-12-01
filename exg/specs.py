"""Declarative catalogue of node kinds (templates). One entry drives palette, layout and export."""
from .core import register

R = register
# atoms
R("hole", category="atom", label="Empty slot")
R("num", category="atom", label="Number")
R("sym", category="atom", label="Identifier")
R("const", category="atom", label="Constant")
R("numset", category="sets", label="Number set", semantic=False)
R("text", category="atom", label="Text", semantic=False)
# arithmetic
for k, lab in [("add", "+"), ("sub", "−"), ("mul", "implicit product"), ("dot", "·"),
               ("cross", "×"), ("pm", "±"), ("mp", "∓")]:
    R(k, ("left", "right"), "arithmetic", lab)
R("neg", ("arg",), "arithmetic", "negation")
R("frac", ("num", "den"), "fractions", "stacked fraction")
R("sfrac", ("num", "den"), "fractions", "skewed fraction")
R("ldiv", ("num", "den"), "fractions", "linear fraction ÷")
R("pow", ("base", "exp"), "scripts", "superscript")
R("subs", ("base", "index"), "scripts", "subscript")
R("subsup", ("base", "index", "exp"), "scripts", "sub- and superscript")
R("presc", ("base", "presub", "presup"), "scripts", "prescripts (isotopes, tensors)")
R("sqrt", ("arg",), "radicals", "square root")
R("root", ("index", "arg"), "radicals", "n-th root")
# relations
for k in ["eq", "ne", "lt", "gt", "le", "ge", "approx", "equiv", "propto", "sim", "cong",
          "perp", "parallel", "in", "notin", "subset", "subseteq", "supset", "supseteq"]:
    R(k, ("left", "right"), "relations", k)
for k in ["union", "inter", "setminus", "land", "lor", "implies", "iff", "to"]:
    R(k, ("left", "right"), "logic", k)
R("lnot", ("arg",), "logic", "not")
R("forall", ("var", "domain", "body"), "logic", "for all")
R("exists", ("var", "domain", "body"), "logic", "there exists")
R("mapsto", ("var", "body"), "logic", "maps to (lambda)")
R("angle", ("arg",), "geometry", "angle", semantic=False)
# functions and delimiters
R("func", ("arg",), "functions", "named function")
R("logb", ("base", "arg"), "functions", "logarithm base b")
R("fact", ("arg",), "functions", "factorial")
for k in ["paren", "abs", "norm", "floor", "ceil"]:
    R(k, ("arg",), "delimiters", k)
# calculus and large operators
R("integral", ("lower", "upper", "body", "var"), "calculus", "definite integral")
R("intindef", ("body", "var"), "calculus", "indefinite integral")
for k in ["sum", "prod", "coprod", "bigcup", "bigcap"]:
    R(k, ("var", "lower", "upper", "body"), "large operators", k)
R("lim", ("var", "to", "body"), "calculus", "limit")
R("limop", ("var", "to", "body"), "calculus", "sup/inf/max/min over")
R("deriv", ("body", "var"), "calculus", "derivative")
# arrays
R("matrix", category="arrays", label="matrix", variadic=True)
R("tensor", category="arrays", label="tensor", variadic=True)
R("cases", category="arrays", label="aligned system", variadic=True)
# decorations (presentational)
R("accent", ("base",), "decorations", "accent over/under")
R("strike", ("base",), "decorations", "crossing stroke", semantic=False)
R("polygon", category="decorations", label="regular-polygon satellites", semantic=False, variadic=True)
R("style", ("base",), "decorations", "color, size, weight", semantic=False)
R("glyph", category="custom", label="pixel-matrix glyph", semantic=False)
# chemistry
R("elem", category="chemistry", label="element")
R("cmol", category="chemistry", label="formula", variadic=True)
R("csub", ("part", "count"), "chemistry", "atom count")
R("cgroup", category="chemistry", label="group", variadic=True)
R("cion", ("mol",), "chemistry", "ionic charge")
R("cstate", ("mol",), "chemistry", "physical state")
R("cterm", ("coef", "mol"), "chemistry", "stoichiometric coefficient")
R("cside", category="chemistry", label="side of reaction", variadic=True)
R("reaction", ("lhs", "rhs"), "chemistry", "reaction arrow")
