"""Exploratory width scan of the idea role's pilot (seeds 0-2; p=97, f=0.3, lambda=1, eta=1e-3, standard parametrization, cap 30 000 steps).

usage (repo root): python3 -I code/analysis/exploratory.py   ->  results/summary/exploratory_scan.csv (per width) and exploratory_scan_runs.csv (per run)
Input: the pilot's run files, copied unchanged to results/exploratory/ (`log` rows: step, train acc, val acc, train loss, val loss, total norm; every 50 steps).
Departures from the confirmatory engine (REPRODUCE.md section 9): the pilot script (not `grokscale`) produced these runs; it checks the fit and the
generalisation criteria (accuracy >= 0.99) every 50 steps, so t_fit is a multiple of 50 here (every step in the engine); the pilot's PyTorch module was
the reference of `tests/test_equiv.py`.  seed_set = exploratory: these runs set the numbers of the predictions, they do not test them.
Delta_tau, KM median and censoring follow `common.py` (a run that fitted but did not generalise by the cap is right-censored at the cap).
"""
import glob, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from analysis import common as C
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load():
    rows = []
    for fn in sorted(glob.glob(os.path.join(ROOT, "results/exploratory/*.json"))):
        d = json.load(open(fn)); a = d["args"]
        if a[0] != "mlp" or float(a[4]) != 1.0: continue          # width scan at lambda=1 only (the lambda=0.3, 3 files are not part of the scan)
        w, lr, cap, seed = int(a[3]), float(a[5]), int(a[6]), int(a[7]); log = np.array(d["log"])
        at = lambda t: float(log[log[:, 0] == t][0, 5]) if t is not None else np.nan
        rows.append(dict(file=os.path.basename(fn), width=w, seed=seed, eta=lr, lam=1.0, eta_lam=lr, t_cap=cap, t_fit=d["t_fit"] if d["t_fit"] is not None else np.nan,
                         t_gen=d["t_gen"] if d["t_gen"] is not None else np.nan, norm_fit=at(d["t_fit"]), norm_gen=at(d["t_gen"]), seed_set="exploratory"))
    df = pd.DataFrame(rows); df["delta"] = df.t_gen - df.t_fit; df["delta_tau"] = df.eta_lam * df.delta
    df["regime_class"] = [C.classify_row(a, b, c) for a, b, c in zip(df.t_fit, df.t_gen, df.eta_lam)]
    return df


def main():
    df = load(); os.makedirs(os.path.join(ROOT, "results/summary"), exist_ok=True)
    df.to_csv(os.path.join(ROOT, "results/summary/exploratory_scan_runs.csv"), index=False)
    out = []
    for w, g in df.groupby("width"):
        g = g.assign(delta_tau_c=np.where(g.t_gen.isna(), g.eta_lam * (g.t_cap - g.t_fit), g.delta_tau), ev=g.t_gen.notna())
        med, lb = C.km_median_lb(g.delta_tau_c.values, g.ev.values)
        out.append(dict(width=w, seeds=",".join(map(str, g.seed)), n=len(g), n_censored=int((~g.ev).sum()), km_median_delta_tau=med, lower_bound=bool(lb),
                        delta_tau_min=g.delta_tau.min(), delta_tau_max=g.delta_tau.max(), mean_delta_steps=g.delta.mean(), mean_t_fit=g.t_fit.mean(), mean_t_gen=g.t_gen.mean(),
                        norm_fit_mean=g.norm_fit.mean(), norm_gen_mean=g.norm_gen.mean(), seed_set="exploratory", source="pilot run files (pilot.py), copied unchanged to results/exploratory/"))
    o = pd.DataFrame(out); o.to_csv(os.path.join(ROOT, "results/summary/exploratory_scan.csv"), index=False)
    print(o.drop(columns=["source", "seeds"]).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
