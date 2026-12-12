"""C2 mechanism check (story-repo request): how often does a calibrated region reach the simplex boundary?
For each cell of the size runs and each replicate (same seeds, fit/cal/test draws and test points as experiments/run_size.py) and each conformal
distance-type method, a test point's region {y : s(y, yhat) <= thr} *reaches the boundary* if the score of the nearest face point is <= thr:
  reach = min_i s(y*_i, yhat) <= thr(yhat), y*_i a point of the face {y_i = 0}.
y*_i is the exact minimiser of s over that face for L2, local-L2 and Mondrian-L2 (plane projection: y_j = yhat_j + yhat_i/(D-1)), TV, Hellinger and forward KL
(y_j = yhat_j / (1 - yhat_i)); for the Aitchison score (zeros replaced by eps) this y*_i is only a candidate, so its reach fraction is a lower bound.
Output: results/boundary_reach.csv (cell x method: reach fraction over the test points used in the size run and over all test points; SE over replicates).
usage: python code/analysis/boundary_reach.py [cell ...]"""
import sys, os, json, glob
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from cpc.configs import grid
from cpc.gen import Population, draw_replicate
from cpc.methods import default_methods

KEEP = ("split-L2", "split-TV", "split-Hel", "split-KL", "split-Ait", "split-LNL2", "mond-S1-L2", "mond-S2-L2")
def candidates(name, Yh):
    """(n, D, D) array: [k, i] = candidate face-i point for predicted point k"""
    n, D = Yh.shape; C = np.zeros((n, D, D))
    for i in range(D):
        if name in ("split-L2", "split-LNL2", "mond-S1-L2", "mond-S2-L2"):
            c = Yh + Yh[:, i:i + 1] / (D - 1)
        else:
            c = Yh / (1 - Yh[:, i:i + 1])
        c[:, i] = 0.0; C[:, i, :] = c
    return C
def reach(m, Yh):
    C = candidates(m.name, Yh); n, D, _ = C.shape
    s = m.score(C, Yh[:, None, :]).reshape(n, D)         # score of each face candidate
    return s.min(1) <= m.thr(Yh), s.min(1)
if __name__ == "__main__":
    cells = sys.argv[1:] or sorted(os.path.basename(f)[:-9] for f in glob.glob("results/size/*_cfg.json"))
    rows = []
    for c in cells:
        j = json.load(open(f"results/size/{c}_cfg.json")); cfg = grid()[c]; pop = Population(cfg); R, npts, eps = j["reps"], j["npts"], j.get("eps", 1e-3)
        per = {n: dict(sub=[], allt=[], dist_ratio=[]) for n in KEEP}
        for rep in range(R):
            d, f = draw_replicate(pop, rep); Xf, Yf, Yhf = d["fit"]; Xc, Yc, Yhc = d["cal"]; Xt, Yt, Yht = d["test"]
            rng = np.random.default_rng(np.random.SeedSequence([cfg.cell_seed, rep, 7])); idx = rng.choice(len(Xt), npts, replace=False)
            for m in default_methods(eps):
                if m.name not in KEEP: continue
                m.fit(Yhf, Yf); m.calibrate(Yhc, Yc, cfg.alpha); r, s = reach(m, Yht)
                per[m.name]["allt"].append(r.mean()); per[m.name]["sub"].append(r[idx].mean()); per[m.name]["dist_ratio"].append(np.median(s / m.thr(Yht)))
        for n, v in per.items():
            a, b = np.array(v["allt"]), np.array(v["sub"])
            rows.append(dict(cell=c, method=n, reps=R, points_per_rep=npts, reach_frac_sizepoints=b.mean(), reach_frac_sizepoints_se=b.std(ddof=1) / np.sqrt(R),
                             reach_frac_alltest=a.mean(), reach_frac_alltest_se=a.std(ddof=1) / np.sqrt(R), median_nearest_face_score_over_threshold=float(np.mean(v["dist_ratio"])),
                             n_test_all=cfg.n_test, aitchison_is_lower_bound=(n == "split-Ait")))
        print(c, flush=True)
    out = os.environ.get("BOUNDARY_REACH_OUT", "results/boundary_reach.csv")   # parallel jobs write separate files, concatenated afterwards
    df = pd.DataFrame(rows)
    if os.path.exists(out) and sys.argv[1:]: df = pd.concat([pd.read_csv(out)[lambda x: ~x.cell.isin(cells)], df])
    df.to_csv(out, index=False)
