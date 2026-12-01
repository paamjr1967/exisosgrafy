"""Markup emitters: LaTeX, MathML, OMML, Typst, UnicodeMath and spoken text."""
from xml.sax.saxutils import escape
from .core import Node, EditError
from .symbols import DISPLAY, LATEX_NAME, NUMSETS, cal_char

# display precedence shared by emitters and the LaTeX parser
DPREC = {"mapsto": 0, "forall": 0, "exists": 0, "iff": 1, "implies": 1, "lor": 2, "land": 3,
         "union": 5, "inter": 7, "add": 10, "sub": 10, "pm": 10, "mp": 10, "setminus": 10,
         "sum": 10.5, "prod": 10.5, "coprod": 10.5, "bigcup": 10.5, "bigcap": 10.5, "lim": 10.5,
         "limop": 10.5, "deriv": 10.5, "mul": 11, "dot": 11, "cross": 11, "ldiv": 11, "sfrac": 11,
         "neg": 12, "lnot": 12, "angle": 12, "frac": 19.5, "pow": 19.8, "subs": 19.8,
         "subsup": 19.8, "presc": 19.8, "fact": 19.8}
RELS = {"eq": "=", "ne": "\\neq", "lt": "<", "gt": ">", "le": "\\leq", "ge": "\\geq",
        "approx": "\\approx", "equiv": "\\equiv", "propto": "\\propto", "sim": "\\sim",
        "cong": "\\cong", "perp": "\\perp", "parallel": "\\parallel", "in": "\\in",
        "notin": "\\notin", "subset": "\\subset", "subseteq": "\\subseteq", "supset": "\\supset",
        "supseteq": "\\supseteq", "to": "\\to"}
for _k in RELS:
    DPREC[_k] = 4
INFIX = {**RELS, "add": "+", "sub": "-", "mul": "\\,", "dot": "\\cdot", "cross": "\\times",
         "pm": "\\pm", "mp": "\\mp", "ldiv": "\\div", "sfrac": "/", "union": "\\cup",
         "inter": "\\cap", "setminus": "\\setminus", "land": "\\land", "lor": "\\lor",
         "implies": "\\implies", "iff": "\\iff"}
UNI_INFIX = {"add": "+", "sub": "−", "mul": "⁢", "dot": "⋅", "cross": "×",
             "pm": "±", "mp": "∓", "ldiv": "÷", "sfrac": "/", "eq": "=",
             "ne": "≠", "lt": "<", "gt": ">", "le": "≤", "ge": "≥",
             "approx": "≈", "equiv": "≡", "propto": "∝", "sim": "∼",
             "cong": "≅", "perp": "⟂", "parallel": "∥", "in": "∈",
             "notin": "∉", "subset": "⊂", "subseteq": "⊆", "supset": "⊃",
             "supseteq": "⊇", "to": "→", "union": "∪", "inter": "∩",
             "setminus": "∖", "land": "∧", "lor": "∨", "implies": "⟹",
             "iff": "⟺"}
BIGOP = {"sum": "\\sum", "prod": "\\prod", "coprod": "\\coprod", "bigcup": "\\bigcup",
         "bigcap": "\\bigcap"}
UNI_BIG = {"sum": "∑", "prod": "∏", "coprod": "∐", "bigcup": "⋃",
           "bigcap": "⋂"}
INTS = {"int": "\\int", "iint": "\\iint", "iiint": "\\iiint", "oint": "\\oint",
        "oiint": "\\oiint", "oiiint": "\\oiiint"}
UNI_INT = {"int": "∫", "iint": "∬", "iiint": "∭", "oint": "∮",
           "oiint": "∯", "oiiint": "∰"}
ACCENTS = {"vec": "\\vec", "bar": "\\bar", "hat": "\\hat", "tilde": "\\tilde", "dot": "\\dot",
           "ddot": "\\ddot", "dddot": "\\dddot", "check": "\\check", "breve": "\\breve",
           "obrace": "\\overbrace", "ubrace": "\\underbrace", "ubar": "\\underline",
           "oarrow": "\\overrightarrow", "larrow": "\\overleftarrow", "uvec": "\\underrightarrow"}
UNI_ACC = {"vec": "⃗", "bar": "̅", "dbar": "̿", "hat": "̂", "tilde": "̃",
           "dot": "̇", "ddot": "̈", "dddot": "⃛", "check": "̌",
           "breve": "̆", "obrace": "⏞", "ubrace": "⏟", "ubar": "̲",
           "udbar": "̳", "oarrow": "⃗", "larrow": "⃖", "uvec": "⃯"}
UNDER = {"ubrace", "ubar", "udbar", "uvec"}
FUNC_TEX = {"asin": "\\arcsin", "acos": "\\arccos", "atan": "\\arctan",
            "asinh": "\\operatorname{arsinh}", "acosh": "\\operatorname{arcosh}",
            "atanh": "\\operatorname{artanh}"}
DELIMS = {"paren": ("\\left(", "\\right)"), "abs": ("\\left|", "\\right|"),
          "norm": ("\\left\\|", "\\right\\|"), "floor": ("\\left\\lfloor", "\\right\\rfloor"),
          "ceil": ("\\left\\lceil", "\\right\\rceil")}
SHAPES = {"[": ("\\left[", "\\right]"), "{": ("\\left\\{", "\\right\\}")}
ENV = {"p": "pmatrix", "b": "bmatrix", "v": "vmatrix", "V": "Vmatrix", "B": "Bmatrix", "": "matrix"}
LATEX_PREAMBLE = r"""\usepackage{amsmath,amssymb,esint,cancel,xcolor}
\usepackage[version=4]{mhchem}
\newcommand{\exgstrike}[3]{\ooalign{$#3$\cr\hidewidth\rule{.06em}{1em}\hidewidth}} % v/h/r/f, S/M/L
\newcommand{\exgglyph}[1]{\includegraphics[height=1em]{glyph-#1}}"""


PREFIX = {"sum", "prod", "coprod", "bigcup", "bigcap", "lim", "limop", "deriv"}


def prec(n):
    return DPREC.get(n.kind, 20)


class Latex:
    def __init__(self):
        self.lost = []

    def w(self, n, need):
        s = self.e(n)
        return f"({s})" if prec(n) < need else s

    def sym(self, n):
        t, font = n.text, n.attr("font")
        if font:
            macro = {"cal": "\\mathcal", "frak": "\\mathfrak", "bf": "\\mathbf"}[font]
            return f"{macro}{{{t}}}"
        if t in LATEX_NAME:
            return "\\" + LATEX_NAME[t]
        if len(t) == 1 and t.isascii() and t.isalpha():
            return t
        return f"\\mathit{{{t}}}"

    def e(self, n):
        k, kids = n.kind, n.kids
        if k == "hole":
            return "\\square"
        if k == "num":
            return n.text if "e" not in n.text.lower() else f"\\num{{{n.text}}}"
        if k == "sym":
            return self.sym(n)
        if k == "const":
            return {"pi": "\\pi", "e": "\\mathrm{e}", "i": "\\mathrm{i}", "inf": "\\infty"}[n.text]
        if k == "numset":
            return f"\\mathbb{{{n.text}}}"
        if k == "text":
            return f"\\text{{{n.text}}}"
        if k in INFIX:
            p = DPREC[k]
            left = p + 1 if p == 4 else p
            need = 10.5 if kids[1].kind in PREFIX and p <= 10 else p + 1
            return f"{self.w(kids[0], left)} {INFIX[k]} {self.w(kids[1], need)}"
        if k == "neg":
            return f"-{self.w(kids[0], 12)}"
        if k == "lnot":
            return f"\\neg {self.w(kids[0], 12)}"
        if k == "angle":
            return f"\\angle {self.w(kids[0], 12)}"
        if k == "frac":
            macro = "\\cfrac" if n.attr("style") == "c" else "\\frac"
            return f"{macro}{{{self.e(kids[0])}}}{{{self.e(kids[1])}}}"
        if k == "pow":
            return f"{self.w(kids[0], 20)}^{{{self.e(kids[1])}}}"
        if k == "subs":
            return f"{self.w(kids[0], 20)}_{{{self.e(kids[1])}}}"
        if k == "subsup":
            return f"{self.w(kids[0], 20)}_{{{self.e(kids[1])}}}^{{{self.e(kids[2])}}}"
        if k == "presc":
            return f"{{}}_{{{self.e(kids[1])}}}^{{{self.e(kids[2])}}}{self.w(kids[0], 20)}"
        if k == "fact":
            return f"{self.w(kids[0], 20)}!"
        if k == "sqrt":
            return f"\\sqrt{{{self.e(kids[0])}}}"
        if k == "root":
            return f"\\sqrt[{self.e(kids[0])}]{{{self.e(kids[1])}}}"
        if k == "func":
            name = FUNC_TEX.get(n.text, "\\" + n.text)
            return f"{name}({self.e(kids[0])})"
        if k == "logb":
            return f"\\log_{{{self.e(kids[0])}}}({self.e(kids[1])})"
        if k in DELIMS:
            l, r = SHAPES.get(n.attr("shape"), DELIMS[k]) if k == "paren" else DELIMS[k]
            return f"{l} {self.e(kids[0])} {r}"
        if k == "integral":
            lo, hi, body, var = kids
            return f"{INTS[n.attr('kind', 'int')]}_{{{self.e(lo)}}}^{{{self.e(hi)}}} {self.e(body)} \\,\\mathrm{{d}}{self.e(var)}"
        if k == "intindef":
            return f"\\int {self.e(kids[0])} \\,\\mathrm{{d}}{self.e(kids[1])}"
        if k in BIGOP:
            v, lo, hi, body = kids
            return f"{BIGOP[k]}_{{{self.e(v)}={self.e(lo)}}}^{{{self.e(hi)}}} {self.w(body, 11)}"
        if k in ("lim", "limop"):
            v, to, body = kids
            op = "\\lim" if k == "lim" else "\\" + n.text
            return f"{op}_{{{self.e(v)} \\to {self.e(to)}}} {self.w(body, 11)}"
        if k == "deriv":
            d = "\\partial " if n.attr("partial") else "\\mathrm{d}"
            return f"\\frac{{{d.strip()}}}{{{d}{self.e(kids[1])}}} {self.w(kids[0], 11)}"
        if k in ("forall", "exists"):
            v, dom, body = kids
            return f"\\{k} {self.e(v)} \\in {self.w(dom, 5)} \\colon {self.e(body)}"
        if k == "mapsto":
            return f"{self.e(kids[0])} \\mapsto {self.e(kids[1])}"
        if k == "matrix":
            return self.matrix(n)
        if k == "tensor":
            shape = ",".join(map(str, n.attr("shape")))
            self.lost.append("tensor: drawn as flattened slices")
            return f"\\exgtensor{{{shape}}}{{{' & '.join(self.e(c) for c in kids)}}}"
        if k == "cases":
            return "\\begin{cases} " + " \\\\ ".join(self.e(c) for c in kids) + " \\end{cases}"
        if k == "accent":
            a, base = n.attr("kind"), self.e(kids[0])
            if a == "dbar":
                return f"\\bar{{\\bar{{{base}}}}}"
            if a == "udbar":
                return f"\\underline{{\\underline{{{base}}}}}"
            return f"{ACCENTS[a]}{{{base}}}"
        if k == "strike":
            d, ln = n.attr("dir"), n.attr("len", "M")
            if ln == "M" and d in "rf":
                macro = "\\cancel" if d == "r" else "\\bcancel"
                return f"{macro}{{{self.e(kids[0])}}}"
            return f"\\exgstrike{{{d}}}{{{ln}}}{{{self.e(kids[0])}}}"
        if k == "polygon":
            sats = "".join(f"{{{self.e(c)}}}" for c in kids[1:])
            return f"\\exgpolygon[{n.attr('n')},{n.attr('rot', 0)}]{{{self.e(kids[0])}}}{sats}"
        if k == "style":
            s = self.e(kids[0])
            if n.attr("bold"):
                s = f"\\boldsymbol{{{s}}}"
            if n.attr("color"):
                s = f"\\textcolor{{{n.attr('color')}}}{{{s}}}"
            return s
        if k == "glyph":
            return f"\\exgglyph{{{n.text}}}"
        if k in ("elem", "cmol", "cion", "cstate", "cterm", "cside", "reaction", "csub", "cgroup"):
            from .chem import mhchem
            return f"\\ce{{{mhchem(n)}}}"
        raise EditError(f"No LaTeX form for {k}")

    def matrix(self, n):
        r, c = n.attr("rows"), n.attr("cols")
        cells = [self.e(x) for x in n.kids]
        body = " \\\\ ".join(" & ".join(cells[i * c:(i + 1) * c]) for i in range(r))
        aug = n.attr("aug")
        if aug is not None:
            spec = "c" * aug + "|" + "c" * (c - aug)
            return f"\\left(\\begin{{array}}{{{spec}}} {body} \\end{{array}}\\right)"
        env = ENV[n.attr("delim", "p")]
        return f"\\begin{{{env}}} {body} \\end{{{env}}}"


def to_latex(n):
    return Latex().e(n)


# ------------------------------------------------------------------ UnicodeMath (linear format)

def to_unicodemath(n):
    k, kids = n.kind, n.kids
    u = to_unicodemath

    def w(c, need):
        return f"({u(c)})" if prec(c) < need else u(c)
    if k == "num":
        return n.text
    if k == "sym":
        return cal_char(n.text, n.attr("font")) if n.attr("font") else DISPLAY.get(n.text, n.text)
    if k == "const":
        return {"pi": "π", "e": "ⅇ", "i": "ⅈ", "inf": "∞"}[n.text]
    if k == "hole":
        return "⬚"
    if k == "numset":
        return NUMSETS[n.text]
    if k in UNI_INFIX:
        p = DPREC[k]
        return f"{w(kids[0], p)}{UNI_INFIX[k]}{w(kids[1], p + 1)}"
    if k == "neg":
        return f"−{w(kids[0], 12)}"
    if k == "frac":
        return f"({u(kids[0])})/({u(kids[1])})"
    if k == "pow":
        return f"{w(kids[0], 20)}^({u(kids[1])})"
    if k == "subs":
        return f"{w(kids[0], 20)}_({u(kids[1])})"
    if k == "subsup":
        return f"{w(kids[0], 20)}_({u(kids[1])})^({u(kids[2])})"
    if k == "sqrt":
        return f"√({u(kids[0])})"
    if k == "root":
        return f"√({u(kids[0])}&{u(kids[1])})"
    if k == "func":
        return f"{n.text}⁡({u(kids[0])})"
    if k in ("paren", "abs", "norm", "floor", "ceil"):
        l, r = {"paren": "()", "abs": "||", "norm": "‖‖", "floor": "⌊⌋", "ceil": "⌈⌉"}[k]
        return f"{l}{u(kids[0])}{r}"
    if k == "integral":
        return f"{UNI_INT[n.attr('kind', 'int')]}_({u(kids[0])})^({u(kids[1])})▒〖{u(kids[2])} ⅆ{u(kids[3])}〗"
    if k in UNI_BIG:
        return f"{UNI_BIG[k]}_({u(kids[0])}={u(kids[1])})^({u(kids[2])})▒{w(kids[3], 11)}"
    if k == "matrix":
        c = n.attr("cols")
        cells = [u(x) for x in kids]
        rows = "@".join("&".join(cells[i:i + c]) for i in range(0, len(cells), c))
        return f"(■({rows}))"
    if k == "accent":
        return f"{u(kids[0])}{UNI_ACC[n.attr('kind')]}"
    if k == "cases":
        return "{█(" + "@".join(u(c) for c in kids) + ")〗"
    if kids:
        return u(kids[0])
    return n.text


# ------------------------------------------------------------------ MathML (presentation)

def _mo(s):
    return f"<mo>{escape(s)}</mo>"


class MathML:
    def e(self, n):
        k, kids = n.kind, n.kids
        m = self.e
        if k == "num":
            return f"<mn>{n.text}</mn>"
        if k == "sym":
            t = cal_char(n.text, n.attr("font")) if n.attr("font") else DISPLAY.get(n.text, n.text)
            return f"<mi>{escape(t)}</mi>"
        if k == "const":
            return {"pi": "<mi>π</mi>", "e": "<mi>ⅇ</mi>", "i": "<mi>ⅈ</mi>", "inf": "<mi>∞</mi>"}[n.text]
        if k == "hole":
            return "<mi mathcolor='gray'>⬚</mi>"
        if k == "numset":
            return f"<mi>{NUMSETS[n.text]}</mi>"
        if k == "text":
            return f"<mtext>{escape(n.text)}</mtext>"
        if k in UNI_INFIX:
            p = DPREC[k]
            return f"<mrow>{self.w(kids[0], p)}{_mo(UNI_INFIX[k])}{self.w(kids[1], p + 1)}</mrow>"
        if k == "neg":
            return f"<mrow><mo>−</mo>{self.w(kids[0], 12)}</mrow>"
        if k == "lnot":
            return f"<mrow><mo>¬</mo>{self.w(kids[0], 12)}</mrow>"
        if k == "frac":
            return f"<mfrac>{m(kids[0])}{m(kids[1])}</mfrac>"
        if k == "pow":
            return f"<msup>{self.w(kids[0], 20)}{m(kids[1])}</msup>"
        if k == "subs":
            return f"<msub>{self.w(kids[0], 20)}{m(kids[1])}</msub>"
        if k == "subsup":
            return f"<msubsup>{self.w(kids[0], 20)}{m(kids[1])}{m(kids[2])}</msubsup>"
        if k == "presc":
            return f"<mmultiscripts>{m(kids[0])}<mprescripts/>{m(kids[1])}{m(kids[2])}</mmultiscripts>"
        if k == "fact":
            return f"<mrow>{self.w(kids[0], 20)}<mo>!</mo></mrow>"
        if k == "sqrt":
            return f"<msqrt>{m(kids[0])}</msqrt>"
        if k == "root":
            return f"<mroot>{m(kids[1])}{m(kids[0])}</mroot>"
        if k == "func":
            return f"<mrow><mi>{n.text}</mi><mo>⁡</mo><mrow><mo>(</mo>{m(kids[0])}<mo>)</mo></mrow></mrow>"
        if k == "logb":
            return f"<mrow><msub><mi>log</mi>{m(kids[0])}</msub><mo>⁡</mo><mrow><mo>(</mo>{m(kids[1])}<mo>)</mo></mrow></mrow>"
        if k in ("paren", "abs", "norm", "floor", "ceil"):
            l, r = {"paren": "()", "abs": "||", "norm": "‖‖", "floor": "⌊⌋", "ceil": "⌈⌉"}[k]
            return f"<mrow><mo fence='true'>{l}</mo>{m(kids[0])}<mo fence='true'>{r}</mo></mrow>"
        if k == "integral":
            op = UNI_INT[n.attr("kind", "int")]
            return (f"<mrow><msubsup><mo>{op}</mo>{m(kids[0])}{m(kids[1])}</msubsup>{m(kids[2])}"
                    f"<mo>ⅆ</mo>{m(kids[3])}</mrow>")
        if k in UNI_BIG:
            return (f"<mrow><munderover><mo>{UNI_BIG[k]}</mo><mrow>{m(kids[0])}<mo>=</mo>{m(kids[1])}</mrow>"
                    f"{m(kids[2])}</munderover>{self.w(kids[3], 11)}</mrow>")
        if k in ("lim", "limop"):
            op = "lim" if k == "lim" else n.text
            return f"<mrow><munder><mo>{op}</mo><mrow>{m(kids[0])}<mo>→</mo>{m(kids[1])}</mrow></munder>{self.w(kids[2], 11)}</mrow>"
        if k == "deriv":
            d = "∂" if n.attr("partial") else "d"
            return f"<mrow><mfrac><mi>{d}</mi><mrow><mi>{d}</mi>{m(kids[1])}</mrow></mfrac>{self.w(kids[0], 11)}</mrow>"
        if k in ("matrix", "cases", "tensor"):
            c = n.attr("cols") or (n.attr("shape") or [1])[-1] if k != "cases" else 1
            cells = [f"<mtd>{m(x)}</mtd>" for x in kids]
            rows = "".join("<mtr>" + "".join(cells[i:i + c]) + "</mtr>" for i in range(0, len(cells), c))
            lines = ""
            if n.attr("aug") is not None:
                cl = ["none"] * (c - 1)
                cl[n.attr("aug") - 1] = "solid"
                lines = f" columnlines='{' '.join(cl)}'"
            align = " columnalign='left'" if k == "cases" else ""
            table = f"<mtable{lines}{align}>{rows}</mtable>"
            l, r = ("{", "") if k == "cases" else ("(", ")")
            return f"<mrow><mo>{l}</mo>{table}<mo>{r}</mo></mrow>"
        if k == "accent":
            a = n.attr("kind")
            ch = {"vec": "→", "bar": "¯", "dbar": "═", "hat": "^", "tilde": "~",
                  "dot": "˙", "ddot": "¨", "dddot": "⃛", "check": "ˇ",
                  "breve": "˘", "obrace": "⏞", "ubrace": "⏟", "ubar": "_",
                  "udbar": "‗", "oarrow": "→", "larrow": "←", "uvec": "→"}[a]
            tag = "munder" if a in UNDER else "mover"
            att = "accentunder" if a in UNDER else "accent"
            return f"<{tag} {att}='true'>{m(kids[0])}<mo>{ch}</mo></{tag}>"
        if k == "strike":
            notation = {"v": "verticalstrike", "h": "horizontalstrike", "r": "updiagonalstrike",
                        "f": "downdiagonalstrike"}[n.attr("dir")]
            return f"<menclose notation='{notation}'>{m(kids[0])}</menclose>"
        if k == "style":
            att = (f" mathcolor='{n.attr('color')}'" if n.attr("color") else "") + (" mathvariant='bold'" if n.attr("bold") else "")
            return f"<mstyle{att}>{m(kids[0])}</mstyle>"
        if k == "glyph":
            return f"<mglyph src='glyph-{n.text}.svg' alt='{n.text}' height='1em' width='1em'/>"
        if k == "polygon":
            sats = "".join(m(c) for c in kids[1:])
            return (f"<semantics><mrow>{m(kids[0])}</mrow><annotation-xml encoding='application/x-exisosgrafy'>"
                    f"<mrow>{sats}</mrow></annotation-xml></semantics>")
        if k in ("forall", "exists"):
            q = "∀" if k == "forall" else "∃"
            return f"<mrow><mo>{q}</mo>{m(kids[0])}<mo>∈</mo>{m(kids[1])}<mo>:</mo>{m(kids[2])}</mrow>"
        if k == "mapsto":
            return f"<mrow>{m(kids[0])}<mo>↦</mo>{m(kids[1])}</mrow>"
        if k == "angle":
            return f"<mrow><mo>∠</mo>{m(kids[0])}</mrow>"
        if k in ("pm", "mp"):
            return f"<mrow>{m(kids[0])}<mo>{UNI_INFIX[k]}</mo>{m(kids[1])}</mrow>"
        if kids:
            return "<mrow>" + "".join(m(c) for c in kids) + "</mrow>"
        return f"<mi>{escape(n.text)}</mi>"

    def w(self, n, need):
        s = self.e(n)
        return f"<mrow><mo>(</mo>{s}<mo>)</mo></mrow>" if prec(n) < need else s


def to_mathml(n, display=True, rtl=False):
    att = " display='block'" if display else ""
    att += " dir='rtl'" if rtl else ""
    return f"<math xmlns='http://www.w3.org/1998/Math/MathML'{att}>{MathML().e(n)}</math>"


# ------------------------------------------------------------------ OMML (Office Math)

def _r(t, upright=False):
    pr = "<m:rPr><m:sty m:val='p'/></m:rPr>" if upright else ""
    return f"<m:r>{pr}<m:t>{escape(t)}</m:t></m:r>"


def to_omml(n):
    k, kids = n.kind, n.kids
    o = to_omml

    def e(x):
        return f"<m:e>{o(x)}</m:e>"
    if k in ("num", "text"):
        return _r(n.text, True)
    if k == "sym":
        return _r(cal_char(n.text, n.attr("font")) if n.attr("font") else DISPLAY.get(n.text, n.text))
    if k == "const":
        return _r({"pi": "π", "e": "e", "i": "i", "inf": "∞"}[n.text])
    if k == "hole":
        return _r("⬚")
    if k in UNI_INFIX:
        p = DPREC[k]
        a, b = o(kids[0]), o(kids[1])
        if prec(kids[0]) < p:
            a = f"<m:d>{e(kids[0])}</m:d>"
        need = 10.5 if kids[1].kind in PREFIX and p <= 10 else p + 1
        if prec(kids[1]) < need:
            b = f"<m:d>{e(kids[1])}</m:d>"
        return a + _r(UNI_INFIX[k]) + b
    if k == "fact":
        base = f"<m:d>{e(kids[0])}</m:d>" if prec(kids[0]) < 20 else o(kids[0])
        return base + _r("!", True)
    if k == "neg":
        return _r("−") + o(kids[0])
    if k == "frac":
        return f"<m:f><m:num>{o(kids[0])}</m:num><m:den>{o(kids[1])}</m:den></m:f>"
    if k == "pow":
        return f"<m:sSup>{e(kids[0])}<m:sup>{o(kids[1])}</m:sup></m:sSup>"
    if k == "subs":
        return f"<m:sSub>{e(kids[0])}<m:sub>{o(kids[1])}</m:sub></m:sSub>"
    if k == "subsup":
        return f"<m:sSubSup>{e(kids[0])}<m:sub>{o(kids[1])}</m:sub><m:sup>{o(kids[2])}</m:sup></m:sSubSup>"
    if k == "presc":
        return f"<m:sPre><m:sub>{o(kids[1])}</m:sub><m:sup>{o(kids[2])}</m:sup>{e(kids[0])}</m:sPre>"
    if k == "sqrt":
        return f"<m:rad><m:radPr><m:degHide m:val='1'/></m:radPr><m:deg/>{e(kids[0])}</m:rad>"
    if k == "root":
        return f"<m:rad><m:deg>{o(kids[0])}</m:deg>{e(kids[1])}</m:rad>"
    if k == "func":
        return f"<m:func><m:fName>{_r(n.text, True)}</m:fName><m:e><m:d>{e(kids[0])}</m:d></m:e></m:func>"
    if k in ("paren", "abs", "norm", "floor", "ceil"):
        l, r = {"paren": "()", "abs": "||", "norm": "‖‖", "floor": "⌊⌋", "ceil": "⌈⌉"}[k]
        return f"<m:d><m:dPr><m:begChr m:val='{l}'/><m:endChr m:val='{r}'/></m:dPr>{e(kids[0])}</m:d>"
    if k == "integral":
        ch = UNI_INT[n.attr("kind", "int")]
        return (f"<m:nary><m:naryPr><m:chr m:val='{ch}'/></m:naryPr><m:sub>{o(kids[0])}</m:sub>"
                f"<m:sup>{o(kids[1])}</m:sup><m:e>{o(kids[2])}{_r(' d', True)}{o(kids[3])}</m:e></m:nary>")
    if k in UNI_BIG:
        return (f"<m:nary><m:naryPr><m:chr m:val='{UNI_BIG[k]}'/><m:limLoc m:val='undOvr'/></m:naryPr>"
                f"<m:sub>{o(kids[0])}{_r('=')}{o(kids[1])}</m:sub><m:sup>{o(kids[2])}</m:sup>{e(kids[3])}</m:nary>")
    if k == "lim":
        return (f"<m:func><m:fName><m:limLow><m:e>{_r('lim')}</m:e><m:lim>{o(kids[0])}{_r(chr(0x2192))}{o(kids[1])}"
                f"</m:lim></m:limLow></m:fName>{e(kids[2])}</m:func>")
    if k == "matrix":
        c = n.attr("cols")
        cells = [e(x) for x in kids]
        rows = "".join("<m:mr>" + "".join(cells[i:i + c]) + "</m:mr>" for i in range(0, len(cells), c))
        return f"<m:d><m:e><m:m>{rows}</m:m></m:e></m:d>"
    if k == "cases":
        rows = "".join(e(c) for c in kids)
        return f"<m:d><m:dPr><m:begChr m:val='{{'/><m:endChr m:val=''/></m:dPr><m:e><m:eqArr>{rows}</m:eqArr></m:e></m:d>"
    if k == "accent":
        a = n.attr("kind")
        if a in ("bar", "ubar"):
            pos = "bot" if a == "ubar" else "top"
            return f"<m:bar><m:barPr><m:pos m:val='{pos}'/></m:barPr>{e(kids[0])}</m:bar>"
        if a in ("obrace", "ubrace"):
            pos = "bot" if a == "ubrace" else "top"
            return f"<m:groupChr><m:groupChrPr><m:chr m:val='{UNI_ACC[a]}'/><m:pos m:val='{pos}'/></m:groupChrPr>{e(kids[0])}</m:groupChr>"
        return f"<m:acc><m:accPr><m:chr m:val='{UNI_ACC[a]}'/></m:accPr>{e(kids[0])}</m:acc>"
    if k == "strike":
        flag = {"v": "strikeV", "h": "strikeH", "r": "strikeBLTR", "f": "strikeTLBR"}[n.attr("dir")]
        hide = "".join(f"<m:{s} m:val='1'/>" for s in ("hideTop", "hideBot", "hideLeft", "hideRight"))
        return f"<m:borderBox><m:borderBoxPr>{hide}<m:{flag} m:val='1'/></m:borderBoxPr>{e(kids[0])}</m:borderBox>"
    if kids:
        return "".join(o(c) for c in kids)
    return _r(n.text)


def omml_document(n):
    ns = "xmlns:m='http://schemas.openxmlformats.org/officeDocument/2006/math'"
    return f"<m:oMathPara {ns}><m:oMath>{to_omml(n)}</m:oMath></m:oMathPara>"


# ------------------------------------------------------------------ Typst

TY_INFIX = {"add": "+", "sub": "-", "mul": " ", "dot": "dot.op", "cross": "times", "pm": "plus.minus",
            "mp": "minus.plus", "ldiv": "div", "sfrac": "slash", "eq": "=", "ne": "!=", "lt": "<", "gt": ">",
            "le": "<=", "ge": ">=", "approx": "approx", "equiv": "equiv", "propto": "prop",
            "sim": "tilde.op", "cong": "tilde.equiv", "perp": "perp", "parallel": "parallel",
            "in": "in", "notin": "in.not", "subset": "subset", "subseteq": "subset.eq",
            "supset": "supset", "supseteq": "supset.eq", "to": "->", "union": "union",
            "inter": "sect", "setminus": "without", "land": "and", "lor": "or", "implies": "==>",
            "iff": "<==>"}
TY_ACC = {"vec": "arrow", "bar": "overline", "dbar": "overline(overline", "hat": "hat", "tilde": "tilde",
          "dot": "dot", "ddot": "dot.double", "dddot": "dot.triple", "check": "caron", "breve": "breve",
          "obrace": "overbrace", "ubrace": "underbrace", "ubar": "underline", "udbar": "underline(underline",
          "oarrow": "arrow", "larrow": "arrow.l", "uvec": "underline"}


def to_typst(n):
    k, kids = n.kind, n.kids
    t = to_typst

    def w(c, need):
        return f"({t(c)})" if prec(c) < need else t(c)
    if k == "num":
        return n.text
    if k == "sym":
        if n.attr("font"):
            return f"{ {'cal': 'cal', 'frak': 'frak', 'bf': 'bold'}[n.attr('font')] }({n.text})"
        name = LATEX_NAME.get(n.text, n.text)
        return name if (len(name) == 1 or name in LATEX_NAME.values()) else f'italic("{name}")'
    if k == "const":
        return {"pi": "pi", "e": "e", "i": "i", "inf": "infinity"}[n.text]
    if k == "numset":
        return n.text * 2
    if k in TY_INFIX:
        p = DPREC[k]
        return f"{w(kids[0], p)} {TY_INFIX[k]} {w(kids[1], p + 1)}"
    if k == "neg":
        return f"-{w(kids[0], 12)}"
    if k == "frac":
        return f"frac({t(kids[0])}, {t(kids[1])})"
    if k == "pow":
        return f"{w(kids[0], 20)}^({t(kids[1])})"
    if k == "subs":
        return f"{w(kids[0], 20)}_({t(kids[1])})"
    if k == "subsup":
        return f"{w(kids[0], 20)}_({t(kids[1])})^({t(kids[2])})"
    if k == "presc":
        return f"attach({t(kids[0])}, tl: {t(kids[2])}, bl: {t(kids[1])})"
    if k == "sqrt":
        return f"sqrt({t(kids[0])})"
    if k == "root":
        return f"root({t(kids[0])}, {t(kids[1])})"
    if k == "func":
        return f"{n.text}({t(kids[0])})"
    if k in ("abs", "norm", "floor", "ceil"):
        return f"{k}({t(kids[0])})"
    if k == "paren":
        return f"lr(({t(kids[0])}))"
    if k == "integral":
        op = {"int": "integral", "iint": "integral.double", "iiint": "integral.triple", "oint": "integral.cont",
              "oiint": "integral.surf", "oiiint": "integral.vol"}[n.attr("kind", "int")]
        return f"{op}_({t(kids[0])})^({t(kids[1])}) {t(kids[2])} dif {t(kids[3])}"
    if k in ("sum", "prod", "coprod", "bigcup", "bigcap"):
        op = {"sum": "sum", "prod": "product", "coprod": "product.co", "bigcup": "union.big", "bigcap": "sect.big"}[k]
        return f"{op}_({t(kids[0])}={t(kids[1])})^({t(kids[2])}) {w(kids[3], 11)}"
    if k == "lim":
        return f"lim_({t(kids[0])} -> {t(kids[1])}) {w(kids[2], 11)}"
    if k == "matrix":
        c = n.attr("cols")
        cells = [t(x) for x in kids]
        rows = "; ".join(", ".join(cells[i:i + c]) for i in range(0, len(cells), c))
        aug = f"augment: {n.attr('aug')}, " if n.attr("aug") is not None else ""
        return f'mat(delim: "(", {aug}{rows})'
    if k == "cases":
        return "cases(" + ", ".join(t(c) for c in kids) + ")"
    if k == "accent":
        a = TY_ACC[n.attr("kind")]
        close = ")" * (a.count("(") + 1)
        if n.attr("kind") in ("vec", "hat", "tilde", "dot", "ddot", "dddot", "check", "breve", "oarrow", "larrow"):
            return f"accent({t(kids[0])}, {a})"
        return f"{a}({t(kids[0])}{close}"
    if k == "strike":
        ang = {"v": "90deg", "h": "0deg", "r": "45deg", "f": "-45deg"}[n.attr("dir")]
        ln = {"S": "60%", "M": "100%", "L": "140%"}[n.attr("len", "M")]
        return f"cancel({t(kids[0])}, angle: {ang}, length: {ln})"
    if k == "style" and n.attr("color"):
        return f"#text(fill: {n.attr('color')})[${t(kids[0])}$]"
    if kids:
        return t(kids[0])
    return f'"{n.text}"'


# ------------------------------------------------------------------ spoken text (screen readers)

SAY = {"add": "plus", "sub": "minus", "mul": "times", "dot": "dot", "cross": "cross", "pm": "plus or minus",
       "eq": "equals", "ne": "is not equal to", "lt": "is less than", "gt": "is greater than",
       "le": "is less than or equal to", "ge": "is greater than or equal to", "approx": "is approximately",
       "in": "is an element of", "subset": "is a subset of", "union": "union", "inter": "intersection",
       "land": "and", "lor": "or", "implies": "implies", "iff": "if and only if"}


def to_speech(n):
    k, kids = n.kind, n.kids
    s = to_speech
    if k in ("num",):
        return n.text
    if k == "sym":
        return n.text.rstrip("_")
    if k == "const":
        return {"pi": "pi", "e": "e", "i": "i", "inf": "infinity"}[n.text]
    if k in SAY:
        return f"{s(kids[0])} {SAY[k]} {s(kids[1])}"
    if k == "neg":
        return f"negative {s(kids[0])}"
    if k == "frac":
        return f"start fraction {s(kids[0])} over {s(kids[1])} end fraction"
    if k == "pow":
        e = kids[1]
        if e.kind == "num" and e.text == "2":
            return f"{s(kids[0])} squared"
        return f"{s(kids[0])} raised to the power {s(e)} end power"
    if k == "subs":
        return f"{s(kids[0])} sub {s(kids[1])}"
    if k == "sqrt":
        return f"square root of {s(kids[0])} end root"
    if k == "root":
        return f"root of index {s(kids[0])} of {s(kids[1])} end root"
    if k == "func":
        return f"{n.text} of {s(kids[0])}"
    if k == "integral":
        return f"integral from {s(kids[0])} to {s(kids[1])} of {s(kids[2])} d {s(kids[3])}"
    if k in ("sum", "prod"):
        word = "sum" if k == "sum" else "product"
        return f"{word} from {s(kids[0])} equals {s(kids[1])} to {s(kids[2])} of {s(kids[3])}"
    if k == "matrix":
        return f"{n.attr('rows')} by {n.attr('cols')} matrix, " + ", ".join(s(c) for c in kids)
    if k == "accent":
        return f"{s(kids[0])} {n.attr('kind')}"
    if k in ("paren", "abs"):
        return f"{'open paren' if k == 'paren' else 'absolute value of'} {s(kids[0])} {'close paren' if k == 'paren' else 'end absolute value'}"
    if kids:
        return " ".join(s(c) for c in kids)
    return n.text
