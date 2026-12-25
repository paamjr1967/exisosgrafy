"""Pratt parser for the LaTeX subset written by the LaTeX emitter (and typed by users)."""
import re
from .core import Node, N, EditError
from .symbols import LATEX_NAME
from .emit_markup import INFIX, DPREC, ACCENTS, INTS, BIGOP, FUNC_TEX, ENV

TOKEN = re.compile(r"\\mathrm\{d\}|\\[a-zA-Z]+|\\[,;!{}|\\]|\d+(?:\.\d*)?|\.\d+|\s+|.")
INFIX_TOK = {v: k for k, v in INFIX.items() if k != "mul"}
INFIX_TOK["\\ne"] = "ne"; INFIX_TOK["\\le"] = "le"; INFIX_TOK["\\ge"] = "ge"
INFIX_TOK["\\cdot"] = "dot"; INFIX_TOK["\\times"] = "cross"
GREEK_TOK = {"\\" + v: k for k, v in LATEX_NAME.items()}
FUNC_TOK = {"\\" + f: f for f in ["sin", "cos", "tan", "sec", "csc", "cot", "sinh", "cosh", "tanh", "exp", "log", "ln"]}
FUNC_TOK.update({v: k for k, v in FUNC_TEX.items() if v.startswith("\\arc")})
OPNAME = {"arsinh": "asinh", "arcosh": "acosh", "artanh": "atanh"}
ACC_TOK = {v: k for k, v in ACCENTS.items()}
INT_TOK = {v: k for k, v in INTS.items()}
BIG_TOK = {v: k for k, v in BIGOP.items()}
ENV_TOK = {v: k for k, v in ENV.items()}
STOP = {"}", "]", ")", "&", "\\\\", "\\end", "\\right", "\\colon", "DIFF", None}
LEFT = {"(": ("paren", None), "[": ("paren", "["), "\\{": ("paren", "{"), "|": ("abs", None),
        "\\|": ("norm", None), "\\lfloor": ("floor", None), "\\lceil": ("ceil", None)}


class Parser:
    def __init__(self, src):
        src, self.ce = self._stash_ce(src)
        toks = []
        for t in TOKEN.findall(src):
            if t.isspace():
                continue
            toks.append("DIFF" if t == "\\mathrm{d}" else t)
        self.t, self.i = toks, 0

    @staticmethod
    def _stash_ce(src):
        """Replace the body of each \\ce{...} by its index: chemistry text keeps its spaces."""
        out, stash, i = [], [], 0
        while True:
            j = src.find("\\ce{", i)
            if j < 0:
                out.append(src[i:])
                return "".join(out), stash
            k, depth = j + 4, 1
            while k < len(src) and depth:
                depth += (src[k] == "{") - (src[k] == "}")
                k += 1
            if depth:
                raise EditError("Unbalanced braces in \\ce")
            out.append(src[i:j] + "\\ce{" + str(len(stash)) + "}")
            stash.append(src[j + 4:k - 1])
            i = k

    # token helpers
    def peek(self, k=0):
        j = self.i + k
        return self.t[j] if j < len(self.t) else None

    def take(self, expect=None):
        tok = self.peek()
        if expect is not None and tok != expect:
            raise EditError(f"Expected {expect!r} but found {tok!r}")
        self.i += 1
        return tok

    def raw_group(self):
        """Return the raw text inside {...} without parsing (identifiers, colours, ids)."""
        self.take("{")
        out, depth = [], 1
        while True:
            tok = self.take()
            if tok is None:
                raise EditError("Unbalanced braces")
            depth += tok == "{"
            depth -= tok == "}"
            if depth == 0:
                return "".join(out)
            out.append(tok)

    def env_name(self):
        save = self.i
        self.take("\\begin")
        name = self.raw_group()
        self.i = save
        return name

    def group(self):
        self.take("{")
        node = self.expr(0) if self.peek() != "}" else Node("text", "")
        self.take("}")
        return node

    def arg(self):
        return self.group() if self.peek() == "{" else self.primary(postfix=False)

    # grammar
    def expr(self, minp):
        left = self.unary()
        while True:
            tok = self.peek()
            if tok == "\\," and self.peek(1) == "DIFF":
                break
            if tok in INFIX_TOK:
                kind = INFIX_TOK[tok]
                p = DPREC[kind]
                if p < minp:
                    break
                self.take()
                left = Node(kind, "", (left, self.expr(p + 1)))
            elif tok == "\\mapsto" and minp <= 0:
                self.take()
                left = N("mapsto", left, self.expr(0))
            elif tok == "\\,":
                if 11 < minp:
                    break
                self.take()
                left = N("mul", left, self.expr(12))
            elif tok in STOP or tok in ("^", "_", "!"):
                break
            else:   # juxtaposition is an implicit product
                if 11 < minp:
                    break
                left = N("mul", left, self.expr(12))
        return left

    def unary(self):
        tok = self.peek()
        if tok == "-":
            self.take(); return N("neg", self.expr(12))
        if tok == "\\neg":
            self.take(); return N("lnot", self.expr(12))
        if tok == "\\angle":
            self.take(); return N("angle", self.expr(12))
        if tok in BIG_TOK:
            self.take(); self.take("_"); self.take("{")
            var = self.expr(5); self.take("="); lo = self.expr(0); self.take("}")
            self.take("^"); hi = self.arg()
            return N(BIG_TOK[tok], var, lo, hi, self.expr(11))
        if tok in ("\\lim", "\\sup", "\\inf", "\\max", "\\min"):
            self.take(); self.take("_"); self.take("{")
            var = self.expr(5); self.take("\\to"); to = self.expr(0); self.take("}")
            body = self.expr(11)
            if tok == "\\lim":
                return N("lim", var, to, body)
            return N("limop", var, to, body, text=tok[1:])
        if tok == "\\frac" and self.peek(1) == "{" and self.peek(2) in ("DIFF", "\\partial") and self.peek(3) == "}":
            partial = self.peek(2) == "\\partial"
            self.i += 4
            self.take("{"); self.take(); var = self.primary(postfix=False); self.take("}")
            body = self.expr(11)
            return N("deriv", body, var, partial=True) if partial else N("deriv", body, var)
        if tok in ("\\forall", "\\exists"):
            self.take(); var = self.primary(postfix=False); self.take("\\in")
            dom = self.expr(5); self.take("\\colon")
            return N(tok[1:], var, dom, self.expr(0))
        return self.primary()

    def primary(self, postfix=True):
        node = self.atom()
        while postfix:
            tok = self.peek()
            if tok == "^":
                self.take(); node = N("pow", node, self.arg())
            elif tok == "_":
                self.take(); idx = self.arg()
                if self.peek() == "^":
                    self.take(); node = N("subsup", node, idx, self.arg())
                else:
                    node = N("subs", node, idx)
            elif tok == "!":
                self.take(); node = N("fact", node)
            else:
                break
        return node

    def atom(self):
        tok = self.take()
        if tok is None:
            raise EditError("Unexpected end of input")
        if re.fullmatch(r"\d+(\.\d*)?|\.\d+", tok):
            return Node("num", tok)
        if len(tok) == 1 and tok.isalpha():
            return Node("sym", tok)
        if tok == "(":
            node = self.expr(0); self.take(")"); return node
        if tok == "{":
            if self.peek() == "}" and self.peek(1) == "_":   # {}_{a}^{b}X prescripts
                self.take(); self.take("_"); lo = self.arg(); self.take("^"); hi = self.arg()
                return N("presc", self.primary(postfix=False), lo, hi)
            node = self.expr(0); self.take("}"); return node
        if tok == "\\pi":
            return Node("const", "pi")
        if tok in GREEK_TOK:
            return Node("sym", GREEK_TOK[tok])
        if tok == "\\infty":
            return Node("const", "inf")
        if tok == "\\square":
            return Node("hole")
        if tok == "\\mathrm":
            return Node("const", self.raw_group())
        if tok == "\\mathit":
            return Node("sym", self.raw_group())
        if tok in ("\\mathcal", "\\mathfrak", "\\mathbf"):
            return N("sym", text=self.raw_group(), font={"\\mathcal": "cal", "\\mathfrak": "frak", "\\mathbf": "bf"}[tok])
        if tok == "\\mathbb":
            return Node("numset", self.raw_group())
        if tok == "\\text":
            return Node("text", self.raw_group())
        if tok == "\\num":
            return Node("num", self.raw_group())
        if tok in ("\\frac", "\\cfrac"):
            num, den = self.group(), self.group()
            return N("frac", num, den, style="c") if tok == "\\cfrac" else N("frac", num, den)
        if tok == "\\sqrt":
            if self.peek() == "[":
                self.take(); idx = self.expr(0); self.take("]")
                return N("root", idx, self.group())
            return N("sqrt", self.group())
        if tok in FUNC_TOK or tok == "\\operatorname":
            name = FUNC_TOK.get(tok) or OPNAME[self.raw_group()]
            if name == "log" and self.peek() == "_":
                self.take(); base = self.arg()
                return N("logb", base, self.primary(postfix=False))
            return N("func", self.primary(postfix=False), text=name)
        if tok == "\\left":
            opener = self.take()
            if opener == "(" and self.peek() == "\\begin" and self.env_name() == "array":
                m = self.environment()
                self.take("\\right"); self.take(")")
                return m
            kind, shape = LEFT[opener]
            inner = self.expr(0)
            self.take("\\right"); self.take()
            return N(kind, inner, shape=shape) if shape else N(kind, inner)
        if tok == "\\int" and self.peek() != "_":
            body = self.expr(0); self.take("\\,"); self.take("DIFF")
            return N("intindef", body, self.primary(postfix=False))
        if tok in INT_TOK:
            self.take("_"); lo = self.arg(); self.take("^"); hi = self.arg()
            body = self.expr(0); self.take("\\,"); self.take("DIFF")
            var = self.primary(postfix=False)
            return N("integral", lo, hi, body, var, kind=INT_TOK[tok])
        if tok in ACC_TOK or tok in ("\\bar", "\\underline"):
            inner = self.arg()
            if tok == "\\bar" and inner.kind == "accent" and inner.attr("kind") == "bar":
                return N("accent", inner.kids[0], kind="dbar")
            if tok == "\\underline" and inner.kind == "accent" and inner.attr("kind") == "ubar":
                return N("accent", inner.kids[0], kind="udbar")
            return N("accent", inner, kind=ACC_TOK[tok])
        if tok in ("\\cancel", "\\bcancel"):
            return N("strike", self.group(), dir="r" if tok == "\\cancel" else "f", len="M")
        if tok == "\\exgstrike":
            d, ln = self.raw_group(), self.raw_group()
            return N("strike", self.group(), dir=d, len=ln)
        if tok == "\\exgpolygon":
            self.take("[")
            spec = []
            while self.peek() != "]":
                spec.append(self.take())
            self.take("]")
            n, rot = "".join(spec).split(",")
            base, sats = self.group(), []
            for _ in range(int(n)):
                sats.append(self.group())
            return N("polygon", base, *sats, n=int(n), rot=float(rot) if "." in rot else int(rot))
        if tok == "\\textcolor":
            color = self.raw_group()
            inner = self.group()
            if inner.kind == "style" and inner.attr("bold"):
                return inner.with_attrs(color=color)
            return N("style", inner, color=color)
        if tok == "\\boldsymbol":
            return N("style", self.group(), bold=True)
        if tok == "\\ce":
            from .chem import from_mhchem
            return from_mhchem(self.ce[int(self.raw_group())])
        if tok == "\\exgtensor":
            shape = tuple(int(v) for v in self.raw_group().split(","))
            self.take("{")
            cells = [self.expr(0)]
            while self.peek() == "&":
                self.take()
                cells.append(self.expr(0))
            self.take("}")
            return N("tensor", *cells, shape=shape)
        if tok == "\\exgglyph":
            return Node("glyph", self.raw_group())
        if tok == "\\begin":
            self.i -= 1
            return self.environment()
        raise EditError(f"Unsupported token {tok!r}")

    def environment(self):
        self.take("\\begin")
        env = self.raw_group()
        aug = None
        if env == "array":
            spec = self.raw_group()
            aug = spec.find("|")
            aug = None if aug < 0 else aug
        rows, row = [], []
        while True:
            row.append(self.expr(0))
            tok = self.take()
            if tok == "&":
                continue
            rows.append(row); row = []
            if tok == "\\\\":
                continue
            if tok == "\\end":
                self.raw_group()
                break
            raise EditError(f"Unexpected {tok!r} in environment")
        if env == "cases":
            return N("cases", *[r[0] for r in rows])
        cells = [c for r in rows for c in r]
        attrs = dict(rows=len(rows), cols=len(rows[0]))
        if aug is not None:
            attrs["aug"] = aug
        else:
            attrs["delim"] = ENV_TOK.get(env, "")
        return N("matrix", *cells, **attrs)


def parse_latex(src: str) -> Node:
    p = Parser(src)
    node = p.expr(0)
    if p.peek() is not None:
        raise EditError(f"Trailing input at {p.peek()!r}")
    return node
