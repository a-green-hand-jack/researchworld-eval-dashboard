"""Join of the per-instance non-additivity rho (src/nonadditivity.py) with the per-instance noise of the estimators (instance_metrics.csv):
per cell and budget, medians of sd_rel (rerun SD of phi_hat over ||phi*||) for kernel (l1_reg=False) and the unbiased estimator, their ratio, and Spearman
correlations of rho with log sd_rel(kernel) and with log ratio. -> results/tables/nonadd_vs_sd.csv"""
import os, glob
import numpy as np, pandas as pd
from scipy.stats import spearmanr
T = os.path.join(os.path.dirname(__file__), "..", "results", "tables")
im = pd.read_csv(f"{T}/instance_metrics.csv", usecols=["dataset", "model", "mseed", "explainer", "budget", "inst", "k", "sd_rel", "r_k", "ref_method"])
im = im[(im.k == 3) & (im.ref_method != "unbiased_ref") & im.explainer.isin(["kernel", "unbiased"])]
rows = []
for f in sorted(glob.glob(f"{T}/nonadditivity_*.csv")):
    na = pd.read_csv(f)
    for (ds, mo, ms), g in na.groupby(["dataset", "model", "mseed"]):
        c = im[(im.dataset == ds) & (im.model == mo) & (im.mseed == ms)]
        if c.empty: c = im[(im.dataset == ds) & (im.model == mo.replace("_logit", "")) & (im.mseed == ms)] if False else c
        for b, cb in c.groupby("budget"):
            k = cb[cb.explainer == "kernel"].groupby("inst").sd_rel.mean(); u = cb[cb.explainer == "unbiased"].groupby("inst").sd_rel.mean()
            j = pd.concat([g.set_index("inst").rho, k.rename("sd_k"), u.rename("sd_u")], axis=1).dropna()
            if len(j) < 8 or b < 160: continue
            ratio = j.sd_u / j.sd_k
            rows.append(dict(dataset=ds, model=mo, mseed=ms, budget=int(b), n_inst=len(j), rho_median=g.rho.median(), rho_q10=g.rho.quantile(.1), rho_q90=g.rho.quantile(.9),
                             sd_rel_kernel_med=j.sd_k.median(), sd_rel_unbiased_med=j.sd_u.median(), sd_ratio_unb_over_kernel_med=ratio.median(),
                             spearman_rho_vs_sd_kernel=spearmanr(j.rho, j.sd_k)[0] if j.rho.nunique() > 1 else np.nan,
                             spearman_rho_vs_sd_ratio=spearmanr(j.rho, ratio)[0] if j.rho.nunique() > 1 else np.nan))
R = pd.DataFrame(rows); R.to_csv(f"{T}/nonadd_vs_sd.csv", index=False); pd.set_option("display.width", 250); print(R.round(4).to_string())
