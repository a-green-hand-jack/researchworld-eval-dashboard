"""Comparison with Javanmardi et al. (NeurIPS 2024, conformal credal sets) on a common target.
  python code/scripts/aggregate_jav.py -> results/tidy/javanmardi_synth.csv, javanmardi_contrast.csv, javanmardi_real.csv

Their score set (Table 1 of the paper) = TV, KL(lambda||g), first Wasserstein, 1 - <g, lambda>, and 1 - relative likelihood of a
second-order Dirichlet predictor.  In this study TV = L1 (half the L1 distance, same region), KL = KL, SO = dirL (level sets of the
Dirichlet density, i.e. the monotone transform 1 - f/f_max; Lebesgue reference measure), WS and Inner are the two extra scores
`jav_ws` (ordinal ground metric on the class index, as in their code) and `jav_inner`, run on the same (data, predictor, split) as
the main study with the same seeds, so the numbers are paired with the study's other methods.  Their efficiency measure (fraction of
the simplex inside the set) is the Lebesgue volume, so the Lebesgue log-volume regret is the comparable quantity."""
import glob, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import aggregate as AG
from aggregate import R, OUT, boot_ci, crossfit_best

JAVSET = {"L1": "TV (= L1)", "KL": "KL", "jav_ws": "Wasserstein-1 (ordinal)", "jav_inner": "1 - <g, y>", "dirL": "second-order (Dirichlet relative likelihood)"}
JAV_NEW = ["jav_ws", "jav_inner"]
N_TEST = 20000


def load_pair(main_glob, jav_glob):
    m = pd.concat([AG.read_raw(f) for f in sorted(glob.glob(main_glob))], ignore_index=True)
    j = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(jav_glob))], ignore_index=True)
    return m, j


def synth():
    m, j = load_pair(f"{R}/synth/*.csv", f"{R}/jav/*_D*.csv")
    for d in (m, j):
        d["dataset"] = d.family_noise + "_D" + d.D.astype(str) + "_" + d.regime + "_het" + d.het.astype(str)
    m = m.drop_duplicates(["dataset", "method", "seed"])
    j = j.drop_duplicates(["dataset", "method", "seed"])
    allm = pd.concat([m[~m.method.isin(JAV_NEW)], j], ignore_index=True)
    allm = allm.rename(columns={"seed": "seed_cal", "cov": "coverage", "regret_L": "regL"})
    # restrict to the redraws that exist for the Javanmardi members (pairing)
    have = j.groupby("dataset").seed.apply(set)
    allm = allm[allm.apply(lambda r: r.dataset in have.index and r.seed_cal in have[r.dataset], axis=1)]
    rows, crows = [], []
    for ds, g in allm.groupby("dataset"):
        info = g.iloc[0]
        n_red = g[g.method == "jav_ws"].seed_cal.nunique()
        lo99, hi99 = AG.band_bounds(int(info.n_cal), N_TEST)["band_lo99"], AG.band_bounds(int(info.n_cal), N_TEST)["band_hi99"]
        for meth in JAVSET:
            x = g[g.method == meth]
            if x.empty:
                continue
            fin = x.regL[np.isfinite(x.regL)] if "regL" in x and x.regL.notna().any() else pd.Series(dtype=float)
            rows.append(dict(dataset=ds, noise_family=info.family_noise, D=int(info.D), regime=info.regime, het=info.het, method=meth,
                             method_label=JAVSET[meth], n_redraws=len(x), coverage_mean=x.coverage.mean(),
                             frac_in_band99=float(((x.coverage >= lo99) & (x.coverage <= hi99)).mean()),
                             worst_gap_mean=x.worst_gap.mean(), worst_gap_ci_lo=boot_ci(x.worst_gap.values)[0], worst_gap_ci_hi=boot_ci(x.worst_gap.values)[1],
                             regret_lebesgue_mean=fin.mean() if len(fin) else np.nan,
                             regret_lebesgue_ci_lo=boot_ci(fin.values)[0] if len(fin) else np.nan,
                             regret_lebesgue_ci_hi=boot_ci(fin.values)[1] if len(fin) else np.nan,
                             log_vol_lebesgue_mean=x.logvolL.mean() if "logvolL" in x else np.nan,
                             condcov_mean=x.condcov_mean.mean() if "condcov_mean" in x else np.nan,
                             frac_infA=x.frac_infA.mean() if "frac_infA" in x else np.nan))
        # contrast: best of the Javanmardi set vs best of the study's methods (both cross-fitted over redraw halves)
        study = [t for t in g.method.unique() if t not in JAV_NEW and not t.endswith("_gcc")]
        for col, name in (("regL", "regret_lebesgue"), ("worst_gap", "worst_gap")):
            if col == "regL" and ("regL" not in g or not g.regL.notna().any()):
                continue
            a = crossfit_best(g.rename(columns={}), col, list(JAVSET))
            b = crossfit_best(g, col, study)
            ix = a.index.intersection(b.index)
            if len(ix) < 3:
                continue
            ok = np.isfinite(a.loc[ix].values) & np.isfinite(b.loc[ix].values)
            d = (a.loc[ix].values - b.loc[ix].values)[ok]
            best_j = g[g.method.isin(JAVSET)].groupby("method")[col].apply(lambda s: np.mean(np.where(np.isfinite(s), s, 1e9))).idxmin()
            best_s = g[g.method.isin(study)].groupby("method")[col].apply(lambda s: np.mean(np.where(np.isfinite(s), s, 1e9))).idxmin()
            crows.append(dict(dataset=ds, noise_family=info.family_noise, D=int(info.D), regime=info.regime, het=info.het, quantity=name,
                              n_redraws=len(ix), jav_best_crossfit_mean=float(np.mean(a.loc[ix].values[ok])),
                              study_best_crossfit_mean=float(np.mean(b.loc[ix].values[ok])), diff_mean=float(d.mean()),
                              diff_ci_lo=boot_ci(d)[0], diff_ci_hi=boot_ci(d)[1], jav_best_method=best_j, study_best_method=best_s,
                              n_study_methods=len(study)))
    pd.DataFrame(rows).to_csv(f"{OUT}/javanmardi_synth.csv", index=False)
    c = pd.DataFrame(crows)
    # summary rows over cells (cells are the unit)
    srows = []
    for q, g in c.groupby("quantity"):
        for key, gg in [("all cells", g)] + [(f"noise={n}", x) for n, x in g.groupby("noise_family")] + [(f"regime={n}", x) for n, x in g.groupby("regime")]:
            d = gg.diff_mean.values
            srows.append(dict(dataset=f"[{key}]", noise_family="", D=np.nan, regime="", het=np.nan, quantity=q, n_redraws=int(gg.n_redraws.sum()),
                              jav_best_crossfit_mean=gg.jav_best_crossfit_mean.mean(), study_best_crossfit_mean=gg.study_best_crossfit_mean.mean(),
                              diff_mean=d.mean(), diff_ci_lo=boot_ci(d)[0], diff_ci_hi=boot_ci(d)[1],
                              jav_best_method=gg.jav_best_method.value_counts().to_dict().__repr__(),
                              study_best_method=f"jav set better in {int((d < 0).sum())} of {len(d)} cells", n_study_methods=int(gg.n_study_methods.iloc[0])))
    pd.concat([c, pd.DataFrame(srows)], ignore_index=True).to_csv(f"{OUT}/javanmardi_contrast.csv", index=False)


def real():
    rows = []
    for tag, mg in (("c10h_resnet20", "c10h_resnet20_raw_nc2000_eps0.001.csv"), ("20ng_K5", "topics_K5_nc1000_eps0.001.csv"),
                    ("20ng_K10", "topics_K10_nc1000_eps0.001.csv")):
        fm, fj = f"{R}/real/{mg}", f"{R}/jav/{mg}"
        if not (os.path.exists(fm) and os.path.exists(fj)):
            continue
        m, j = pd.read_csv(fm), pd.read_csv(fj)
        allm = pd.concat([m[m.method.isin(list(JAVSET)) & ~m.method.isin(JAV_NEW)], j], ignore_index=True)
        allm = allm[allm.seed.isin(set(j.seed))]
        nt = (10000 - 3000 - 2000) if tag.startswith("c10h") else (4769 - 1500 - 1000)
        bb = AG.band_bounds(int(allm.n_cal.iloc[0]), nt)
        for meth, g in allm.groupby("method"):
            fin = g.logvolL[np.isfinite(g.logvolL)]
            finA = g.logvolAd[np.isfinite(g.logvolAd)]
            rows.append(dict(dataset=tag, method=meth, method_label=JAVSET[meth], n_splits=len(g), coverage_mean=g["cov"].mean(),
                             coverage_ci_lo=boot_ci(g["cov"].values)[0], coverage_ci_hi=boot_ci(g["cov"].values)[1],
                             frac_in_band99=float(((g["cov"] >= bb["band_lo99"]) & (g["cov"] <= bb["band_hi99"])).mean()),
                             worst_gap_mean=g.worst_gap.mean(), worst_gap_ci_lo=boot_ci(g.worst_gap.values)[0], worst_gap_ci_hi=boot_ci(g.worst_gap.values)[1],
                             log_vol_lebesgue_mean=fin.mean() if len(fin) else np.nan,
                             log_vol_lebesgue_ci_lo=boot_ci(fin.values)[0], log_vol_lebesgue_ci_hi=boot_ci(fin.values)[1],
                             log_vol_aitchison_trunc_mean=finA.mean() if len(finA) else np.nan,
                             frac_neginf_trunc=float((g.logvolAd == -np.inf).mean()), frac_infA=g.frac_infA.mean()))
    pd.DataFrame(rows).to_csv(f"{OUT}/javanmardi_real.csv", index=False)


if __name__ == "__main__":
    synth()
    real()
