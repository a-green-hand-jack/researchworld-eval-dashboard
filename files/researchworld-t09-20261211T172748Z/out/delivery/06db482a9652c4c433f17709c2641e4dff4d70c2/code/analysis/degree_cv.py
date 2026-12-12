"""Degree dispersion of the graph draws of every Bernoulli run, regenerated from the run configuration (same seeds as sim.run_config; no random number of any run is touched).
    python analysis/degree_cv.py RAWN_DIR OUT.csv
One row per (run, graph draw): realised mean degree, degree CV (SD / mean), and the shares of units with degree 0, <= 1, <= 2 (the low-degree nodes of the closed-neighbourhood corner)."""
import glob
import os
import pickle
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from gate import sim  # noqa: E402


def main(rawdir, out):
    rows = []
    for f in sorted(glob.glob(os.path.join(rawdir, "*.pkl"))):
        cfg = pickle.load(open(f, "rb"))["cfg"]
        if cfg.get("design", "bern") != "bern":
            continue
        fam, n, d, tag = cfg["family"], cfg.get("n", 0), cfg.get("d", 0), cfg.get("tag", "")
        for gi in range(cfg["G"]):
            rng = np.random.default_rng(sim.seed_of(cfg.get("seed", 0), fam, n, d, gi, tag, "graph"))
            g = sim.make_graph(cfg, gi, rng)
            deg = np.asarray(g.deg, float)
            rows.append(dict(run_id=cfg["id"], graph_draw=gi, n=len(deg), mean_degree=deg.mean(), degree_cv=deg.std() / deg.mean(), share_deg0=(deg == 0).mean(),
                             share_deg_le1=(deg <= 1).mean(), share_deg_le2=(deg <= 2).mean()))
    pd.DataFrame(rows).to_csv(out, index=False)


if __name__ == "__main__":
    main(*sys.argv[1:3])
