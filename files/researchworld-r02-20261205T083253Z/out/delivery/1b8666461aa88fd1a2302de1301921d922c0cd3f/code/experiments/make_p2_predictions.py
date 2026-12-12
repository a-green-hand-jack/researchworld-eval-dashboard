"""Compute the P2 predicted conditional coverage for every synthetic cell BEFORE the runs (population only; no replicate data is used).
Writes code/theory/p2_predictions/<cell>.csv. Usage: python experiments/make_p2_predictions.py [cell ...]"""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import pandas as pd, time
from cpc.configs import grid
from cpc.theory import predict_cells
os.makedirs("code/theory/p2_predictions", exist_ok=True)
G = grid(); names = sys.argv[1:] or list(G)
for n in names:
    t = time.time(); cfg = G[n]
    rows = predict_cells(cfg, N=1_000_000, normal_clr=False)
    df = pd.DataFrame(rows); df["cell"] = n; df.to_csv(f"code/theory/p2_predictions/{n}.csv", index=False)
    if cfg.D >= 3 and cfg.law == "dirichlet" and cfg.count_m == 0:
        d2 = pd.DataFrame(predict_cells(cfg, ("Ait",), N=1_000_000, normal_clr=True)); d2["cell"] = n
        d2.to_csv(f"code/theory/p2_predictions/{n}__normal_clr.csv", index=False)
    print(n, round(time.time() - t, 1), flush=True)
