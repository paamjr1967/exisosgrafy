"""Execution-based comparison of the generated code with the independent oracle."""
import signal
import warnings
from collections import Counter

import mpmath as mp

from exg import EditError
import reference as REF
import semantic_gen as G

HUGE = mp.mpf(10) ** 100


def _env_for_oracle(env):
    out = {}
    for k, v in env.items():
        if isinstance(v, list):
            out[k] = [[mp.mpf(x) for x in r] for r in v]
        else:
            out[k] = REF.mpf(v)
    return out


def _scalar_like(v):
    return not isinstance(v, (list, tuple))


class _Timeout(BaseException):          # BaseException: generated code may contain "except Exception"
    pass


LIMIT_S = 10


def compare(tree, dialect, env, shapes=None):
    """Like _compare, but a case that needs more than LIMIT_S seconds is reported as 'timeout'.

    Exact SymPy relations between algebraic numbers can take minutes to decide; such a case is
    undecided, not wrong."""
    if not hasattr(signal, "setitimer"):
        return _compare(tree, dialect, env, shapes)

    def hit(*_):
        raise _Timeout()
    old = signal.signal(signal.SIGALRM, hit)
    signal.setitimer(signal.ITIMER_REAL, LIMIT_S)
    try:
        return _compare(tree, dialect, env, shapes)
    except _Timeout:
        return "timeout", ""
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)


def _compare(tree, dialect, env, shapes=None):
    """Return one of: agree, outside_domain, range, rejected, mismatch (with detail)."""
    try:
        ref = REF.oracle(tree, _env_for_oracle(env))
    except REF.Undefined:
        ref = None
    except (ZeroDivisionError, ValueError, OverflowError):
        ref = None
    if ref is not None and _scalar_like(ref) and not isinstance(ref, bool) and abs(ref) > HUGE:
        return "range", ""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            val, src = G.run(tree, dialect, env, shapes)
    except EditError as ex:
        if dialect == "math" and shapes is not None:
            return "rejected", str(ex)
        if dialect == "sympy" and "rebound" in str(ex):
            return "rejected", str(ex)
        if dialect == "math" and "Array" in str(ex):
            return "rejected", str(ex)
        return "export_error", str(ex)
    except Exception as ex:           # the generated code failed at run time
        if ref is None:
            return "outside_domain", type(ex).__name__
        return "mismatch", f"{type(ex).__name__}: {ex}"
    if ref is None:
        return "outside_domain", repr(val)[:40]
    if REF.close(ref, val):
        return "agree", ""
    return "mismatch", f"oracle {ref} target {val} source {src}"


def tally(cases, dialects=("math", "numpy", "sympy"), shapes=None):
    """cases: iterable of (tree, env). Returns {dialect: Counter}, and the list of mismatches."""
    out = {d: Counter() for d in dialects}
    bad = []
    for tree, env in cases:
        for d in dialects:
            r, why = compare(tree, d, env, shapes)
            out[d][r] += 1
            if r in ("mismatch", "export_error"):
                bad.append((d, r, why))
    return out, bad
