"""Runs today's execution harness against the v1.0.0 exporter, to quantify the defects that the
oracle found.  Usage: extract tag v1.0.0 to /tmp/v100 (git archive), copy the files of tests/ named
semantic_gen, targets, reference and kinds to /tmp/v100/tests_current, run from /tmp/v100.
Output: paper/baseline_v1.0.0.json (copied by hand)."""
import sys, json
sys.path[:0]=['/tmp/v100/tests_current','/tmp/v100']
import exg, inspect
import exg.emit_py as EP
orig=EP.to_python
def tp(root, dialect="math", bindings=None, check=True, shapes=None, strict=True):
    return orig(root, dialect, bindings, check)
EP.to_python=tp; exg.to_python=tp
import semantic_gen as G, targets as T
print(exg.__version__, file=sys.stderr)
_c=T._compare
def safe(*a, **k):
    try: return _c(*a, **k)
    except Exception as ex: return "mismatch", "harness: "+type(ex).__name__
T._compare=safe
G.reseed(20261130)
sc=[(G.rich_top(),G.scalar_env()) for _ in range(800)]
a,bad=T.tally(sc); print("scalar",{d:dict(a[d]) for d in a})
ar=[(G.array_top(),G.array_env()) for _ in range(800)]
a2,bad2=T.tally(ar, shapes=G.SHAPES); print("array",{d:dict(a2[d]) for d in a2})
json.dump({"scalar":{d:dict(a[d]) for d in a},"array":{d:dict(a2[d]) for d in a2}}, open("/tmp/baseline.json","w"))
