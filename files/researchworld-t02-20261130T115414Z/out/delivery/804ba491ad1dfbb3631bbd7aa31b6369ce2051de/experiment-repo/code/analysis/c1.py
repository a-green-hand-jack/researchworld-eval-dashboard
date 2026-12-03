"""Claim C1 / C2 / E1: how the delay depends on width.  results/km_cells.csv, results/summary/C1_ratios.csv, results/summary/C1_slopes.csv

For every group (arch, f, eta, lam, param, alpha_init, arm, seed_set, tag) of runs the widths whose KM median of delta_tau is reached (fewer than half of the
runs that fitted are censored) are the *generalising widths*.  The headline ratio is  Delta_tau(largest generalising width) / Delta_tau(smallest generalising width)
(KM medians, bootstrap over seeds, 90 % and 95 % intervals), and the same ratio for delta_steps and t_gen.  Decision rule against the margin m (analysis/frozen.json):
  'equivalent' if the 90 % interval lies in [1/m, m] and the width range is >= 4x;  'rises' if the 95 % lower limit > 1 and the point >= m;
  'falls' if the 95 % upper limit < 1 and the point <= 1/m;  otherwise 'undecided'.   A censored largest width gives a lower bound that counts as 'rises' only
  if the bound itself satisfies the rule.   Slope: OLS slope of ln(median delta_tau) on ln(width) over the generalising widths, bootstrap over seeds.
usage (repo root): python3 code/analysis/c1.py [--B 4000]
"""
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from analysis import common as C
from analysis.cells import KEYS

GKEYS = [k for k in KEYS if k not in ("width", "params")]
METRICS = ("delta_tau", "delta_steps", "t_gen")


def generalising_widths(g, metric="delta_tau"):
    out = []
    for w, gw in g.groupby("width"):
        v, e = C.sample(gw, metric)
        if len(v) and np.isfinite(C.km_median(v, e)): out.append(w)
    return sorted(out)


def verdict(r, wmin, wmax, m):
    if not np.isfinite(r["point"]): return "undecided"
    if r["lo95"] > 1 and r["point"] >= m: return "rises" + (" (lower bound)" if r["lower_bound_a"] else "")
    if r["hi95"] < 1 and r["point"] <= 1 / m: return "falls"
    if wmax / wmin >= 4 and r["lo90"] >= 1 / m and r["hi90"] <= m and not (r["lower_bound_a"] or r["lower_bound_b"]): return "equivalent"
    return "undecided"


def ratios(R, B=4000, m=None):
    m = m or C.MARGIN; rows = []
    R = R[(R.task == "op") & R.ev_at.isna()]
    for key, g in R.groupby(GKEYS, dropna=False):
        base = dict(zip(GKEYS, key)); gw = generalising_widths(g)
        widths = sorted(g.width.unique())
        if len(gw) < 2: 
            rows.append({**base, "metric": "delta_tau", "d_min": gw[0] if gw else np.nan, "d_max": np.nan, "n_generalising_widths": len(gw), "verdict": "undecided (<2 generalising widths)",
                         "n_widths": len(widths), "margin_m": m}); continue
        # the largest width tested may be censored: report both the largest generalising width and, if larger widths exist, a lower bound with the largest tested width
        for metric in METRICS:
            for label, dmax in (("generalising", gw[-1]), ("largest_tested", widths[-1])):
                if label == "largest_tested" and dmax == gw[-1]: continue
                ra = C.ratio_boot(g[g.width == dmax], g[g.width == gw[0]], metric, B=B)
                rows.append({**base, "metric": metric, "d_min": gw[0], "d_max": dmax, "d_max_kind": label, "n_generalising_widths": len(gw), "n_widths": len(widths),
                             **ra, "verdict": verdict(ra, gw[0], dmax, m), "margin_m": m,
                             "n_min": int((g.width == gw[0]).sum()), "n_max": int((g.width == dmax).sum())})
    return pd.DataFrame(rows)


def slopes(R, B=2000, seed=0):
    rows = []; R = R[(R.task == "op") & R.ev_at.isna()]
    for key, g in R.groupby(GKEYS, dropna=False):
        gw = generalising_widths(g)
        if len(gw) < 3: continue
        samples = {w: C.sample(g[g.width == w], "delta_tau") for w in gw}
        def slope(draw):
            x = np.log(gw); y = np.log([C.km_median(samples[w][0][draw[w]], samples[w][1][draw[w]]) for w in gw])
            return np.polyfit(x, y, 1)[0]
        full = {w: np.arange(len(samples[w][0])) for w in gw}; rng = np.random.default_rng(seed)
        bs = [slope({w: rng.integers(0, len(samples[w][0]), len(samples[w][0])) for w in gw}) for _ in range(B)]
        rows.append({**dict(zip(GKEYS, key)), "n_widths": len(gw), "d_min": gw[0], "d_max": gw[-1], "slope_lndtau_vs_lnwidth": slope(full),
                     "ci90_lo": np.percentile(bs, 5), "ci90_hi": np.percentile(bs, 95)})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--B", type=int, default=4000); a = ap.parse_args()
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."); os.makedirs(os.path.join(root, "results", "summary"), exist_ok=True)
    R = C.load_runs(os.path.join(root, "results", "runs.csv"))
    r = ratios(R, a.B); r.to_csv(os.path.join(root, "results", "summary", "C1_ratios.csv"), index=False)
    s = slopes(R, max(500, a.B // 2)); s.to_csv(os.path.join(root, "results", "summary", "C1_slopes.csv"), index=False)
    print(len(r), "ratio rows,", len(s), "slope rows")


if __name__ == "__main__":
    main()
