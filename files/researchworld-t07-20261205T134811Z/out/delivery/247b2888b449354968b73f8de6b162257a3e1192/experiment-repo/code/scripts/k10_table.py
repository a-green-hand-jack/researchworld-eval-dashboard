"""K10 (second stage, exploratory; specified after the confirmation benchmarks were read): does a target-side PPI++-style lambda-hat on a stratified design match the better of
strat/mean and latent/pirt in every regime x budget cell, and does it remove the extrapolation penalty at 10%?
Estimator: strat design; est = ybar + lam * (fN - ybar + rcf) = ybar + lam * (fN - mean of the cross-fitted predictions on the target's own n answers); lam = (1 - tau) * clip(cov/var, 0, 1) + tau * n/N,
where cov/var are the weighted covariance of the answer and the cross-fitted prediction and the weighted variance of the cross-fitted prediction on the target's own sample (lam = n/N if var = 0);
lam = 0 is the plain mean of the design, lam = 1 the difference estimator. The form (PPI++ form `ppi`, or the Brief's residual-weight form `resid` = fN + lam * rcf, same lam) and tau in {0, .25, .5, .75, 1} (tau = 1 is no target-side estimation: resid_t1 is strat/pirt) are chosen on the development benchmarks (criterion below), then applied
once to the confirmation benchmarks.
  python code/scripts/k10_table.py dev      -> results/k10_dev_selection.csv, results/k10_choice.json, results/k10_dev.csv
  python code/scripts/k10_table.py confirm  -> results/k10_confirm.csv   (needs k10_choice.json; refuses to choose anything)
Criterion on development: mean over the 12 regime x budget pooled cells of  log MAE(ppi_tau) - min(log MAE(strat/mean), log MAE(latent/pirt))  (pooled over benchmarks by the paired log-ratio
pooling), smallest wins; the estimator is the one specified before it was seen on confirmation. Contrasts reported per cell: ppi vs strat/mean, ppi vs latent/pirt (log MAE ratio, negative = ppi better),
the pair "matches the better" = both upper limits below log 1.05; and, for the extrapolation penalty, ppi vs strat/mean at 10% in extrapolation."""
import argparse, glob, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from fewitems import pool as P
from fewitems.data import DEV, CONFIRM, OPENLLM, HELM
from fewitems.cells import REG

TAUS = [0.0, 0.25, 0.5, 0.75, 1.0]
ROLE = {**{b: "dev" for b in DEV}, **{b: "confirm" for b in CONFIRM}}; GROUP = {**{b: "openllm" for b in OPENLLM}, **{b: "helm" for b in HELM}}
ap = argparse.ArgumentParser()
ap.add_argument("which", choices=["dev", "confirm"]); ap.add_argument("--raw", default="results/k10_raw"); ap.add_argument("--targets", default="results/targets.parquet")
ap.add_argument("--B", type=int, default=500)
a = ap.parse_args()
benches = DEV if a.which == "dev" else CONFIRM
tg = pd.read_parquet(a.targets, columns=["benchmark", "regime", "target_id", "split", "family_id"])


def lam_of(cov, varf, n, N, tau):
    lh = np.where(varf > 1e-12, np.clip(cov / np.where(varf > 1e-12, varf, 1), 0, 1), n / N)
    return (1 - tau) * lh + tau * (n / N)


rows = []
for b in benches:
    for f in sorted(glob.glob(f"{a.raw}/{b}_[RXSF][0-9].npz")):
        z = np.load(f); m = json.loads(str(z["meta"])); reg = REG[m["regime"]]; N = m["N"]
        di = {d: i for i, d in enumerate(m["designs"])}
        for ai, (fr, n) in enumerate(zip(m["fracs"], m["ns"])):
            T = len(z["tgt"])
            def emit(method, d, arr):
                D = m["draws"][d]
                rows.append(pd.DataFrame(dict(benchmark=b, regime=reg, method=method, n_over_N=np.float32(fr), draw=np.repeat(np.arange(D, dtype=np.int16), T), split=m["sid"],
                                              target_id=np.tile(z["tgt"], D), true_acc=np.tile(z["truth"], D).astype(np.float32), pred_acc=arr[:D].reshape(-1).astype(np.float32))))
            s = di["strat"]; ybar, fN, rcf, cov, varf = (z[k][ai, s] for k in ("ybar", "fN", "rcf", "cov", "varf"))
            emit("strat/mean", "strat", ybar); emit("strat/pirt", "strat", z["pirt_cube"][ai, s]); emit("latent/pirt", "latent", z["pirt_cube"][ai, di["latent"]])
            emit("random/mean", "random", z["ybar"][ai, di["random"]])
            for tau in TAUS:
                lam = lam_of(cov, varf, n, N, tau)
                emit(f"strat/ppi_t{tau}", "strat", ybar + lam * (fN - ybar + rcf))  # PPI++ form: between the plain mean (lam = 0) and the difference estimator (lam = 1)
                emit(f"strat/resid_t{tau}", "strat", fN + lam * rcf)  # the Brief's residual-weight form: between the pure model (lam = 0), p-IRT (lam = n/N) and the difference estimator (lam = 1)
pc = pd.concat(rows, ignore_index=True)
pc = pc.merge(tg.assign(regime=tg.regime, split=tg.split.astype(int)), on=["benchmark", "regime", "target_id", "split"], how="left")
assert pc.family_id.notna().all()
pc["split"] = pc.split.astype(np.int16); pc["family_id"] = pc.family_id.astype(int)
pc["method"] = pc.method.astype(str)
# the stored cube predictions are reproduced (asserted when the replay ran); family ids are those of the per-case file
specs = []
FORMS = [f"{fm}_t{tau}" for fm in ("ppi", "resid") for tau in TAUS]
for v in FORMS:
    specs += [(f"strat/{v}", "strat/mean", f"{v}_vs_strat/mean"), (f"strat/{v}", "latent/pirt", f"{v}_vs_latent/pirt"), (f"strat/{v}", "random/mean", f"{v}_vs_random/mean"), (f"strat/{v}", "strat/pirt", f"{v}_vs_strat/pirt")]
specs += [("strat/mean", "random/mean", "strat/mean_vs_random/mean"), ("latent/pirt", "strat/mean", "latent/pirt_vs_strat/mean"), ("strat/pirt", "strat/mean", "strat/pirt_vs_strat/mean"), ("latent/pirt", "random/mean", "latent/pirt_vs_random/mean")]
d = P.paired_double(pc, specs, ROLE, GROUP, B=a.B)
d = d[(d.benchmark != "pooled") | (d.group == "all")].copy()
d["cell"] = np.where(d.benchmark == "pooled", "pooled", "benchmark")
cols = ["role", "contrast", "regime", "n_over_N", "cell", "benchmark", "estimate", "lo", "hi", "se", "k_benchmarks", "n_eff_targets", "n_families", "n_targets", "status", "tau2"]
d = d[cols]
Pl = d[d.cell == "pooled"]
assert len(Pl) == len(specs) * 12, (len(Pl), len(specs) * 12)
if a.which == "dev":
    # MAE of each estimator relative to the better of strat/mean and latent/pirt: log MAE(ppi) - min(log MAE(strat/mean), log MAE(latent/pirt)) = ppi vs random - min(strat/mean vs random, latent/pirt vs random)
    w = Pl.pivot_table(index=["regime", "n_over_N"], columns="contrast", values="estimate")
    sel = []
    for v in FORMS:
        base = np.minimum(w["strat/mean_vs_random/mean"], w["latent/pirt_vs_random/mean"])  # log MAE of the better of strat/mean and latent/pirt, relative to random/mean
        sel.append(dict(variant=v, mean_log_ratio_vs_better=float((w[f"{v}_vs_random/mean"] - base).mean()), worst_cell=float((w[f"{v}_vs_random/mean"] - base).max()),
                        cells_worse_than_better=int(((w[f"{v}_vs_random/mean"] - base) > np.log(1.05)).sum())))
    sel = pd.DataFrame(sel); print(sel.to_string())
    v = sel.sort_values(["mean_log_ratio_vs_better", "variant"]).iloc[0].variant
    sel["chosen"] = sel.variant == v
    sel.to_csv("results/k10_dev_selection.csv", index=False); json.dump(dict(variant=v, criterion="smallest mean over the 12 development pooled cells of log MAE(variant) - min(log MAE(strat/mean), log MAE(latent/pirt))", variants=FORMS), open("results/k10_choice.json", "w"))
    d.to_csv("results/k10_dev.csv", index=False)
    print("chosen", v)
else:
    v = json.load(open("results/k10_choice.json"))["variant"]
    d = d[d.contrast.str.startswith(f"{v}_") | ~(d.contrast.str.startswith("ppi_") | d.contrast.str.startswith("resid_"))]
    d.to_csv("results/k10_confirm.csv", index=False)
    Pl = d[d.cell == "pooled"]
