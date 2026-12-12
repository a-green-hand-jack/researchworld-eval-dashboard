"""Data for the concept figure (paper Fig. 6; earlier numbering: Fig. 1) (D=3): one fixed calibration draw (cell D3, replicate 0), the calibrated 90% regions of split CP under L2, Hellinger and Aitchison (clr),
shown at two predicted points (interior; near the boundary), as a dense mask on the simplex.
usage: python code/experiments/fig1_regions.py [--cell D3] [--rep 0] [--grid 400]
writes results/fig1/regions_<cell>.parquet (long: method, point, coordinates u,v of the equilateral triangle, composition y1..y3, in_region)
and results/fig1/thresholds_<cell>.json (calibrated thresholds per score, predicted points, coverage of each region on the replicate's test set)."""
import argparse, sys, os, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from cpc.configs import grid
from cpc.gen import Population, draw_replicate
from cpc.methods import SplitScore

ap = argparse.ArgumentParser(); ap.add_argument("--cell", default="D3"); ap.add_argument("--rep", type=int, default=0); ap.add_argument("--grid", type=int, default=400)
ap.add_argument("--eps", type=float, default=1e-3); a = ap.parse_args()
cfg = grid()[a.cell]; assert cfg.D == 3
pop = Population(cfg); d, f = draw_replicate(pop, a.rep)
Yhc, Yc = d["cal"][2], d["cal"][1]; Yht, Yt = d["test"][2], d["test"][1]
names = {"L2": "L2", "Hel": "Hellinger", "Ait": "Aitchison (clr)", "TV": "TV", "KL": "KL"}
ms = {k: SplitScore(k, a.eps).calibrate(Yhc, Yc, cfg.alpha) for k in names}
mn = Yht.min(1)
pts = {"interior": Yht[np.argmin(np.abs(mn - np.quantile(mn, 0.95)))], "near_boundary": Yht[np.argmin(np.abs(mn - np.quantile(mn, 0.05)))]}
n = a.grid; ii, jj = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n))
m = (ii + jj <= 1.0); y1, y2 = ii[m], jj[m]; Y = np.c_[y1, y2, 1 - y1 - y2]
Y = np.clip(Y, 0, None); Y = Y / Y.sum(1, keepdims=True)
uv = np.c_[Y[:, 1] + 0.5 * Y[:, 2], np.sqrt(3) / 2 * Y[:, 2]]    # y1 -> (0,0), y2 -> (1,0), y3 -> (1/2, sqrt3/2)
rows = []
for k, meth in ms.items():
    for pn, yh in pts.items():
        inr = meth.score(Y, np.broadcast_to(yh, Y.shape)) <= meth._q[0]
        rows.append(pd.DataFrame(dict(score=k, score_name=names[k], point=pn, u=uv[:, 0], v=uv[:, 1], y1=Y[:, 0], y2=Y[:, 1], y3=Y[:, 2], in_region=inr)))
os.makedirs("results/fig1", exist_ok=True)
pd.concat(rows).to_parquet(f"results/fig1/regions_{a.cell}.parquet")
cov = {k: float((meth.score(Yt, Yht) <= meth.thr(Yht)).mean()) for k, meth in ms.items()}
json.dump(dict(cell=a.cell, rep=a.rep, alpha=cfg.alpha, n_cal=cfg.n_cal, grid=a.grid, eps=a.eps, thresholds={k: float(m_._q[0]) for k, m_ in ms.items()},
               predicted_points={k: [float(x) for x in v] for k, v in pts.items()}, predicted_points_uv={k: [float(v[1] + 0.5 * v[2]), float(np.sqrt(3) / 2 * v[2])] for k, v in pts.items()},
               test_coverage=cov, vertices_uv={"y1": [0, 0], "y2": [1, 0], "y3": [0.5, float(np.sqrt(3) / 2)]},
               area_fraction={f"{k}|{pn}": float(r.in_region.mean()) for r in rows for k, pn in [(r.score.iloc[0], r.point.iloc[0])]}),
          open(f"results/fig1/thresholds_{a.cell}.json", "w"), indent=1)
print(open(f"results/fig1/thresholds_{a.cell}.json").read()[:1500])
