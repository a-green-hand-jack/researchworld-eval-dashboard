"""Design-choice sweeps on the synthetic cells: calibration size (results/nsweep, plus n_cal = 500 from results/synth) and
zero replacement eps for the zero-heavy multinomial cells (results/epsweep, plus eps = 1e-3 from results/synth).
  python code/scripts/aggregate_sweeps.py -> results/tidy/sweep_n_synth.csv, sweep_eps_synth.csv"""
import glob, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import aggregate as AG
from aggregate_real import ci
R, OUT, M = AG.R, AG.OUT, AG.M


def load(dirs, only_cells=None):
    fs = sorted(sum((glob.glob(f"{R}/{d}/*.csv") for d in dirs), []))
    d = pd.concat([AG.read_raw(f).assign(src=os.path.basename(f)) for f in fs], ignore_index=True)
    d["dataset"] = d.family_noise + "_D" + d.D.astype(str) + "_" + d.regime + "_het" + d.het.astype(str)
    return d


def summarise(d, by):
    rows = []
    for key, g in d.groupby(by + ["method"]):
        r = dict(zip(by + ["method"], key))
        r.update(method_label=M.loc[key[-1], "label"], family=M.loc[key[-1], "family"], n_redraws=g.seed.nunique())
        for name, col in (("coverage", "cov"), ("worst_gap", "worst_gap"), ("regret_lebesgue", "regret_L"), ("regret_aitchison", "regret_A"),
                          ("regret_matched_lebesgue", "regretM_L"), ("gap_minyhat", "gap_minyhat"), ("gap_entropy", "gap_entropy"),
                          ("gap_x1", "gap_x1"), ("gap_class", "gap_class")):
            if col not in g or g[col].notna().sum() == 0:
                continue
            x = g[col].astype(float)
            r[f"{name}_frac_finite"] = float(np.isfinite(x).mean())
            xf = x[np.isfinite(x)]
            r[f"{name}_mean"] = xf.mean() if len(xf) else np.nan
            r[f"{name}_ci_lo"], r[f"{name}_ci_hi"] = ci(xf)
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    if glob.glob(f"{R}/nsweep/*.csv"):
        ns = load(["nsweep"])
        d = load(["nsweep", "synth"])
        d = d[d.D == 5]
        d = d[d.family_noise.isin(ns.family_noise.unique()) & d.dataset.isin(ns.dataset.unique())]
        summarise(d, ["dataset", "family_noise", "D", "regime", "het", "n_cal"]).to_csv(f"{OUT}/sweep_n_synth.csv", index=False)
    if glob.glob(f"{R}/epsweep/*.csv"):
        d = load(["epsweep", "synth"])
        d = d[d.family_noise == "mult"]
        eps = d.src.str.extract(r"_eps([0-9.e+-]+)\.csv")[0].astype(float)
        d["eps"] = eps.fillna(1e-3)
        summarise(d, ["dataset", "family_noise", "D", "regime", "het", "eps"]).to_csv(f"{OUT}/sweep_eps_synth.csv", index=False)


if __name__ == "__main__":
    main()
