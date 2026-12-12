"""results/matched_astar_vs_calppi.csv: oracle-calibrated (matched-coverage) width of A* against CalPPI, quantile estimand, rearranged CDF + null-variance rule.
For each finished cell and level, the critical value c* at which each arm's coverage over the repetitions reaches 95% (grid CGRID, monotone smoothing, linear
interpolation; NaN if 95% is outside the grid's range) and the mean width at c*; ratio A*/CalPPI of the matched widths, 95% bootstrap interval over repetitions
(the matched width of each arm is recomputed on each resample). Diagnostic: c* uses the truth, so it is not a valid interval; it shows what width each
arm would have if its variance estimate were calibrated.  usage: make_matched.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from calppi.paths import RESULTS
from calppi.summarize import matched_width
import glob, re, json, collections

rng = np.random.default_rng(20261208)
groups = collections.defaultdict(list)
for p in sorted(glob.glob(f"{RESULTS}/cells/*.npz")):
    m = re.match(r".*/(.+)_n(\d+)_N(\d+)_(\w+)_s(\d+)_r(\d+)\.npz", p)
    if m[4] in ("quant", "both"):
        groups[(m[1], int(m[2]), int(m[3]), m[4], int(m[5]))].append((int(m[6]), p))
rows = []
for key, lst in sorted(groups.items()):
    los, his, meta = [], [], None
    for r0, p in sorted(lst):
        d = np.load(p, allow_pickle=False); meta = json.loads(str(d["meta"]))
        los.append(d["q_lo"].astype(float)); his.append(d["q_hi"].astype(float))
    lo, hi = np.concatenate(los), np.concatenate(his)
    R = lo.shape[0]
    arms = meta["arms"]; cg = np.array(meta["cgrid"]); tq = np.array(meta["truth_q"])
    ia, ic = arms.index("astar_rn"), arms.index("calppi_rn")
    idx = rng.integers(0, R, (200, R))
    for iq, q in enumerate(meta["qs"]):
        if not meta["q_valid"][iq]:
            continue
        cov = (lo[:, :, iq] <= tq[iq]) & (tq[iq] <= hi[:, :, iq]); wid = hi[:, :, iq] - lo[:, :, iq]
        res = {}
        for nm, a in (("astar", ia), ("calppi", ic)):
            cs, w = matched_width(cov[:, a].mean(0), wid[:, a].mean(0), cg)
            res[nm] = (cs, w)
        if not (np.isfinite(res["astar"][1]) and np.isfinite(res["calppi"][1])):
            ratio, rl, rh = np.nan, np.nan, np.nan
        else:
            ratio = res["astar"][1] / res["calppi"][1]
            bs = []
            for ib in idx:
                w2 = []
                for a in (ia, ic):
                    _, w = matched_width(cov[ib, a].mean(0), wid[ib, a].mean(0), cg); w2.append(w)
                bs.append(w2[0] / w2[1])
            bs = np.array(bs)
            rl, rh = (np.nanquantile(bs, .025), np.nanquantile(bs, .975)) if np.isfinite(bs).mean() > .9 else (np.nan, np.nan)
        rows.append(dict(dataset=key[0], q=q, n=key[1], N=key[2], n_reps=R,
                         astar_cstar=res["astar"][0], calppi_cstar=res["calppi"][0], astar_matched_width=res["astar"][1], calppi_matched_width=res["calppi"][1],
                         matched_ratio_astar_over_calppi=ratio, ratio_lo=rl, ratio_hi=rh,
                         astar_coverage_c196=cov[:, ia, np.argmin(abs(cg - 1.96))].mean(), calppi_coverage_c196=cov[:, ic, np.argmin(abs(cg - 1.96))].mean(),
                         astar_width_c196=wid[:, ia, np.argmin(abs(cg - 1.96))].mean(), calppi_width_c196=wid[:, ic, np.argmin(abs(cg - 1.96))].mean()))
df = pd.DataFrame(rows)
df.to_csv(f"{RESULTS}/matched_astar_vs_calppi.csv", index=False)
print(len(df), "rows")
print(df[(df.n == 200)].round(3).to_string())
