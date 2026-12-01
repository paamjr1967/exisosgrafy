"""Exisosgrafy core: immutable expression tree, node registry, paths and edit history."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, Tuple, Any, Optional
import keyword

Path = Tuple[int, ...]


class EditError(ValueError):
    pass


@dataclass(frozen=True)
class Node:
    kind: str
    text: str = ""
    kids: Tuple["Node", ...] = ()
    attrs: Tuple[Tuple[str, Any], ...] = ()

    def attr(self, key, default=None):
        for k, v in self.attrs:
            if k == key:
                return v
        return default

    def with_attrs(self, **kw):
        d = dict(self.attrs)
        d.update(kw)
        return Node(self.kind, self.text, self.kids, tuple(sorted(d.items())))

    def size(self):
        return 1 + sum(k.size() for k in self.kids)

    def depth(self):
        return 1 + max((k.depth() for k in self.kids), default=0)


def N(_kind, *kids, text="", **attrs):
    """Compact constructor used by tests, parsers and palette commands."""
    return Node(_kind, text, tuple(kids), tuple(sorted(attrs.items())))


HOLE = Node("hole")


@dataclass
class NodeSpec:
    kind: str
    slots: Tuple[str, ...]
    category: str
    label: str
    semantic: bool = True          # False: presentational only, Python needs a binding
    variadic: bool = False
    emit: Dict[str, Callable] = field(default_factory=dict)
    layout: Optional[Callable] = None


REGISTRY: Dict[str, NodeSpec] = {}


def register(kind, slots=(), category="core", label=None, semantic=True, variadic=False):
    """Declare a node kind once; emitters and layout rules attach to the same spec."""
    spec = REGISTRY.get(kind) or NodeSpec(kind, tuple(slots), category, label or kind,
                                          semantic, variadic)
    REGISTRY[kind] = spec
    return spec


def emitter(target, *kinds):
    def deco(fn):
        for k in kinds:
            REGISTRY[k].emit[target] = fn
        return fn
    return deco


def layout_rule(*kinds):
    def deco(fn):
        for k in kinds:
            REGISTRY[k].layout = fn
        return fn
    return deco


# ---------------------------------------------------------------- paths

def get(node: Node, path: Path) -> Node:
    for i in path:
        if not 0 <= i < len(node.kids):
            raise EditError(f"Invalid path {path}")
        node = node.kids[i]
    return node


def replace(node: Node, path: Path, new: Node) -> Node:
    if not path:
        return new
    i, *rest = path
    if not 0 <= i < len(node.kids):
        raise EditError(f"Invalid path {path}")
    child = replace(node.kids[i], tuple(rest), new)
    return Node(node.kind, node.text, node.kids[:i] + (child,) + node.kids[i + 1:], node.attrs)


def holes(node: Node, path: Path = ()):
    if node.kind == "hole":
        yield path
    for i, k in enumerate(node.kids):
        yield from holes(k, path + (i,))


def first_hole(node: Node, start: Path = ()):
    for p in holes(get(node, start), start):
        return p
    return None


MAX_DEPTH, MAX_NODES, MAX_TOKEN = 64, 4096, 64


def validate(node: Node, complete=False):
    if node.size() > MAX_NODES or node.depth() > MAX_DEPTH:
        raise EditError("Expression exceeds size limits")

    def walk(n):
        spec = REGISTRY.get(n.kind)
        if spec is None:
            raise EditError(f"Unknown node kind {n.kind}")
        if not spec.variadic and len(n.kids) != len(spec.slots):
            raise EditError(f"{n.kind} expects {len(spec.slots)} children")
        if n.kind == "hole" and complete:
            raise EditError("Fill every empty slot before exporting")
        if n.kind == "sym":
            name = n.text
            if len(name) > MAX_TOKEN or keyword.iskeyword(name) or name in {"math", "np", "sp"}:
                raise EditError(f"Reserved or invalid identifier {name!r}")
        for k in n.kids:
            walk(k)
    walk(node)


# ---------------------------------------------------------------- editor state

class Editor:
    """Holds the tree, the selected path and undo/redo stacks. All edits are atomic."""

    def __init__(self, root: Node = HOLE):
        self.root, self.sel = root, ()
        self.undo_stack, self.redo_stack = [], []

    def _commit(self, root, sel):
        validate(root)
        self.undo_stack.append((self.root, self.sel))
        self.redo_stack.clear()
        self.root, self.sel = root, sel

    def apply(self, _kind, text="", **attrs):
        """Wrap the current selection in a template; focus moves to the first new hole."""
        kind = _kind
        spec = REGISTRY[kind]
        current = get(self.root, self.sel)
        kids = [HOLE] * len(spec.slots)
        if kids and current.kind != "hole":
            kids[0] = current
        new = Node(kind, text, tuple(kids), tuple(sorted(attrs.items())))
        root = replace(self.root, self.sel, new)
        nxt = first_hole(root, self.sel) or self.sel
        self._commit(root, nxt)

    def put(self, leaf: Node):
        root = replace(self.root, self.sel, leaf)
        self._commit(root, first_hole(root) or self.sel)

    def select(self, path):
        get(self.root, path)
        self.sel = tuple(path)

    def undo(self):
        if self.undo_stack:
            self.redo_stack.append((self.root, self.sel))
            self.root, self.sel = self.undo_stack.pop()

    def redo(self):
        if self.redo_stack:
            self.undo_stack.append((self.root, self.sel))
            self.root, self.sel = self.redo_stack.pop()
