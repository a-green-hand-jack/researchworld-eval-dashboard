"""Tidy tables for Track R on real data (CIFAR-10H, 20 Newsgroups topics), the zero-replacement sweep and Track C.
  python code/scripts/aggregate_real.py -> results/tidy/real_*.csv, eps_sweep.csv, trackc_*.csv  (see results/tidy/README.md)
No oracle exists on real data: efficiency is the median over 40 test points per split of the log-volume of the region
(Lebesgue: dx1..dx_{D-1}; Aitchison-truncated: lambda restricted to min y >= 1e-2; Aitchison: +inf when the region reaches the boundary)."""
import glob, os, re, sys
import numpy as np, pandas as pd
from scipy.stats import kendalltau
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import aggregate as AG
R, OUT, M = AG.R, AG.OUT, AG.M
rng = np.random.default_rng(1)
NEG = -1e6   # a -inf log-volume (region with zero estimated volume inside the truncation) is ranked last-best, ties kept
N_ALL = {"c10h": 10000, "20ng_K5": 4769, "20ng_K10": 4769}
N_TRAIN = {"c10h": 3000, "20ng_K5": 1500, "20ng_K10": 1500}


def load_real():
    rows = []
    for f in sorted(glob.glob(f"{R}/real/*.csv")):
        b = os.path.basename(f)
        d = pd.read_csv(f)
        if b.startswith("c10h"):
            ds = "c10h"
            setting = "CIFAR-10H, softmax of pretrained " + d.model[0]
        else:
            ds = f"20ng_K{int(d.K[0])}"
            setting = f"20 Newsgroups LDA topic proportions K={int(d.K[0])}, MLP on tf-idf SVD"
        d["dataset"] = ds + "_" + d.model[0]
        d["data"], d["setting"] = ds, setting
        d["has_volume"] = "logvolL" in d.columns and not b.endswith("_novol.csv")
        d["src"] = b
        d["n_test"] = N_ALL[ds] - N_TRAIN[ds] - d.n_cal
        rows.append(d)
    d = pd.concat(rows, ignore_index=True)
    d["method_label"] = d.method.map(M["label"])
    d["modifier"] = d.method.map(M["modifier"])
    d["ref_measure"] = d.method.map(M["ref_measure"])
    d["track"] = "R"
    d["family"] = d.method.map(M["family"])
    d["alpha"] = AG.ALPHA
    d = d.rename(columns={"seed": "seed_cal", "cov": "coverage"})
    bb = pd.DataFrame([AG.band_bounds(int(n), int(nt)) for n, nt in zip(d.n_cal, d.n_test)])
    for c in bb:
        d[c] = bb[c].values
    d["band_applies"] = ~d.method.str.endswith("_m")
    d["in_band99"] = np.where(d.band_applies, (d.coverage >= d.band_lo99) & (d.coverage <= d.band_hi99), np.nan)
    return d


def ci(x, fn=np.mean, B=2000):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 3:
        return np.nan, np.nan
    idx = rng.integers(0, len(x), size=(B, len(x)))
    return tuple(np.quantile(fn(x[idx], axis=1), [0.025, 0.975]))


def summarise(d):
    rows = []
    for (ds, nc, eps, meth), g in d.groupby(["dataset", "n_cal", "eps", "method"]):
        r = dict(dataset=ds, setting=g.setting.iloc[0], n_cal=nc, eps=eps, method=meth, method_label=g.method_label.iloc[0],
                 family=g.family.iloc[0], modifier=g.modifier.iloc[0], ref_measure=g.ref_measure.iloc[0], n_splits=len(g),
                 coverage_mean=g.coverage.mean(), coverage_ci_lo=ci(g.coverage)[0], coverage_ci_hi=ci(g.coverage)[1],
                 frac_splits_in_band99=g.in_band99.mean(), worst_gap_mean=g.worst_gap.mean(),
                 worst_gap_ci_lo=ci(g.worst_gap)[0], worst_gap_ci_hi=ci(g.worst_gap)[1])
        for k in ("minyhat", "entropy", "class"):
            r[f"gap_{k}_mean"] = g[f"gap_{k}"].mean()
        if g.has_volume.iloc[0]:
            for c in ("logvolL", "logvolAd"):
                x = g[c].replace(-np.inf, np.nan)
                r[f"{c}_mean_finite"] = x.mean()
                r[f"{c}_ci_lo"], r[f"{c}_ci_hi"] = ci(x)
                r[f"{c}_frac_neginf"] = float((g[c] == -np.inf).mean())
            r["frac_infA_mean"] = g.frac_infA.mean()
        rows.append(r)
    return pd.DataFrame(rows)


def rank_table(d):
    """Contrast (iii): per split, Kendall tau-b between the ranking of the methods by Lebesgue log-volume and by truncated-Aitchison
    log-volume (-inf = zero volume, ranked best, ties kept); the same for the matched-coverage subset is not defined without an oracle.
    Summary: mean tau over splits with a percentile bootstrap CI over splits."""
    v = d[d.has_volume].copy()
    rows = []
    for (ds, nc, eps), g in v.groupby(["dataset", "n_cal", "eps"]):
        for sd, gs in g.groupby("seed_cal"):
            for scope, mem in (("all methods", None), ("no modifier/external", ~gs.family.isin(["modifier", "external"]))):
                s = gs if mem is None else gs[mem]
                a = s.logvolL.replace(-np.inf, NEG)
                b = s.logvolAd.replace(-np.inf, NEG)
                ok = np.isfinite(a) & np.isfinite(b)
                if ok.sum() < 6:
                    continue
                tau = kendalltau(a[ok], b[ok])[0]
                la, lb = s.method[ok].values[np.argmin(a[ok].values)], s.method[ok].values[np.argmin(b[ok].values)]
                rows.append(dict(dataset=ds, n_cal=nc, eps=eps, seed_cal=sd, scope=scope, n_methods=int(ok.sum()),
                                 kendall_tau_lebesgue_vs_aitchison_trunc=tau, best_method_lebesgue=la, best_method_aitchison_trunc=lb,
                                 best_reversal=la != lb, best_family_reversal=M.loc[la, "family"] != M.loc[lb, "family"],
                                 frac_aitchison_trunc_neginf=float((s.logvolAd == -np.inf).mean())))
    rk = pd.DataFrame(rows)
    rk.to_csv(f"{OUT}/real_rank_splits.csv", index=False)
    out = []
    for (ds, nc, eps, scope), g in rk.groupby(["dataset", "n_cal", "eps", "scope"]):
        lo, hi = ci(g.kendall_tau_lebesgue_vs_aitchison_trunc)
        out.append(dict(dataset=ds, n_cal=nc, eps=eps, scope=scope, n_splits=len(g), n_methods=int(g.n_methods.median()),
                        tau_mean=g.kendall_tau_lebesgue_vs_aitchison_trunc.mean(), tau_ci_lo=lo, tau_ci_hi=hi,
                        tau_sd_over_splits=g.kendall_tau_lebesgue_vs_aitchison_trunc.std(),
                        frac_best_method_reversal=g.best_reversal.mean(), frac_best_family_reversal=g.best_family_reversal.mean(),
                        frac_aitchison_trunc_neginf=g.frac_aitchison_trunc_neginf.mean(),
                        primary="iii" if (ds.startswith("c10h_resnet20") and nc == 2000 and eps == 1e-3 and scope == "all methods") else "secondary"))
    pd.DataFrame(out).to_csv(f"{OUT}/real_rank.csv", index=False)


def trackc():
    f = f"{R}/trackc/trackc.csv"
    if not os.path.exists(f):
        return
    t = pd.read_csv(f)
    t["family"] = np.where(t.method.isin(["LAC", "L1", "Hel", "KL", "L2", "Linf"]), "metric (one-hot target)",
                  np.where(t.method.str.startswith("ilr"), "log-ratio (eps)", np.where(t.method.isin(["APS"]) | t.method.str.startswith("RAPS"), "APS/RAPS", "conditional (LAC)")))
    t.to_csv(f"{OUT}/trackc_runs.csv", index=False)
    rows = []
    lac = t[t.method == "LAC"].set_index(["model", "alpha", "n_cal", "seed"])
    for (mo, al, nc, me), g in t.groupby(["model", "alpha", "n_cal", "method"]):
        gi = g.set_index("seed")
        ref = lac.loc[(mo, al, nc)]
        r = dict(model=mo, acc=g.acc.iloc[0], alpha=al, n_cal=nc, method=me, family=g.family.iloc[0], n_splits=len(g))
        for c in ("cov", "size", "empty", "ssc_min", "cc_gap", "cc_mad", "frac_same_sets_as_LAC"):
            r[f"{c}_mean"] = g[c].mean()
            r[f"{c}_ci_lo"], r[f"{c}_ci_hi"] = ci(g[c])
        dd = (gi["size"] - ref["size"].reindex(gi.index)).values
        r["size_minus_LAC_mean"] = dd.mean()
        r["size_minus_LAC_ci_lo"], r["size_minus_LAC_ci_hi"] = ci(dd)
        ds_ = (gi["ssc_min"] - ref["ssc_min"].reindex(gi.index)).values
        r["ssc_min_minus_LAC_mean"] = np.nanmean(ds_)
        r["ssc_min_minus_LAC_ci_lo"], r["ssc_min_minus_LAC_ci_hi"] = ci(ds_)
        for c in ("ssc_1_1", "ssc_2_2", "ssc_3_4", "ssc_5_10", "frac_1_1", "frac_2_2", "frac_3_4", "frac_5_10"):
            r[f"{c}_mean"] = g[c].mean()
        rows.append(r)
    pd.DataFrame(rows).to_csv(f"{OUT}/trackc_summary.csv", index=False)


def main():
    d = load_real()
    keys = ["track", "dataset", "data", "setting", "model", "n_cal", "n_test", "alpha", "seed_cal", "family", "method", "method_label",
            "modifier", "eps", "ref_measure", "variant"]
    d[keys + ["coverage", "cov_rand", "frac_ties_cal", "band_lo99", "band_hi99", "band_lo95", "band_hi95", "band_mean", "band_applies", "in_band99"]
      ].to_csv(f"{OUT}/real_coverage.csv", index=False)
    v = d[d.has_volume]
    v[keys + ["logvolL", "logvolAd", "logvolA", "frac_infA", "logvolL_q25", "logvolL_q75"]].rename(
        columns={"logvolL": "log_vol_lebesgue", "logvolAd": "log_vol_aitchison_trunc", "logvolA": "log_vol_aitchison",
                 "logvolL_q25": "log_vol_lebesgue_q25", "logvolL_q75": "log_vol_lebesgue_q75"}).to_csv(f"{OUT}/real_volume.csv", index=False)
    d[keys + [c for c in d.columns if c.startswith(("mincov_", "gap_")) or c == "worst_gap"]].to_csv(f"{OUT}/real_strata.csv", index=False)
    S = summarise(d)
    S.to_csv(f"{OUT}/real_summary.csv", index=False)
    S[(S.dataset == "c10h_resnet20") & (S.n_cal == 2000)].to_csv(f"{OUT}/eps_sweep.csv", index=False)
    rank_table(d)
    trackc()
    print(S.groupby(["dataset", "n_cal", "eps"]).n_splits.max())


if __name__ == "__main__":
    main()
