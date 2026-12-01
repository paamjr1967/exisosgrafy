"""Custom pixel-matrix glyphs: storage, run decomposition and rectangle cover."""
from itertools import pairwise

STORE = {}


def define(gid, grid, below=0, bind=None):
    rows = tuple(tuple(int(v) for v in r) for r in grid)
    if not rows or any(len(r) != len(rows[0]) for r in rows):
        raise ValueError("Glyph grid must be a non-empty rectangle")
    if any(v not in (0, 1) for r in rows for v in r):
        raise ValueError("Glyph pixels must be 0 or 1")
    STORE[gid] = {"grid": rows, "below": below, "bind": bind}
    return STORE[gid]


def get(gid):
    return STORE[gid]


def from_strings(lines):
    return [[1 if ch in "#X1" else 0 for ch in ln] for ln in lines]


def horizontal_runs(grid):
    out = []
    for y, row in enumerate(grid):
        edges = [x for x, (a, b) in enumerate(pairwise((0, *row, 0))) if a != b]
        out += [(a, y, b - a, 1) for a, b in zip(edges[::2], edges[1::2])]
    return out


def vertical_runs(grid):
    t = [list(col) for col in zip(*grid)]
    return [(y, x, h, w) for x, y, w, h in horizontal_runs(t)]


def greedy_rectangles(grid):
    """Merge horizontal runs that repeat on consecutive rows into taller rectangles."""
    open_rects, done = {}, []
    for y, row in enumerate(grid):
        runs = {(x, w) for x, yy, w, h in horizontal_runs([row])}
        nxt = {}
        for key, (x, y0, w, h) in open_rects.items():
            if key in runs:
                nxt[key] = (x, y0, w, h + 1)
            else:
                done.append((x, y0, w, h))
        for x, w in runs:
            if (x, w) not in nxt:
                nxt[(x, w)] = (x, y, w, 1)
        open_rects = nxt
    return done + list(open_rects.values())


def cover(grid):
    """Pick the smallest of three exact covers; all draw identical pixels."""
    options = [horizontal_runs(grid), vertical_runs(grid), greedy_rectangles(grid)]
    return min(options, key=len)


def to_svg_path(grid, px=1.0):
    rows = len(grid)
    parts = [f"M{x * px:g},{y * px:g}h{w * px:g}v{h * px:g}h{-w * px:g}z" for x, y, w, h in cover(grid)]
    return f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {len(grid[0]) * px:g} {rows * px:g}'><path d='{''.join(parts)}'/></svg>"


def pixels(rects, shape):
    """Rasterize a rectangle list back to a set of filled cells (used by tests)."""
    cells = set()
    for x, y, w, h in rects:
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                cells.add((xx, yy))
    return cells
