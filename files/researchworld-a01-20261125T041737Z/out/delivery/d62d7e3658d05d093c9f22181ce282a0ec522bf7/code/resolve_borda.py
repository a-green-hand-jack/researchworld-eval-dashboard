"""Re-solve Borda ILPs that hit the time limit without an incumbent, with a longer limit. Usage: resolve_borda.py {helm|oll} FIELD RANK TIME_LIMIT OUT.csv
Writes the same schema as run_grid.py rows (ceiling cap, points and z). make_results.py lets these rows replace unsolved ones."""
import sys, time, numpy as np, pandas as pd
from run_grid import setup, targets_for
from cfp import borda_cfp
lb, field, rank, tl, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
S, names, _ = setup(lb, field); t = dict(targets_for(lb, S))[rank]; n = S.shape[1]
h = 100 - S[t]; sg = S.std(0); rows = []
for unit, c in (("pts", np.ones(n)), ("z", 1 / sg)):
    t0 = time.time(); cost, d, info = borda_cfp(S, t, c, h, time_limit=tl)
    print(rank, unit, cost, info.get("optimal"), info.get("status"), "%.0fs" % (time.time() - t0), flush=True)
    rows.append(dict(rule="borda", cap="ceiling", unit=unit, cost=cost, feasible=bool(np.isfinite(cost)), breadth=int((d > 1e-9).sum()) if d is not None else -1,
                     l1=float(d.sum()) if d is not None else np.nan, lb=lb, field=field, rank_mean=rank, target=names[t], t=t,
                     passes=info.get("L", np.nan), optimal=info.get("optimal", False), K=np.nan, status=info.get("status"), time_limit=tl))
pd.DataFrame(rows).to_csv(out, index=False)
