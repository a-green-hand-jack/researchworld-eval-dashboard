"""H2(a): closed forms vs exact solvers on all targets (no-binding-ceiling instances), both arenas."""
import os, sys, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import data, rules as R, solvers as V, theory as T
from src.arena import Arena

out = []
for name, loader in (("helm", data.load_helm), ("oll", data.load_oll_leaf)):
    b = loader(); ar = Arena(b)
    w = np.array(ar.w) if ar.w is not None else np.full(ar.n, 1.0 / ar.n)
    top, rnd = ar.targets(100, 50)
    for t in top + rnd:
        for r in (1, 3, 10):
            for gm in (1.0, 1.25, 1.5, 2.0, 3.0, 4.0):
                inst = ar.inst(t, gm, "score", r)
                ru = ("wm", tuple(w))
                res = V.solve(inst, ru)
                m = inst.threshold(ru)
                cf = T.closed_mean(inst.s, inst.sigma, w, m, gm)
                free = bool(np.all(res["delta"] < (inst.u - inst.s) - 1e-9)) if res["feasible"] else False
                out.append(dict(board=name, target=t, r=r, gamma=gm, rule="mean", solver=res["cost"], closed=cf,
                                ceilings_bind=not free))
                k = ar.kmed
                resq = V.solve(inst, ("q", k))
                mq = inst.threshold(("q", k))
                z = np.maximum(mq - inst.s, 0) / inst.sigma
                cfq = float(np.sum(np.sort(z)[:k] ** gm))
                # closed form is valid if the k cheapest tasks all have u > m_q
                okq = bool(np.sort(np.where(inst.u > mq, z, np.inf))[:k].max() < np.inf)
                out.append(dict(board=name, target=t, r=r, gamma=gm, rule="median", solver=resq["cost"], closed=cfq,
                                ceilings_bind=not okq or not np.allclose(np.sort(np.where(inst.u > mq, z, np.inf))[:k], np.sort(z)[:k])))
df = pd.DataFrame(out)
df["rel"] = np.abs(df.solver - df.closed) / np.maximum(df.closed, 1e-12)
os.makedirs("results", exist_ok=True)
df.to_csv("results/closed_form_check.csv", index=False)
g = df[(~df.ceilings_bind) & np.isfinite(df.solver) & (df.closed > 1e-9)]
print(g.groupby(["board", "rule"]).rel.agg(["count", "max", "median"]))
print("share with binding ceilings (excluded):", df.ceilings_bind.mean())
