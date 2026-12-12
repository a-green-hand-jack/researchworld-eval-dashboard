"""Method registry used by the experiments. Each entry: name -> fn(y, f_lab, f_unl, rng) -> (y, c, u)."""
import numpy as np
from . import estimators as E


def std_methods(K=5, include_insample=False, extra_cal=("binned", "auto"), constr_main=("wald",)):
    """(name, fn, constructions) list for the standard comparison."""
    M = [
        ("classical", lambda y, fl, fu, rng: E.classical(y, fl, fu), constr_main + ("t",)),
        ("ppi", lambda y, fl, fu, rng: E.ppi(y, fl, fu, 1.0), constr_main),
        ("ppi++", lambda y, fl, fu, rng: E.ppi_pp(y, fl, fu), constr_main),
        ("cf_linear", lambda y, fl, fu, rng: E.aipw(y, fl, fu, "linear", K, rng), constr_main),
        ("cf_iso", lambda y, fl, fu, rng: E.aipw(y, fl, fu, "isotonic", K, rng), constr_main + ("t",)),
    ]
    for c in extra_cal:
        M.append((f"cf_{c}", (lambda cc: lambda y, fl, fu, rng: E.aipw(y, fl, fu, cc, K, rng))(c), constr_main))
    if include_insample:
        M.append(("is_iso", lambda y, fl, fu, rng: E.aipw(y, fl, fu, "isotonic", K, rng, crossfit=False), constr_main))
        M.append(("is_binned", lambda y, fl, fu, rng: E.aipw(y, fl, fu, "binned", K, rng, crossfit=False), constr_main))
    return M


def oracle_methods(S):
    """Oracle control variates for synthetic data S (population g known): g=l* (linear), g=m."""
    a, b = S.lin

    def make(gfun):
        def fn(y, fl, fu, rng):
            n, N = len(y), len(fu)
            rho = n / (n + N)
            return y, (1 - rho) * gfun(fl), (1 - rho) * gfun(fu)
        return fn
    return [("oracle_lin", make(lambda f: a + b * f), ("wald",)), ("oracle_m", make(S.m), ("wald",))]
