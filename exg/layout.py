"""Box layout engine: measures glyphs, composes boxes recursively and records hit regions."""
from __future__ import annotations
import math
import os
from dataclasses import dataclass, field
from functools import lru_cache
from typing import List, Tuple

import matplotlib
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath, TextToPath

from .core import Node, REGISTRY
from .symbols import DISPLAY, NUMSETS, CONSTS, cal_char, ARABIC_DIGITS, MIRROR
from . import glyphs as glyph_store

_TTF = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
FONTS = {
    "rm": FontProperties(fname=os.path.join(_TTF, "STIXGeneral.ttf")),
    "it": FontProperties(fname=os.path.join(_TTF, "STIXGeneralItalic.ttf")),
    "bf": FontProperties(fname=os.path.join(_TTF, "STIXGeneralBol.ttf")),
    "bfit": FontProperties(fname=os.path.join(_TTF, "STIXGeneralBolIta.ttf")),
    "big": FontProperties(fname=os.path.join(_TTF, "STIXSizOneSymReg.ttf")),
    "ar": FontProperties(fname=os.path.join(_TTF, "DejaVuSans.ttf")),
    "dvs": FontProperties(fname=os.path.join(_TTF, "DejaVuSerif.ttf")),
}
_T2P = TextToPath()
SCRIPT = 0.71
BINOPS = {"add": "+", "sub": "−", "dot": "⋅", "cross": "×", "pm": "±", "mp": "∓",
          "ldiv": "÷", "setminus": "∖", "union": "∪", "inter": "∩", "land": "∧",
          "lor": "∨"}
RELOPS = {"eq": "=", "ne": "≠", "lt": "<", "gt": ">", "le": "≤", "ge": "≥", "approx": "≈",
          "equiv": "≡", "propto": "∝", "sim": "∼", "cong": "≅", "perp": "⟂",
          "parallel": "∥", "in": "∈", "notin": "∉", "subset": "⊂", "subseteq": "⊆",
          "supset": "⊃", "supseteq": "⊇", "to": "→", "implies": "⟹", "iff": "⟺",
          "mapsto": "↦"}
BIG = {"sum": "∑", "prod": "∏", "coprod": "∐", "bigcup": "⋃", "bigcap": "⋂"}
INTS = {"int": "∫", "iint": "∬", "iiint": "∭", "oint": "∮", "oiint": "∯", "oiiint": "∰"}
FUNC_NAMES = {"asin": "arcsin", "acos": "arccos", "atan": "arctan", "asinh": "arsinh", "acosh": "arcosh",
              "atanh": "artanh"}


@dataclass
class Box:
    w: float = 0.0
    a: float = 0.0
    d: float = 0.0
    ops: List[tuple] = field(default_factory=list)
    hits: List[Tuple[tuple, float, float, float, float]] = field(default_factory=list)

    def place(self, other: "Box", dx: float, dy: float):
        for op in other.ops:
            self.ops.append(shift_op(op, dx, dy))
        for p, x0, y0, x1, y1 in other.hits:
            self.hits.append((p, x0 + dx, y0 + dy, x1 + dx, y1 + dy))


def shift_op(op, dx, dy):
    t = op[0]
    if t == "glyph":
        _, x, y, ch, size, font, color, flip = op
        return ("glyph", x + dx, y + dy, ch, size, font, color, flip)
    if t in ("rule", "rect"):
        return (t, op[1] + dx, op[2] + dy) + op[3:]
    if t == "line":
        _, x0, y0, x1, y1, *rest = op
        return ("line", x0 + dx, y0 + dy, x1 + dx, y1 + dy, *rest)
    if t == "path":
        _, verts, codes, *rest = op
        return ("path", [(x + dx, y + dy) for x, y in verts], codes, *rest)
    raise ValueError(t)


@lru_cache(maxsize=4096)
def metrics(ch, size, font):
    prop = FONTS[font]
    w, h, d = _T2P.get_text_width_height_descent(ch, prop.copy(), ismath=False)
    scale = size / _T2P.FONT_SCALE * 1.0
    path = TextPath((0, 0), ch, size=size, prop=prop)
    ext = path.get_extents() if len(path.vertices) else None
    adv = w * size / prop.get_size_in_points()
    if ext is None:
        return adv, 0.0, 0.0, 0.0, 0.0
    return adv, max(ext.y1, 0.0), max(-ext.y0, 0.0), ext.x0, ext.x1


class Ctx:
    def __init__(self, size=24.0, color="#1b1b1b", fdepth=0, rtl=False, digits="western", sel=None, accent="#2a6f73"):
        self.size, self.color, self.fdepth, self.rtl, self.digits = size, color, fdepth, rtl, digits
        self.sel, self.accent = sel, accent

    def child(self, **kw):
        c = Ctx(self.size, self.color, self.fdepth, self.rtl, self.digits, self.sel, self.accent)
        for k, v in kw.items():
            setattr(c, k, v)
        return c


@lru_cache(maxsize=None)
def has_glyph(ch, font):
    from matplotlib.ft2font import FT2Font
    return FT2Font(FONTS[font].get_file()).get_char_index(ord(ch)) != 0


def glyph(ch, ctx, font="it", size=None, color=None, flip=False):
    s = size or ctx.size
    if not has_glyph(ch, font):
        font = "rm" if has_glyph(ch, "rm") else "dvs"
    adv, a, d, x0, x1 = metrics(ch, s, font)
    b = Box(adv, a, d)
    b.ops.append(("glyph", 0.0, 0.0, ch, s, font, color or ctx.color, flip))
    return b


def text_run(txt, ctx, font="rm", size=None):
    return hbox([glyph(c, ctx, font, size) for c in txt])


def kern(w):
    return Box(w, 0, 0)


def hbox(parts, gap=0.0):
    out = Box()
    x = 0.0
    for i, p in enumerate(parts):
        out.place(p, x, 0.0)
        x += p.w + (gap if i < len(parts) - 1 else 0)
        out.a, out.d = max(out.a, p.a), max(out.d, p.d)
    out.w = x
    return out


def raise_box(b, dy):
    out = Box(b.w, b.a + dy, b.d - dy)
    out.place(b, 0, dy)
    out.a, out.d = max(out.a, 0), max(out.d, 0)
    return out


def axis(ctx):
    return 0.25 * ctx.size


def line(x0, y0, x1, y1, lw, color, dash=None):
    return ("line", x0, y0, x1, y1, lw, color, dash)


# ---------------------------------------------------------------- delimiters and accents

def delimiter(kind, top, bottom, ctx, side="l"):
    h = top - bottom
    s = ctx.size
    lw = max(0.055 * s, 0.9)
    c = ctx.color
    w = 0.32 * s + 0.04 * h
    b = Box(w, top, -bottom)
    if kind == "(":
        x1, x0 = 0.78 * w, 0.18 * w
        verts = [(x1, top), (x0, top - 0.3 * h), (x0, bottom + 0.3 * h), (x1, bottom)]
        b.ops.append(("path", verts, [1, 4, 4, 4], lw, c, None))
    elif kind == "[":
        x0, x1 = 0.3 * w, 0.85 * w
        b.ops.append(("path", [(x1, top), (x0, top), (x0, bottom), (x1, bottom)], [1, 2, 2, 2], lw, c, None))
    elif kind == "{":
        m = (top + bottom) / 2
        x0, xm, x1 = 0.12 * w, 0.5 * w, 0.88 * w
        r = min(0.12 * h, 0.25 * s)
        verts = [(x1, top), (xm, top), (xm, top), (xm, top - r), (xm, m + r),
                 (xm, m + 0.25 * r), (x0 + 0.3 * (xm - x0), m), (x0, m),
                 (x0 + 0.3 * (xm - x0), m), (xm, m - 0.25 * r), (xm, m - r), (xm, bottom + r),
                 (xm, bottom), (xm, bottom), (x1, bottom)]
        codes = [1, 4, 4, 4, 2, 4, 4, 4, 4, 4, 4, 2, 4, 4, 4]
        b.ops.append(("path", verts, codes, lw, c, None))
    elif kind == "|":
        b.w = 0.25 * s
        b.ops.append(line(0.125 * s, top, 0.125 * s, bottom, lw, c))
    elif kind == "||":
        b.w = 0.38 * s
        b.ops += [line(0.11 * s, top, 0.11 * s, bottom, lw, c), line(0.27 * s, top, 0.27 * s, bottom, lw, c)]
    elif kind in ("lfloor", "lceil"):
        x0, x1 = 0.3 * w, 0.8 * w
        if kind == "lfloor":
            b.ops.append(("path", [(x0, top), (x0, bottom), (x1, bottom)], [1, 2, 2], lw, c, None))
        else:
            b.ops.append(("path", [(x1, top), (x0, top), (x0, bottom)], [1, 2, 2], lw, c, None))
    if side == "r":
        b = mirror_box(b)
    return b


def mirror_box(b):
    """Reflect a box horizontally inside its own width (right delimiters, RTL layout)."""
    out = Box(b.w, b.a, b.d)
    for op in b.ops:
        out.ops.append(mirror_op(op, b.w))
    for p, x0, y0, x1, y1 in b.hits:
        out.hits.append((p, b.w - x1, y0, b.w - x0, y1))
    return out


def mirror_op(op, W):
    t = op[0]
    if t == "glyph":
        _, x, y, ch, size, font, color, flip = op
        adv = metrics(ch, size, font)[0]
        if ch in MIRROR:
            return ("glyph", W - x - adv, y, MIRROR[ch], size, font, color, flip)
        mirrored_shape = ch in BIG.values() or ch in INTS.values() or ch in "∂√"
        return ("glyph", W - x - adv, y, ch, size, font, color, (not flip) if mirrored_shape else flip)
    if t in ("rule", "rect"):
        return (t, W - op[1] - op[3], op[2]) + op[3:]
    if t == "line":
        _, x0, y0, x1, y1, *rest = op
        return ("line", W - x0, y0, W - x1, y1, *rest)
    if t == "path":
        _, verts, codes, *rest = op
        return ("path", [(W - x, y) for x, y in verts], codes, *rest)
    return op


def fence(inner, lk, rk, ctx):
    pad = 0.08 * ctx.size
    ax = axis(ctx)
    ext = max(inner.a - ax, inner.d + ax, 0.45 * ctx.size) + pad
    top, bottom = ax + ext, ax - ext
    return hbox([delimiter(lk, top, bottom, ctx, "l"), kern(0.04 * ctx.size), inner,
                 kern(0.04 * ctx.size), delimiter(rk, top, bottom, ctx, "r")]) if rk else \
        hbox([delimiter(lk, top, bottom, ctx, "l"), kern(0.06 * ctx.size), inner])


def accent_ops(kind, b, ctx):
    s, c = ctx.size, ctx.accent
    lw = max(0.05 * s, 0.8)
    w = b.w
    x0, x1 = 0.08 * w, 0.92 * w
    xm = w / 2
    under = kind in ("ubrace", "ubar", "udbar", "uvec")
    y = b.a + 0.12 * s if not under else -b.d - 0.12 * s
    ops = []
    if kind in ("bar", "ubar"):
        ops.append(line(x0, y, x1, y, lw, c))
    elif kind in ("dbar", "udbar"):
        sgn = 1 if kind == "dbar" else -1
        ops += [line(x0, y, x1, y, lw, c), line(x0, y + sgn * 0.13 * s, x1, y + sgn * 0.13 * s, lw, c)]
    elif kind in ("vec", "oarrow", "uvec", "larrow"):
        hl = 0.16 * s
        if kind == "larrow":
            ops += [line(x1, y, x0, y, lw, c), line(x0, y, x0 + hl, y + 0.08 * s, lw, c), line(x0, y, x0 + hl, y - 0.08 * s, lw, c)]
        else:
            ops += [line(x0, y, x1, y, lw, c), line(x1, y, x1 - hl, y + 0.08 * s, lw, c), line(x1, y, x1 - hl, y - 0.08 * s, lw, c)]
    elif kind in ("hat", "check"):
        hy = 0.14 * s if kind == "hat" else -0.14 * s
        base = y if kind == "hat" else y + 0.14 * s
        ops.append(("path", [(xm - 0.2 * s, base), (xm, base + hy), (xm + 0.2 * s, base)], [1, 2, 2], lw, c, None))
    elif kind == "tilde":
        ops.append(("path", [(xm - 0.22 * s, y), (xm - 0.1 * s, y + 0.16 * s), (xm + 0.1 * s, y - 0.06 * s), (xm + 0.22 * s, y + 0.1 * s)], [1, 4, 4, 4], lw, c, None))
    elif kind == "breve":
        ops.append(("path", [(xm - 0.18 * s, y + 0.12 * s), (xm - 0.12 * s, y - 0.06 * s), (xm + 0.12 * s, y - 0.06 * s), (xm + 0.18 * s, y + 0.12 * s)], [1, 4, 4, 4], lw, c, None))
    elif kind in ("dot", "ddot", "dddot"):
        k = {"dot": 1, "ddot": 2, "dddot": 3}[kind]
        r = 0.05 * s
        for j in range(k):
            cx = xm + (j - (k - 1) / 2) * 0.17 * s
            ops.append(("rect", cx - r, y, 2 * r, 2 * r, 0, c, c, None, True))
    elif kind in ("obrace", "ubrace"):
        h = 0.14 * s
        sgn = 1 if kind == "obrace" else -1
        verts = [(x0, y), (x0, y + sgn * h * 0.7), (xm - 0.1 * s, y + sgn * h * 0.4), (xm, y + sgn * h * 1.2),
                 (xm + 0.1 * s, y + sgn * h * 0.4), (x1, y + sgn * h * 0.7), (x1, y)]
        ops.append(("path", verts, [1, 4, 4, 4, 4, 4, 4], lw, c, None))
    return ops


# ---------------------------------------------------------------- main recursive layout

def layout(n: Node, ctx: Ctx, path=()) -> Box:
    rule = REGISTRY[n.kind].layout
    b = rule(n, ctx, path) if rule else LAYOUT[n.kind](n, ctx, path)
    b.hits.append((path, 0.0, -b.d, b.w, b.a))
    if ctx.sel == path:
        b.ops.insert(0, ("rect", -0.03 * ctx.size, -b.d - 0.03 * ctx.size, b.w + 0.06 * ctx.size,
                         b.a + b.d + 0.06 * ctx.size, 0, "none", "#cfe5ff", None, False))
    return b


def L(n, ctx, path, i, **kw):
    return layout(n.kids[i], ctx.child(**kw) if kw else ctx, path + (i,))


def lay_num(n, ctx, path):
    t = n.text.translate(ARABIC_DIGITS) if ctx.digits == "arabic" else n.text
    if ctx.rtl:     # numbers keep logical digit order after the whole box is mirrored
        t = t[::-1]
    return text_run(t, ctx, "ar" if ctx.digits == "arabic" else "rm")


def lay_sym(n, ctx, path):
    t, font = n.text, n.attr("font")
    if font in ("cal", "frak", "bb"):
        return glyph(cal_char(t, font), ctx, "rm")
    if font == "bf":
        return text_run(t, ctx, "bfit")
    if t in DISPLAY:
        ch = DISPLAY[t]
        return glyph(ch, ctx, "rm" if ch.isupper() or not ch.isalpha() else "it")
    if not t.isascii():
        return text_run(t, ctx, "ar")
    return text_run(t, ctx, "it")


def lay_hole(n, ctx, path):
    s = ctx.size
    b = Box(0.62 * s, 0.68 * s, 0.04 * s)
    b.ops.append(("rect", 0.06 * s, -0.02 * s, 0.5 * s, 0.68 * s, max(0.03 * s, 0.6), "#7a8a99", "none", (2, 2), False))
    return b


def binop(sym, n, ctx, path, space):
    s = ctx.size
    sp = kern(space * s)
    op = glyph(sym, ctx, "rm")
    return hbox([L(n, ctx, path, 0), sp, op, sp, L(n, ctx, path, 1)])


def wrap_if(n, ctx, path, i, need):
    from .emit_markup import prec
    b = L(n, ctx, path, i)
    if prec(n.kids[i]) < need:
        return fence(b, "(", "(", ctx)
    return b


PREFIX = {"sum", "prod", "coprod", "bigcup", "bigcap", "lim", "limop", "deriv"}


def right_need(child, p):
    """Prefix operators extend to the right, so they may close an additive chain unbracketed."""
    return 10.5 if child.kind in PREFIX and p <= 10 else p + 1


def lay_infix(n, ctx, path):
    from .emit_markup import DPREC
    k = n.kind
    p = DPREC.get(k, 11)
    left = wrap_if(n, ctx, path, 0, p + 1 if p == 4 else p)
    right = wrap_if(n, ctx, path, 1, right_need(n.kids[1], p))
    s = ctx.size
    if k == "mul":
        return hbox([left, kern(0.12 * s), right])
    if k == "sfrac":
        return hbox([left, glyph("/", ctx, "rm"), right])
    sym = BINOPS.get(k) or RELOPS.get(k)
    space = 0.22 if k in BINOPS else 0.28
    op = glyph(sym, ctx, "rm")
    return hbox([left, kern(space * s), op, kern(space * s), right])


def lay_neg(n, ctx, path):
    sym = {"neg": "−", "lnot": "¬", "angle": "∠"}[n.kind]
    return hbox([glyph(sym, ctx, "rm"), kern(0.04 * ctx.size), wrap_if(n, ctx, path, 0, 12)])


def lay_frac(n, ctx, path):
    s = ctx.size
    cs = s if ctx.fdepth == 0 else max(s * 0.8, 9)
    sub = ctx.child(size=cs, fdepth=ctx.fdepth + 1)
    num, den = L(n, sub, path, 0), L(n, sub, path, 1)
    p, gap, th = 0.12 * s, 0.14 * s, max(0.05 * s, 0.7)
    w = max(num.w, den.w) + 2 * p
    ax = axis(ctx)
    yn = ax + th / 2 + gap + num.d
    yd = ax - th / 2 - gap - den.a
    b = Box(w, yn + num.a, -(yd - den.d))
    b.place(num, (w - num.w) / 2, yn)
    b.place(den, (w - den.w) / 2, yd)
    b.ops.append(("rule", 0.0, ax - th / 2, w, th, ctx.color))
    return hbox([kern(0.06 * s), b, kern(0.06 * s)])


def scripts(base, sub, sup, ctx):
    s = ctx.size
    up = max(0.38 * s, base.a - 0.28 * s)
    dn = max(0.18 * s, base.d + 0.1 * s)
    if sup is not None and sub is not None:
        gap = (up - sup.d) - (sub.a - dn)
        if gap < 0.12 * s:
            dn += 0.12 * s - gap
    w = max(sup.w if sup else 0, sub.w if sub else 0)
    b = Box(base.w + w + 0.04 * s, base.a, base.d)
    b.place(base, 0, 0)
    if sup is not None:
        b.place(sup, base.w + 0.04 * s, up)
        b.a = max(b.a, up + sup.a)
    if sub is not None:
        b.place(sub, base.w + 0.02 * s, -dn)
        b.d = max(b.d, dn + sub.d)
    return b


def lay_pow(n, ctx, path):
    small = ctx.child(size=max(ctx.size * SCRIPT, 7))
    base = wrap_if(n, ctx, path, 0, 20)
    k = n.kind
    if k == "pow":
        return scripts(base, None, L(n, small, path, 1), ctx)
    if k == "subs":
        return scripts(base, L(n, small, path, 1), None, ctx)
    return scripts(base, L(n, small, path, 1), L(n, small, path, 2), ctx)


def lay_presc(n, ctx, path):
    s = ctx.size
    small = ctx.child(size=max(s * SCRIPT, 7))
    base = L(n, ctx, path, 0)
    lo, hi = L(n, small, path, 1), L(n, small, path, 2)
    w = max(lo.w, hi.w)
    b = Box(w + 0.04 * s + base.w, max(base.a, 0.38 * s + hi.a), max(base.d, 0.18 * s + lo.d))
    b.place(hi, w - hi.w, max(0.38 * s, base.a - 0.28 * s))
    b.place(lo, w - lo.w, -max(0.18 * s, base.d + 0.1 * s))
    b.place(base, w + 0.04 * s, 0)
    return b


def lay_sqrt(n, ctx, path):
    s = ctx.size
    inner = L(n, ctx, path, 0 if n.kind == "sqrt" else 1)
    th = max(0.05 * s, 0.8)
    c = 0.12 * s
    top, bottom = inner.a + c + th, -inner.d - c
    h = top - bottom
    idx_w = 0.0
    idx = None
    if n.kind == "root":
        idx = L(n, ctx.child(size=max(s * 0.5, 7)), path, 0)
        idx_w = max(idx.w - 0.25 * s, 0)
    x = idx_w
    verts = [(x, bottom + 0.42 * h), (x + 0.1 * s, bottom + 0.5 * h), (x + 0.28 * s, bottom),
             (x + 0.52 * s, top), (x + 0.6 * s + inner.w + 0.08 * s, top)]
    b = Box(x + 0.6 * s + inner.w + 0.12 * s, top + th, -bottom)
    b.ops.append(("path", verts, [1, 2, 2, 2, 2], th, ctx.color, None))
    b.place(inner, x + 0.6 * s, 0)
    if idx is not None:
        b.place(idx, 0, bottom + 0.6 * h + idx.d)
        b.a = max(b.a, bottom + 0.6 * h + idx.d + idx.a)
    return b


def lay_func(n, ctx, path):
    name = FUNC_NAMES.get(n.text, n.text)
    if n.kind == "logb":
        head = scripts(text_run("log", ctx), L(n, ctx.child(size=ctx.size * SCRIPT), path, 0), None, ctx)
        arg = fence(L(n, ctx, path, 1), "(", "(", ctx)
    else:
        head = text_run(name, ctx)
        arg = fence(L(n, ctx, path, 0), "(", "(", ctx)
    return hbox([head, kern(0.08 * ctx.size), arg])


def lay_fact(n, ctx, path):
    return hbox([wrap_if(n, ctx, path, 0, 20), glyph("!", ctx, "rm")])


def lay_delim(n, ctx, path):
    inner = L(n, ctx, path, 0)
    k = n.kind
    if k == "paren":
        sh = n.attr("shape") or "("
        return fence(inner, sh, sh, ctx)
    lk = {"abs": "|", "norm": "||", "floor": "lfloor", "ceil": "lceil"}[k]
    return fence(inner, lk, lk, ctx)


def center_on_axis(b, ctx):
    mid = (b.a - b.d) / 2
    return raise_box(b, axis(ctx) - mid)


def big_glyph(ch, ctx, scale):
    font = "big" if ch in BIG.values() else "rm"
    g = glyph(ch, ctx, font, size=ctx.size * scale)
    return center_on_axis(g, ctx)


def stack(top, mid, bot, ctx):
    s = ctx.size
    w = max(mid.w, top.w if top else 0, bot.w if bot else 0)
    b = Box(w, mid.a, mid.d)
    b.place(mid, (w - mid.w) / 2, 0)
    if top is not None:
        y = mid.a + 0.12 * s + top.d
        b.place(top, (w - top.w) / 2, y)
        b.a = y + top.a
    if bot is not None:
        y = -mid.d - 0.12 * s - bot.a
        b.place(bot, (w - bot.w) / 2, y)
        b.d = -(y - bot.d)
    return b


def lay_bigop(n, ctx, path):
    s = ctx.size
    small = ctx.child(size=max(s * SCRIPT, 7))
    op = big_glyph(BIG[n.kind], ctx, 1.25)
    v, lo = L(n, small, path, 0), L(n, small, path, 1)
    under = hbox([v, kern(0.06 * s), glyph("=", small, "rm"), kern(0.06 * s), lo])
    over = L(n, small, path, 2)
    st = stack(over, op, under, ctx)
    body = wrap_if(n, ctx, path, 3, 11)
    return hbox([st, kern(0.15 * s), body])


def lay_integral(n, ctx, path):
    s = ctx.size
    small = ctx.child(size=max(s * SCRIPT, 7))
    kind = n.attr("kind", "int") if n.kind == "integral" else "int"
    op = big_glyph(INTS[kind], ctx, 1.9)
    ink = metrics(INTS[kind], ctx.size * 1.9, "rm")[4]
    op.w = max(op.w, ink * 0.92)
    if n.kind == "integral":
        lo, hi = L(n, small, path, 0), L(n, small, path, 1)
        w = max(lo.w, hi.w)
        b = Box(op.w + w, op.a + 0.05 * s, op.d)
        b.place(op, 0, 0)
        b.w = op.w + 0.08 * s + w
        b.place(hi, op.w + 0.06 * s, op.a - hi.a * 0.85)
        b.place(lo, op.w - 0.5 * s, -op.d - lo.a * 0.35)
        b.a = max(b.a, op.a + hi.a * 0.3)
        b.d = max(b.d, op.d + lo.a * 0.35 + lo.d)
        body, var = L(n, ctx, path, 2), L(n, ctx, path, 3)
    else:
        b = op
        body, var = L(n, ctx, path, 0), L(n, ctx, path, 1)
    d = glyph("d", ctx, "rm")
    return hbox([b, kern(0.12 * s), body, kern(0.18 * s), d, var])


def lay_lim(n, ctx, path):
    s = ctx.size
    small = ctx.child(size=max(s * SCRIPT, 7))
    name = "lim" if n.kind == "lim" else n.text
    head = text_run(name, ctx)
    under = hbox([L(n, small, path, 0), kern(0.05 * s), glyph("→", small, "rm"), kern(0.05 * s), L(n, small, path, 1)])
    return hbox([stack(None, head, under, ctx), kern(0.15 * s), wrap_if(n, ctx, path, 2, 11)])


def lay_deriv(n, ctx, path):
    dch = "∂" if n.attr("partial") else "d"
    font = "it" if n.attr("partial") else "rm"
    num = Node("text", dch)
    fake = Node("frac", "", (num, Node("text", dch)))
    s = ctx.size
    top = glyph(dch, ctx, font)
    bot = hbox([glyph(dch, ctx, font), L(n, ctx, path, 1)])
    p, gap, th = 0.1 * s, 0.12 * s, max(0.05 * s, 0.7)
    w = max(top.w, bot.w) + 2 * p
    ax = axis(ctx)
    b = Box(w, ax + th / 2 + gap + top.d + top.a, bot.a + gap + th / 2 - ax + bot.d)
    b.place(top, (w - top.w) / 2, ax + th / 2 + gap + top.d)
    b.place(bot, (w - bot.w) / 2, ax - th / 2 - gap - bot.a)
    b.ops.append(("rule", 0.0, ax - th / 2, w, th, ctx.color))
    return hbox([b, kern(0.1 * s), wrap_if(n, ctx, path, 0, 11)])


def lay_quant(n, ctx, path):
    q = {"forall": "∀", "exists": "∃"}[n.kind]
    s = ctx.size
    return hbox([glyph(q, ctx, "rm"), L(n, ctx, path, 0), kern(0.2 * s), glyph("∈", ctx, "rm"), kern(0.2 * s),
                 L(n, ctx, path, 1), kern(0.1 * s), glyph(":", ctx, "rm"), kern(0.2 * s), L(n, ctx, path, 2)])


def lay_mapsto(n, ctx, path):
    s = ctx.size
    return hbox([L(n, ctx, path, 0), kern(0.25 * s), glyph("↦", ctx, "rm"), kern(0.25 * s), L(n, ctx, path, 1)])


def grid(cells, rows, cols, ctx, colsep=0.8, rowsep=0.35, align="c"):
    s = ctx.size
    widths = [max(cells[r * cols + c].w for r in range(rows)) for c in range(cols)]
    asc = [max(cells[r * cols + c].a for c in range(cols)) for r in range(rows)]
    des = [max(cells[r * cols + c].d for c in range(cols)) for r in range(rows)]
    total_h = sum(asc) + sum(des) + rowsep * s * (rows - 1)
    b = Box(sum(widths) + colsep * s * (cols - 1), 0, 0)
    y = total_h / 2 + axis(ctx)
    col_x = []
    x = 0
    for c in range(cols):
        col_x.append(x)
        x += widths[c] + colsep * s
    for r in range(rows):
        y -= asc[r]
        for c in range(cols):
            cell = cells[r * cols + c]
            dx = (widths[c] - cell.w) / 2 if align == "c" else 0
            b.place(cell, col_x[c] + dx, y)
        y -= des[r] + rowsep * s
    b.a, b.d = total_h / 2 + axis(ctx), total_h / 2 - axis(ctx)
    return b, col_x, widths


def lay_matrix(n, ctx, path):
    r, c = n.attr("rows"), n.attr("cols")
    cells = [layout(k, ctx, path + (i,)) for i, k in enumerate(n.kids)]
    g, col_x, widths = grid(cells, r, c, ctx)
    aug = n.attr("aug")
    if aug is not None:
        xs = col_x[aug] - 0.4 * ctx.size
        g.ops.append(line(xs, g.a, xs, -g.d, max(0.04 * ctx.size, 0.7), ctx.color))
    delim = {"p": "(", "b": "[", "v": "|", "V": "||", "B": "{", "": None}[n.attr("delim", "p") if aug is None else "p"]
    if delim is None:
        return g
    return fence(hbox([kern(0.06 * ctx.size), g, kern(0.06 * ctx.size)]), delim, delim, ctx)


def lay_tensor(n, ctx, path):
    shape = n.attr("shape")
    if len(shape) == 2:
        return lay_matrix(Node("matrix", "", n.kids, (("cols", shape[1]), ("delim", "b"), ("rows", shape[0]))), ctx, path)
    k, r, c = shape[0], shape[1], int(len(n.kids) / shape[0] / shape[1])
    slices = []
    for j in range(k):
        kids = n.kids[j * r * c:(j + 1) * r * c]
        cells = [layout(x, ctx.child(size=ctx.size * 0.85), path + (j * r * c + i,)) for i, x in enumerate(kids)]
        g, _, _ = grid(cells, r, c, ctx.child(size=ctx.size * 0.85), 0.6, 0.3)
        slices.append(fence(g, "[", "[", ctx.child(size=ctx.size * 0.85)))
    return fence(hbox(slices, gap=0.25 * ctx.size), "[", "[", ctx)


def lay_cases(n, ctx, path):
    s = ctx.size
    rows = []
    lefts, rights = [], []
    for i, k in enumerate(n.kids):
        if k.kind in RELOPS:     # align on the relation symbol
            lb = layout(k.kids[0], ctx, path + (i, 0))
            rb = hbox([kern(0.28 * s), glyph(RELOPS[k.kind], ctx, "rm"), kern(0.28 * s), layout(k.kids[1], ctx, path + (i, 1))])
        else:
            lb, rb = layout(k, ctx, path + (i,)), Box()
        lefts.append(lb); rights.append(rb)
    lw = max(b.w for b in lefts)
    for lb, rb in zip(lefts, rights):
        rows.append(hbox([kern(lw - lb.w), lb, rb]))
    g, _, _ = grid(rows, len(rows), 1, ctx, align="l")
    return fence(hbox([g, kern(0.1 * s)]), "{", None, ctx)


def lay_accent(n, ctx, path):
    base = L(n, ctx, path, 0)
    k = n.attr("kind")
    ops = accent_ops(k, base, ctx)
    s = ctx.size
    b = Box(base.w, base.a, base.d, list(base.ops), list(base.hits))
    b.ops += ops
    if k in ("ubrace", "ubar", "udbar", "uvec"):
        b.d = base.d + (0.4 if k == "ubrace" else 0.32) * s
    else:
        b.a = base.a + (0.42 if k in ("obrace", "dbar") else 0.3) * s
    return b


def lay_strike(n, ctx, path):
    base = L(n, ctx, path, 0)
    s = ctx.size
    f = {"S": 0.55, "M": 1.0, "L": 1.45}[n.attr("len", "M")]
    d = n.attr("dir")
    cx, cy = base.w / 2, (base.a - base.d) / 2
    hw, hh = base.w / 2 * f, (base.a + base.d) / 2 * f
    seg = {"v": (cx, cy - hh, cx, cy + hh), "h": (cx - hw, cy, cx + hw, cy),
           "r": (cx - hw, cy - hh, cx + hw, cy + hh), "f": (cx - hw, cy + hh, cx + hw, cy - hh)}[d]
    color = n.attr("color", "#c0392b")
    b = Box(base.w, base.a, base.d, list(base.ops), list(base.hits))
    b.ops.append(line(*seg, max(0.06 * s, 0.9), color))
    x0, y0, x1, y1 = seg
    over = max(-min(x0, x1), max(x0, x1) - base.w, 0)
    b.a, b.d = max(b.a, y0, y1), max(b.d, -y0, -y1)
    if over > 0:
        out = Box(base.w + 2 * over, b.a, b.d)
        out.place(b, over, 0)
        return out
    return b


def polygon_slots(cx, cy, r, n, rot=0.0):
    """Centres of n satellites on a regular polygon, first vertex at the top, clockwise."""
    return [(cx + r * math.cos(math.pi / 2 + rot - 2 * math.pi * k / n),
             cy + r * math.sin(math.pi / 2 + rot - 2 * math.pi * k / n)) for k in range(n)]


def polygon_radius(R0, rho, n, gap):
    """Smallest radius that keeps satellites clear of the base and of each other."""
    return max(R0 + rho + gap, (rho + gap / 2) / math.sin(math.pi / n))


def lay_polygon(n, ctx, path):
    s = ctx.size
    nv = n.attr("n")
    base = L(n, ctx, path, 0)
    sat_ctx = ctx.child(size=max(s * n.attr("scale", 0.62), 6))
    sats = [layout(k, sat_ctx, path + (i + 1,)) for i, k in enumerate(n.kids[1:])]
    R0 = 0.5 * math.hypot(base.w, base.a + base.d)
    rho = max([0.5 * math.hypot(b.w, b.a + b.d) for b in sats] + [0.15 * s])
    gap = 0.12 * s
    r = polygon_radius(R0, rho, nv, gap)
    cx, cy = base.w / 2, (base.a - base.d) / 2
    centres = polygon_slots(cx, cy, r, nv, n.attr("rot", 0.0))
    out = Box()
    pieces = [(base, 0.0, 0.0)]
    for (x, y), sb in zip(centres, sats):
        pieces.append((sb, x - sb.w / 2, y - (sb.a - sb.d) / 2))
    xmin = min(dx for b, dx, dy in pieces)
    xmax = max(dx + b.w for b, dx, dy in pieces)
    if n.attr("guide", True):
        vs = [(x - xmin, y) for x, y in centres] + [(centres[0][0] - xmin, centres[0][1])]
        out.ops.append(("path", vs, [1] + [2] * nv, max(0.025 * s, 0.5), "#9fb3b5", (3, 3)))
    for b, dx, dy in pieces:
        out.place(b, dx - xmin, dy)
        out.a = max(out.a, dy + b.a)
        out.d = max(out.d, b.d - dy)
    out.w = xmax - xmin
    return out


def lay_style(n, ctx, path):
    sub = ctx.child(color=n.attr("color", ctx.color), size=ctx.size * n.attr("scale", 1.0))
    return L(n, sub, path, 0)


def lay_glyph(n, ctx, path):
    g = glyph_store.get(n.text)
    rows, cols = len(g["grid"]), len(g["grid"][0])
    s = ctx.size
    px = 0.72 * s / max(rows - g.get("below", 0), 1)
    below = g.get("below", 0)
    b = Box(cols * px + 0.1 * s, (rows - below) * px, below * px)
    for x, y, w, h in glyph_store.cover(g["grid"]):
        yy = (rows - below - y - h) * px
        b.ops.append(("rect", 0.05 * s + x * px, yy, w * px, h * px, 0, ctx.color, ctx.color, None, False))
    return b


def lay_text(n, ctx, path):
    if not n.text:
        return Box(0.2 * ctx.size, 0.1 * ctx.size, 0)
    return text_run(n.text, ctx, "rm")


def lay_const(n, ctx, path):
    ch = CONSTS[n.text]
    return glyph(ch, ctx, "it" if n.text == "pi" else "rm")


def lay_numset(n, ctx, path):
    return glyph(NUMSETS[n.text], ctx, "rm")


def lay_pm_tuple(n, ctx, path):
    return lay_infix(n, ctx, path)


LAYOUT = {"num": lay_num, "sym": lay_sym, "hole": lay_hole, "const": lay_const, "numset": lay_numset,
          "text": lay_text, "neg": lay_neg, "lnot": lay_neg, "angle": lay_neg, "frac": lay_frac,
          "pow": lay_pow, "subs": lay_pow, "subsup": lay_pow, "presc": lay_presc, "sqrt": lay_sqrt,
          "root": lay_sqrt, "func": lay_func, "logb": lay_func, "fact": lay_fact, "integral": lay_integral,
          "intindef": lay_integral, "lim": lay_lim, "limop": lay_lim, "deriv": lay_deriv,
          "forall": lay_quant, "exists": lay_quant, "mapsto": lay_mapsto, "matrix": lay_matrix,
          "tensor": lay_tensor, "cases": lay_cases, "accent": lay_accent, "strike": lay_strike,
          "polygon": lay_polygon, "style": lay_style, "glyph": lay_glyph}
for _k in list(BINOPS) + list(RELOPS) + ["mul", "sfrac"]:
    if _k != "mapsto":
        LAYOUT[_k] = lay_infix
for _k in ["paren", "abs", "norm", "floor", "ceil"]:
    LAYOUT[_k] = lay_delim
for _k in BIG:
    LAYOUT[_k] = lay_bigop


def render_tree(root: Node, size=24.0, rtl=False, digits="western", sel=None, color="#1b1b1b"):
    ctx = Ctx(size=size, rtl=rtl, digits=digits, sel=sel, color=color)
    b = layout(root, ctx)
    if rtl:
        b = mirror_box(b)
    return b


def hit_test(box: Box, x: float, y: float):
    """Deepest registered region containing the point (children were registered first)."""
    best = None
    for p, x0, y0, x1, y1 in box.hits:
        if x0 <= x <= x1 and y0 <= y <= y1:
            if best is None or len(p) > len(best):
                best = p
    return best
