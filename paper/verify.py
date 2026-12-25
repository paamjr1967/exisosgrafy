"""Full verification run reported in the article (Table 8, Fig. 9). Writes paper/results.json."""
import ast, json, math, random, statistics, sys, time, platform
import xml.etree.ElementTree as ET
ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from exg import *
from exg.emit_py import PyEmitter
from exg.emit_markup import omml_document
from exg.layout import render_tree, polygon_radius, polygon_slots, mirror_box, hit_test
from exg import glyphs, chem
from exg.symbols import build_catalogue
from exg.layout import has_glyph

SEED = 20261130
R = random.Random(SEED)
VARS = ["x", "y", "z", "a", "b", "t"]
FUN = ["sin", "cos", "exp", "log", "atan", "tanh"]


def leaf():
    r = R.random()
    if r < 0.4:
        return N("num", text=str(R.choice([1, 2, 3, 5, 7, 10])) if R.random() < 0.8 else f"{R.randint(1, 9)}.{R.randint(0, 9)}")
    if r < 0.9:
        return N("sym", text=R.choice(VARS))
    return N("const", text=R.choice(["pi", "e"]))


def scalar(depth):
    if depth == 0 or R.random() < 0.12:
        return leaf()
    k = R.choice(["add", "sub", "mul", "dot", "frac", "sfrac", "pow", "neg", "sqrt", "root", "func", "abs", "paren", "subs"])
    d = depth - 1
    if k in ("add", "sub", "mul", "dot", "frac", "sfrac"):
        return N(k, scalar(d), scalar(d))
    if k == "pow":
        return N("pow", scalar(d), N("num", text=str(R.choice([2, 3]))) if R.random() < 0.6 else scalar(min(d, 1)))
    if k == "root":
        return N("root", N("num", text=str(R.choice([3, 4]))), scalar(d))
    if k == "func":
        return N("func", scalar(d), text=R.choice(FUN))
    if k == "subs":
        return N("subs", N("sym", text=R.choice(VARS)), N("num", text=str(R.randint(1, 3))))
    return N(k, scalar(d))


def sized(n):
    """Random binary tree with exactly n nodes (n odd) from arithmetic templates."""
    if n <= 1:
        return leaf()
    if n == 2:
        return N(R.choice(["neg", "sqrt", "abs"]), leaf())
    left = R.randrange(1, n - 1, 2) if (n - 1) % 2 == 0 else R.randrange(1, n - 1)
    return N(R.choice(["add", "sub", "mul", "frac", "dot"]), sized(left), sized(n - 1 - left))


def full_parens(n):
    """Reference emitter: every operation bracketed (the v0.1 strategy)."""
    k = n.kind
    if k in ("num",):
        return n.text
    if k == "sym":
        return n.text
    if k == "const":
        return {"pi": "math.pi", "e": "math.e"}[n.text]
    ops = {"add": "+", "sub": "-", "mul": "*", "dot": "*", "frac": "/", "sfrac": "/", "pow": "**"}
    if k in ops:
        return f"({full_parens(n.kids[0])} {ops[k]} {full_parens(n.kids[1])})"
    if k == "neg":
        return f"(-{full_parens(n.kids[0])})"
    if k == "sqrt":
        return f"math.sqrt({full_parens(n.kids[0])})"
    if k == "root":
        m, x = n.kids[0].text, full_parens(n.kids[1])
        if int(m) % 2 == 1:        # odd integer index: the real root, as the emitter writes it
            return f"math.copysign(abs({x}) ** (1 / {m}), {x})"
        return f"({x} ** (1 / {m}))"
    if k == "func":
        return f"math.{n.text}({full_parens(n.kids[0])})"
    if k == "abs":
        return f"abs({full_parens(n.kids[0])})"
    if k == "paren":
        return full_parens(n.kids[0])
    if k == "subs":
        return f"{n.kids[0].text}_{n.kids[1].text}"
    raise ValueError(k)


def evaluate(n, env):
    """Independent tree interpreter used as numeric oracle."""
    k, c = n.kind, n.kids
    E = lambda i: evaluate(c[i], env)
    if k == "num": return float(n.text)
    if k == "sym": return env[n.text]
    if k == "const": return {"pi": math.pi, "e": math.e}[n.text]
    if k == "add": return E(0) + E(1)
    if k == "sub": return E(0) - E(1)
    if k in ("mul", "dot"): return E(0) * E(1)
    if k in ("frac", "sfrac"): return E(0) / E(1)
    if k == "pow": return E(0) ** E(1)
    if k == "neg": return -E(0)
    if k == "sqrt": return math.sqrt(E(0))
    if k == "root": return E(1) ** (1 / E(0))
    if k == "func": return getattr(math, n.text)(E(0))
    if k == "abs": return abs(E(0))
    if k == "paren": return E(0)
    if k == "subs": return env[f"{c[0].text}_{c[1].text}"]
    raise ValueError(k)


def broad(depth):
    """Generator over the full template catalogue for markup round trips."""
    if depth == 0 or R.random() < 0.2:
        return leaf() if R.random() < 0.9 else N("sym", text=R.choice(["alpha", "theta", "omega", "Gamma"]))
    d = depth - 1
    k = R.choice(["scalar", "integral", "sum", "prod", "bigcup", "lim", "deriv", "matrix", "cases", "accent",
                  "strike", "polygon", "style", "presc", "subsup", "rel", "logic", "delim", "logb", "fact",
                  "forall", "mapsto", "cfrac", "numset", "font", "pm"])
    v = N("sym", text=R.choice(["k", "i", "j", "n"]))
    if k == "scalar": return scalar(min(d, 3))
    if k == "integral": return N("integral", broad(0), broad(0), broad(d), N("sym", text="x"), kind=R.choice(["int", "iint", "oint", "iiint"]))
    if k in ("sum", "prod", "bigcup"): return N(k, v, broad(0), broad(0), broad(d))
    if k == "lim": return N("lim", N("sym", text="x"), broad(0), broad(d))
    if k == "deriv": return N("deriv", broad(d), N("sym", text="t"), partial=True) if R.random() < 0.5 else N("deriv", broad(d), N("sym", text="t"))
    if k == "matrix":
        r, cc = R.randint(1, 3), R.randint(1, 3)
        attrs = dict(rows=r, cols=cc)
        if cc > 1 and R.random() < 0.3:
            attrs["aug"] = cc - 1
        else:
            attrs["delim"] = R.choice(["p", "b", "v", "V", "B"])
        return N("matrix", *[broad(min(d, 1)) for _ in range(r * cc)], **attrs)
    if k == "cases": return N("cases", *[N("eq", broad(min(d, 1)), broad(0)) for _ in range(R.randint(2, 3))])
    if k == "accent": return N("accent", broad(min(d, 1)), kind=R.choice(["vec", "bar", "dbar", "hat", "tilde", "dot", "ddot", "obrace", "ubrace", "ubar", "udbar", "oarrow"]))
    if k == "strike": return N("strike", broad(min(d, 1)), dir=R.choice("vhrf"), len=R.choice("SML"))
    if k == "polygon":
        nv = R.randint(3, 7)
        return N("polygon", broad(min(d, 1)), *[broad(0) for _ in range(nv)], n=nv, rot=0)
    if k == "style": return N("style", broad(d), color=R.choice(["red", "blue", "teal"]))
    if k == "presc": return N("presc", N("sym", text="C"), N("num", text="6"), N("num", text="14"))
    if k == "subsup": return N("subsup", N("sym", text="T"), N("sym", text="i"), N("sym", text="j"))
    if k == "rel": return N(R.choice(["eq", "ne", "le", "ge", "approx", "equiv", "propto", "in", "subseteq", "perp"]), broad(min(d, 2)), broad(min(d, 2)))
    if k == "logic": return N(R.choice(["land", "lor", "implies", "iff", "union", "inter", "setminus"]), broad(min(d, 2)), broad(min(d, 2)))
    if k == "delim":
        kk = R.choice(["paren", "abs", "norm", "floor", "ceil"])
        if kk == "paren" and R.random() < 0.5:
            return N("paren", broad(d), shape=R.choice(["[", "{"]))
        return N(kk, broad(d))
    if k == "logb": return N("logb", N("num", text="2"), broad(d))
    if k == "fact": return N("fact", N("sym", text="n"))
    if k == "forall": return N(R.choice(["forall", "exists"]), N("sym", text="x"), N("numset", text="R"), N("ge", broad(min(d, 1)), N("num", text="0")))
    if k == "mapsto": return N("mapsto", N("sym", text="x"), broad(d))
    if k == "cfrac": return N("frac", N("num", text="1"), N("add", N("num", text="1"), broad(min(d, 1))), style="c")
    if k == "numset": return N("numset", text=R.choice("NZQRC"))
    if k == "font": return N("sym", text=R.choice("LFHR"), font=R.choice(["cal", "frak", "bf"]))
    if k == "pm": return N(R.choice(["pm", "mp"]), broad(min(d, 2)), broad(min(d, 2)))


_T0=time.time()
def log(msg):
    print(f'[{time.time()-_T0:7.1f}s] {msg}', file=sys.stderr, flush=True)


def main():
    out = {"python": platform.python_version(), "platform": platform.system(), "seed": SEED}
    import numpy as np, scipy, sympy, mpmath
    import semantic_gen as G, targets as T, edge_cases as EC, kinds as K
    out["versions"] = dict(numpy=np.__version__, scipy=scipy.__version__, sympy=sympy.__version__, mpmath=mpmath.__version__)
    log('1. syntax-level')
    # 1. syntax-level checks kept from v1.0 (structure of the emitted code against full parenthesisation)
    n_trees, struct_ok, rt_ok, xml_ok = 2000, 0, 0, 0
    min_len, full_len, sizes = [], [], []
    for _ in range(n_trees):
        t = scalar(R.randint(2, 7))
        sizes.append(t.size())
        src, _, _ = to_python(t)
        ref = full_parens(t)
        min_len.append(len(src)); full_len.append(len(ref))
        struct_ok += ast.dump(ast.parse(src, mode="eval")) == ast.dump(ast.parse(ref, mode="eval"))
        rt_ok += parse_latex(to_latex(t)) == t
        try:
            ET.fromstring(to_mathml(t)); ET.fromstring(omml_document(t)); xml_ok += 1
        except ET.ParseError:
            pass
    out["syntax"] = dict(trees=n_trees, mean_nodes=round(statistics.mean(sizes), 2), max_nodes=max(sizes),
                         ast_equal=struct_ok, latex_roundtrip=rt_ok, xml_wellformed=xml_ok,
                         chars_minimal=sum(min_len), chars_full=sum(full_len))
    log('2. execution against')
    # 2. execution against the independent oracle: scalar trees over the full scalar catalogue
    G.reseed(SEED)
    scal = [(G.rich_top(), G.scalar_env()) for _ in range(800)]
    tal, bad = T.tally(scal)
    out["oracle_scalar"] = dict(trees=len(scal), mismatches=len(bad),
                                **{d: dict(tal[d]) for d in tal})
    log('3. non-scalar')
    # 3. non-scalar trees with declared shapes
    arrs = [(G.array_top(), G.array_env()) for _ in range(800)]
    taa, bada = T.tally(arrs, shapes=G.SHAPES)
    out["oracle_array"] = dict(trees=len(arrs), mismatches=len(bada), **{d: dict(taa[d]) for d in taa})
    log('4. edge cases')
    # 4. edge cases (rows: id, title, observed per target, ok)
    rows = EC.run_all()
    out["edge_cases"] = dict(total=len(rows), as_documented=sum(r["ok"] for r in rows),
                             rows=[dict(id=r["id"], title=r["title"], ok=r["ok"], observed=r["observed"]) for r in rows])
    log('5. all registered')
    # 5. all registered kinds: layout, LaTeX fixed point and recovery, XML, other markup, export
    K.reseed()
    per_kind, canon = {}, {"elem", "csub", "cgroup", "cterm"}
    for kind in sorted(REGISTRY):
        c = dict(trees=0, layout=0, latex_fixed=0, tree_recovered=0, xml=0, markup=0, export_ok=0, export_edit_error=0)
        for _ in range(40):
            t = K.make(kind, 3)
            c["trees"] += 1
            if kind != "hole":
                render_tree(t)
            c["layout"] += 1
            back = parse_latex(to_latex(t))
            c["latex_fixed"] += to_latex(back) == to_latex(t)
            c["tree_recovered"] += back == t
            ET.fromstring(to_mathml(t)); ET.fromstring(omml_document(t)); c["xml"] += 1
            to_typst(t); to_unicodemath(t); to_speech(t); c["markup"] += 1
            for d in ("math", "numpy", "sympy"):
                try:
                    to_python(t, d, strict=False, bindings={"g1": "g"}); c["export_ok"] += 1
                except EditError:
                    c["export_edit_error"] += 1
        per_kind[kind] = c
    out["kinds"] = dict(count=len(per_kind), all_layout=all(v["layout"] == v["trees"] for v in per_kind.values()),
                        all_latex_fixed=all(v["latex_fixed"] == v["trees"] for v in per_kind.values()),
                        tree_recovered_except=sorted(k for k, v in per_kind.items() if v["tree_recovered"] != v["trees"]),
                        all_xml=all(v["xml"] == v["trees"] for v in per_kind.values()),
                        trees_total=sum(v["trees"] for v in per_kind.values()))
    log('6. RTL')
    # 6. RTL mirroring is an involution: full comparison of boxes (size, drawing operations, hit regions)
    K.reseed(77)
    inv_ok, inv_n = 0, 3000
    for _ in range(inv_n):
        t = K.mixed(3)
        if t.kind == "hole":
            inv_n -= 1
            continue
        b = render_tree(t)
        inv_ok += K.boxes_close(mirror_box(mirror_box(b)), b)
    out["rtl_involution"] = dict(trees=inv_n, involutive=inv_ok)
    log('7. editor')
    log("6b. LaTeX into SymPy: parse_latex against the exporter")
    try:
        import compare_parse_latex as CP
        out["parse_latex_comparison"] = CP.study(400, SEED)
    except ImportError as ex:           # antlr4 runtime missing
        out["parse_latex_comparison"] = {"skipped": str(ex)}
    # 7. editor behaviour
    ed = Editor()
    ed.apply("sqrt"); ed.apply("frac"); ed.apply("add"); ed.apply("pow")
    ed.put(N("sym", text="x")); ed.put(N("num", text="2")); ed.put(N("num", text="1")); ed.put(N("num", text="2"))
    editor_ok = to_python(ed.root)[0] == "math.sqrt((x ** 2 + 1) / 2)"
    ed.undo(); undo_ok = get(ed.root, (0, 1)).kind == "hole"
    ed.redo(); redo_ok = to_python(ed.root)[0] == "math.sqrt((x ** 2 + 1) / 2)"
    rejected = 0
    for bad in ["class", "lambda", "math", "np", "sp"]:
        try:
            Editor().put(N("sym", text=bad))
        except EditError:
            rejected += 1
    box = render_tree(ed.root)
    exp_box = [h for h in box.hits if h[0] == (0, 0, 0, 1)][0]
    cx, cy = (exp_box[1] + exp_box[3]) / 2, (exp_box[2] + exp_box[4]) / 2
    out["editor"] = dict(build=editor_ok, undo=undo_ok, redo=redo_ok, rejected=f"{rejected}/5",
                         hit_exponent=hit_test(box, cx, cy) == (0, 0, 0, 1))
    log('5. polygon')
    # 5. polygon placement: clearance for n = 3..12
    worst = math.inf
    checks = 0
    for nv in range(3, 13):
        for _ in range(50):
            R0, rho, gap = R.uniform(5, 30), R.uniform(3, 15), R.uniform(1, 4)
            r = polygon_radius(R0, rho, nv, gap)
            pts = polygon_slots(0, 0, r, nv, R.uniform(0, 1))
            for i in range(nv):
                worst = min(worst, math.hypot(*pts[i]) - (R0 + rho + gap))
                j = (i + 1) % nv
                worst = min(worst, math.dist(pts[i], pts[j]) - (2 * rho + gap))
                checks += 2
    out["polygon"] = dict(cases=500, checks=checks, min_clearance=round(worst, 9))
    # recursion depth 3 renders
    sat = lambda c: N("sym", text=c)
    inner = N("polygon", sat("b"), sat("p"), sat("q"), sat("r"), n=3, rot=0)
    mid = N("polygon", sat("a"), inner, sat("c"), sat("d"), sat("e"), n=4, rot=0)
    deep = N("polygon", N("sym", text="X"), mid, sat("f"), sat("g"), sat("h"), sat("i"), sat("j"), n=6, rot=0)
    render_tree(deep)
    out["polygon"]["recursive_depth"] = deep.depth() - 1
    log('6. pixel')
    # 6. pixel covers
    exact = 0
    red_h, red_best = [], []
    for _ in range(1000):
        rows, cols = R.randint(3, 16), R.randint(3, 16)
        g = [[1 if R.random() < 0.45 else 0 for _ in range(cols)] for _ in range(rows)]
        if not any(map(any, g)):
            continue
        target = {(x, y) for y, r_ in enumerate(g) for x, v in enumerate(r_) if v}
        H, V, G = glyphs.horizontal_runs(g), glyphs.vertical_runs(g), glyphs.greedy_rectangles(g)
        if glyphs.pixels(H, 0) == glyphs.pixels(V, 0) == glyphs.pixels(G, 0) == target:
            exact += 1
        red_h.append(len(H) / len(target)); red_best.append(len(glyphs.cover(g)) / len(target))
    out["pixels"] = dict(grids=1000, exact=exact, rect_per_pixel_h=round(statistics.mean(red_h), 3),
                         rect_per_pixel_best=round(statistics.mean(red_best), 3))
    log('7. chemistry')
    # 7. chemistry
    reactions = {"Fe + O2 -> Fe2O3": [4, 3, 2], "CH4 + O2 -> CO2 + H2O": [1, 2, 1, 2],
                 "C3H8 + O2 -> CO2 + H2O": [1, 5, 3, 4], "Al + O2 -> Al2O3": [4, 3, 2],
                 "KMnO4 + HCl -> KCl + MnCl2 + H2O + Cl2": [2, 16, 2, 2, 8, 5],
                 "Cu + HNO3 -> Cu(NO3)2 + NO + H2O": [3, 8, 3, 2, 4],
                 "Ca(OH)2 + H3PO4 -> Ca3(PO4)2 + H2O": [3, 2, 1, 6],
                 "MnO4^- + Fe^2+ + H^+ -> Mn^2+ + Fe^3+ + H2O": [1, 5, 8, 1, 5, 4]}
    chem_ok = sum(chem.balance(chem.parse_reaction(s))[0] == v for s, v in reactions.items())
    cells = {chem.position(z)[:2] for z in range(1, 119)}
    out["chemistry"] = dict(reactions=len(reactions), balanced=chem_ok, elements=len(chem.SYMBOLS), unique_cells=len(cells))
    log('8. catalogue')
    # 8. catalogue
    cat = build_catalogue(lambda ch: has_glyph(ch, "rm") or has_glyph(ch, "dvs"))
    out["catalogue"] = {k: len(v) for k, v in cat.items()}
    out["registered_kinds"] = len(REGISTRY)
    out["catalogue_total"] = sum(out["catalogue"].values())
    log('10. timing')
    # 10. timing
    timings = []
    for target in (11, 51, 101, 201, 401, 801):
        samples = [sized(target) for _ in range(15)]
        lay, py, tex = [], [], []
        for t in samples:
            t0 = time.perf_counter(); render_tree(t); t1 = time.perf_counter()
            to_python(t); t2 = time.perf_counter(); to_latex(t); t3 = time.perf_counter()
            lay.append((t1 - t0) * 1e3); py.append((t2 - t1) * 1e3); tex.append((t3 - t2) * 1e3)
        timings.append(dict(nodes=round(statistics.mean(s.size() for s in samples), 1),
                            layout_ms=round(statistics.median(lay), 3), python_ms=round(statistics.median(py), 4),
                            latex_ms=round(statistics.median(tex), 4)))
    out["timing"] = timings
    print(json.dumps(out, indent=1, ensure_ascii=False, default=str))
    json.dump(out, open(__import__("pathlib").Path(__file__).with_name("results.json"), "w"), indent=1, ensure_ascii=False, default=str)


if __name__ == "__main__":
    main()
