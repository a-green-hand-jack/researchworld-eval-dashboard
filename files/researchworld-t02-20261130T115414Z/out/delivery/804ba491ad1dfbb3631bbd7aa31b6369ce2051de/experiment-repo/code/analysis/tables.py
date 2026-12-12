"""Figure tables of the norm, regime and capacity panels  ->  results/{capacity,regime_grid,norm_scaling,norm_slopes}.csv

capacity      one row per (arch, width, variant): the capacity probe of grokscale/probe.py.  Variant C_eff is the probe at the training weight decay
              (lambda = 1), C_0 at lambda = 0.  [c_lo, c_hi] is the bracket on the largest number of random-label input pairs that all probe seeds fit to 99 %
              training accuracy within the cap; c_hi = inf (lower_bound = True) when every grid value up to p^2 was fitted.  rho_lo, rho_hi = c / N_train of the
              main scan (f = 0.3).
regime_grid   per (arch, width, f, eta_lam, param, seed_set): runs per regime class C0..C3 (analysis/common.py:classify_row) and the modal class.
norm_scaling  per (arch, width, f, eta_lam, param, seed_set): median and 95 % bootstrap interval of ||theta(t_gen)|| over the generalising runs, and its CV.
norm_slopes   slope of ln median ||theta(t_gen)|| on ln params over the standard-parametrisation confirmatory cells at f = 0.3, eta_lam = 1e-3 (bootstrap over seeds within each cell).
Quantities that need runs which were not made (||theta_eq||, the relaxed-norm plateau) are not tabulated.
usage (repo root): python3 -I code/analysis/tables.py [--B 2000]
"""
import argparse, glob, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from analysis import common as C


def capacity(root, R):
    rows = []
    for fn in sorted(glob.glob(os.path.join(root, "results", "probe_*.jsonl"))):
        for ln in open(fn):
            r = json.loads(ln)
            if r.get("kind") != "capacity": continue
            pr = R[(R.tag == "probe") & (R.arch == r["arch"]) & (R.width == r["d"])].params
            params = int(pr.iloc[0]) if len(pr) else np.nan
            ntr = int(round(0.3 * r["p"] ** 2)); hi = np.inf if r["C_hi"] is None else float(r["C_hi"])
            rows.append(dict(arch=r["arch"], width=r["d"], params=params, n_params=params, p=r["p"], variant="C_eff" if r["wd"] > 0 else "C_0", wd=r["wd"], cap_steps=r["cap"],
                             probe_seeds=len(r["seeds"]), c_lo=r["C_lo"], c_hi=hi, lower_bound=bool(np.isinf(hi)), n_train_f03=ntr, rho_lo=r["C_lo"] / ntr, rho_hi=hi / ntr, grid_max=max(r["grid"])))
    return pd.DataFrame(rows).sort_values(["arch", "variant", "width"]) if rows else pd.DataFrame()


def regime_grid(R):
    R = R[(R.task == "op") & R.ev_at.isna()]; rows = []
    for key, g in R.groupby(["arch", "width", "params", "f", "eta_lam", "param", "alpha_init", "seed_set", "tag"], dropna=False):
        cnt = g.regime_class.value_counts(); n = len(g)
        row = dict(zip(["arch", "width", "params", "f", "eta_lam", "param", "alpha_init", "seed_set", "tag"], key), n=n)
        for c in ("C0", "C1", "C2", "C3"): row[f"frac_{c}"] = float(cnt.get(c, 0)) / n; row[f"n_{c}"] = int(cnt.get(c, 0))
        row["regime_class"] = cnt.index[0] if len(cnt) else None
        rows.append(row)
    return pd.DataFrame(rows)


def _boot_median(v, B, rng):
    return np.percentile([np.median(rng.choice(v, len(v))) for _ in range(B)], [2.5, 97.5])


def norm_scaling(R, B=2000):
    R = R[(R.task == "op") & R.ev_at.isna() & R.norm_gen.notna()]; rng = np.random.default_rng(0); rows = []
    keys = ["arch", "width", "params", "f", "eta_lam", "param", "alpha_init", "seed_set", "tag"]
    for key, g in R.groupby(keys, dropna=False):
        v = g.norm_gen.values
        lo, hi = _boot_median(v, B, rng) if len(v) > 1 else (np.nan, np.nan)
        rows.append({**dict(zip(keys, key)), "quantity": "norm_gen", "median": float(np.median(v)), "ci_lo": lo, "ci_hi": hi, "ci_level": 0.95, "n": len(v),
                     "cv": float(np.std(v, ddof=1) / np.mean(v)) if len(v) > 1 else np.nan})
    return pd.DataFrame(rows)


def slopes(R, B=2000):
    R = R[(R.task == "op") & R.ev_at.isna() & R.norm_gen.notna() & (R.param == "standard") & np.isclose(R.f, 0.3) & np.isclose(R.eta_lam, 1e-3) & (R.seed_set == "confirmatory") & (R.tag == "t1_main")]
    cells = {int(w): g.norm_gen.values for w, g in R.groupby("width")}; par = {int(w): float(g.params.iloc[0]) for w, g in R.groupby("width")}
    ws = sorted(cells)
    if len(ws) < 3: return pd.DataFrame()
    x = np.log([par[w] for w in ws]); rng = np.random.default_rng(1)
    sl = lambda ys: np.polyfit(x, ys, 1)[0]
    pt = sl(np.log([np.median(cells[w]) for w in ws]))
    bs = [sl(np.log([np.median(rng.choice(cells[w], len(cells[w]))) for w in ws])) for _ in range(B)]
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return pd.DataFrame([dict(quantity="norm_gen", slope=pt, ci_lo=lo, ci_hi=hi, ci_level=0.95, band_lo=np.nan, band_hi=np.nan, n_widths=len(ws), widths=" ".join(map(str, ws)),
                              n_per_width=" ".join(str(len(cells[w])) for w in ws), x="ln params", y="ln median ||theta(t_gen)||")])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--B", type=int, default=2000); a = ap.parse_args()
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
    R = C.load_runs(os.path.join(root, "results", "runs.csv"))
    for name, df in (("capacity", capacity(root, R)), ("regime_grid", regime_grid(R)), ("norm_scaling", norm_scaling(R, a.B)), ("norm_slopes", slopes(R, a.B))):
        df.to_csv(os.path.join(root, "results", name + ".csv"), index=False); print(name, len(df), "rows")


if __name__ == "__main__":
    main()
