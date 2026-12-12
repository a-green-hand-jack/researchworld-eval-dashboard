"""Pool loading. POOLSPEC: 'synth:<json params>' or 'real:<dir with matrix npz>' (built by build_matrix.py).
Real arm, optional suffix '#tb=<m>': a FIXED truth block of m non-reservoir questions (default_rng(0).choice, the same block as src/live_opt.py)
that search never touches; fresh accuracy is then the accuracy on it. Without the suffix the truth is the complement of the search set (see core.py)."""
import json, numpy as np
from core import Pool
import synth


def load(spec):
    kind, rest = spec.split(":", 1)
    if kind == "synth":
        return synth.make_pool(**json.loads(rest))
    rest, _, opt = rest.partition("#")
    z = np.load(rest + "/pool_matrix.npz", allow_pickle=True)
    demos = [list(d) for d in z["demos"]]
    p = Pool(X=z["X"], gen=z["gen"], demos=demos, R=z["R"], names=list(z["names"]), sim=z["sim"],
             meta=dict(tag="real", ref=int(z["ref"]) if int(z["ref"]) >= 0 else None))
    if opt:
        assert opt.startswith("tb="), opt
        nonR = np.setdiff1d(np.arange(p.N), p.R)
        p.tb = np.sort(np.random.default_rng(0).choice(nonR, int(opt[3:]), replace=False)); p.meta["tb"] = int(opt[3:])
    return p
