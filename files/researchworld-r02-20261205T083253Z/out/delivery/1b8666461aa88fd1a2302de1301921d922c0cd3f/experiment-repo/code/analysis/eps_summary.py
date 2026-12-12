"""C3: sensitivity of the conclusions to the zero-replacement constant eps. Synthetic count-rounded cells (exact zeros): same seeds, first R replicates of
results/synth/<cell> (eps=1e-3) vs results/synth_eps/<cell>_eps<e>; real data: results/real_gap_cifar10h_ep16[_eps<e>], snli/mnli roberta.
Output results/eps_sensitivity_synth.csv (worst-slice net gap by method, scheme, eps with SE over replicates; marginal coverage) and results/eps_sensitivity_real.csv."""
import os, glob, json
import numpy as np, pandas as pd
rows = []
for cell in ("count20", "count50"):
    R = None; parts = []
    for e, pre in [("1e-3", f"results/synth/{cell}")] + [(os.path.basename(f)[len(cell) + 4:-9], f[:-9]) for f in sorted(glob.glob(f"results/synth_eps/{cell}_eps*_cfg.json"))]:
        j = json.load(open(pre + "_cfg.json")); R = R or json.load(open(sorted(glob.glob(f"results/synth_eps/{cell}_eps*_cfg.json"))[0]))["reps"]
        gp = pd.read_parquet(pre + "_gap.parquet"); cv = pd.read_parquet(pre + "_cov.parquet")
        gp = gp[gp.rep < R]; cv = cv[cv.rep < R]; gp["net"] = gp.G - gp.G_null_mean
        for (m, sch), d in gp.groupby(["method", "scheme"]):
            c = cv[cv.method == m]["cov"]
            rows.append(dict(cell=cell, eps=e, method=m, scheme=sch, reps=R, net_gap=d.net.mean(), net_gap_se=d.net.std(ddof=1) / np.sqrt(len(d)), cov=c.mean(), cov_se=c.std(ddof=1) / np.sqrt(len(c))))
pd.DataFrame(rows).to_csv("results/eps_sensitivity_synth.csv", index=False)
rr = []
for f in sorted(glob.glob("results/real_gap_*.csv")):
    nm = os.path.basename(f)[9:-4]
    if "eps" not in nm and nm not in ("cifar10h_ep16", "snli_roberta", "mnli_roberta"): continue
    base, _, e = nm.partition("_eps"); d = pd.read_csv(f); d["real"] = base; d["eps"] = e or "1e-3"; rr.append(d)
pd.concat(rr).to_csv("results/eps_sensitivity_real.csv", index=False)
