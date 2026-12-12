"""Tidy tables from the raw run files.  python code/scripts/aggregate.py  -> results/tidy/*.csv  (documented in results/tidy/README.md)
Conventions (also in the README): Lebesgue measure = Lebesgue on the first D-1 coordinates; Aitchison measure
= Lebesgue in ILR coordinates z, so dy = sqrt(D) prod(y_i) dz and d(lambda) = dy / (sqrt(D) prod y_i); log volumes in nats."""
import glob, os, re, sys, itertools
import numpy as np, pandas as pd
from scipy.stats import betabinom, kendalltau
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from comp.dgp import DGP, Cell
from comp.scores import ALL, EXTRA, JAV, family as fam_code

R = os.path.join(HERE, "..", "..", "results")
OUT = os.path.join(R, "tidy")
os.makedirs(OUT, exist_ok=True)
ALPHA = 0.1


def read_raw(f):
    """Raw run file, with rows recomputed after the volume-estimator fix substituted: `results/<sub>_fix/<same name>` holds a rerun of
    the affected methods (dirL, dirL_h; Dirichlet samples with an exact zero coordinate gave NaN Lebesgue volumes); its rows replace the
    rows of the same (method, regime, het, seed) in the original file."""
    d = pd.read_csv(f)
    sub, name = os.path.basename(os.path.dirname(f)), os.path.basename(f)
    ff = os.path.join(os.path.dirname(os.path.dirname(f)), sub + "_fix", name)
    if os.path.exists(ff):
        x = pd.read_csv(ff)
        k = ["method", "regime", "het", "seed"]
        drop = d[k].merge(x[k].drop_duplicates(), on=k, how="left", indicator=True)["_merge"].eq("both").values
        d = pd.concat([d[~drop], x], ignore_index=True)
    return d
rng = np.random.default_rng(0)

# ------------------------------------------------------------------ method table
LABEL = {"L1": "L1 (TV)", "L2": "L2", "Linf": "Linf", "Hel": "Hellinger", "KL": "KL(y||yhat)", "ilrL2": "Aitchison (ILR-L2)",
         "ilrL1": "ILR-L1", "ilrLinf": "ILR-Linf", "alrL2": "ALR-L2", "mahal": "ILR-Mahalanobis (global ellipsoid)",
         "box": "ILR box (standardised)", "dirL": "Dirichlet-HPD @Lebesgue", "dirA": "Dirichlet-HPD @Aitchison",
         "lnL": "LogisticNormal-HPD @Lebesgue", "lnA": "LogisticNormal-HPD @Aitchison",
         "dirL_h": "Dirichlet-HPD @Lebesgue, dispersion model", "dirA_h": "Dirichlet-HPD @Aitchison, dispersion model",
         "lnL_h": "LogisticNormal-HPD @Lebesgue, dispersion model", "lnA_h": "LogisticNormal-HPD @Aitchison, dispersion model",
         "L2_n": "L2, dispersion-normalised", "ilrL2_n": "Aitchison, dispersion-normalised", "L2_m": "L2, Mondrian (min yhat terciles)",
         "ilrL2_m": "Aitchison, Mondrian (min yhat terciles)", "mahal_n": "ILR-Mahalanobis, local (Dheur-style local ellipsoid)",
         "L2_gcc": "L2, Gibbs-Cherian-Candes conditional threshold", "ilrL2_gcc": "Aitchison, Gibbs-Cherian-Candes conditional threshold",
         "jav_ws": "Wasserstein-1, ordinal class metric (Javanmardi et al.)", "jav_inner": "1 - <yhat, y> (Javanmardi et al.)"}


def method_row(m):
    f = {"metric": "metric", "logratio": "log-ratio", "density": "density", "modified": "modifier", "external": "external"}[fam_code(m)]
    mod = ("dispersion" if m.endswith("_n") or m.endswith("_h") else "mondrian" if m.endswith("_m")
           else "gcc" if m.endswith("_gcc") else "none")
    ext = m in ("mahal", "mahal_n") or m.endswith("_gcc") or m in JAV
    base = m.split("_")[0]
    return dict(method=m, label=LABEL[m], family=("external" if ext else f), family_code=fam_code(m), modifier=mod,
                ref_measure=(base[-1] if f == "density" else ""), density_noise_family=(base[:-1] if f == "density" else ""),
                external_baseline=ext)


METH = pd.DataFrame([method_row(m) for m in ALL + EXTRA + JAV])
METH.to_csv(f"{OUT}/methods.csv", index=False)
M = METH.set_index("method")


def decorate(df, track, dataset=None):
    df = df.copy()
    df["track"] = track
    for c in ("family", "modifier", "ref_measure", "label"):
        df[c if c != "label" else "method_label"] = df.method.map(M[c])
    df["family_code"] = df.method.map(M["family_code"])
    return df


# ------------------------------------------------------------------ synthetic cells
def cells_table(syn):
    rows = []
    for (fam, D, reg, het), g in syn.groupby(["family_noise", "D", "regime", "het"]):
        mins, mass = [], []
        for s in range(4):
            dgp = DGP(Cell(family=fam, D=int(D), regime=reg, het=float(het), seed=s))
            x = dgp.sample_x(4000, rng)
            mins.append(np.log10(dgp.mean(x).min(1)))
            y = dgp.sample_y(x[:2000], rng)
            mass.append((y.min(1) < 0.01).mean())
        rows.append(dict(dataset=f"{fam}_D{D}_{reg}_het{het}", noise_family=fam, D=int(D), regime=reg, het=het,
                         bp_log10_min_mean=float(np.median(np.concatenate(mins))), bp_mass_min_lt_1e2=float(np.mean(mass)),
                         has_oracle=fam != "mult", n_mean_functions=4))
    return pd.DataFrame(rows)


_BB = {}


def band_bounds(n_cal, n_test, alpha=ALPHA):
    if (n_cal, n_test, alpha) not in _BB:
        _BB[(n_cal, n_test, alpha)] = _band_bounds(n_cal, n_test, alpha)
    return _BB[(n_cal, n_test, alpha)]


def _band_bounds(n_cal, n_test, alpha=ALPHA):
    l = int(np.floor((n_cal + 1) * alpha))
    a, b = n_cal + 1 - l, l
    q = lambda p: betabinom.ppf(p, n_test, a, b) / n_test
    return dict(band_lo99=q(0.005), band_hi99=q(0.995), band_lo95=q(0.025), band_hi95=q(0.975), band_mean=a / (a + b))


def spec_label(noise, method):
    info = M.loc[method]
    if info.family_code != "density":
        return "n/a"
    return "matched" if info.density_noise_family == noise else "misspecified"


def load_synth():
    fs = sorted(glob.glob(f"{R}/synth/*.csv"))
    d = pd.concat([read_raw(f).assign(src=os.path.basename(f)) for f in fs], ignore_index=True)
    d["dataset"] = d.family_noise + "_D" + d.D.astype(str) + "_" + d.regime + "_het" + d.het.astype(str)
    return d


def boot_ci(x, B=2000, fn=np.mean):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 3:
        return (np.nan, np.nan)
    idx = rng.integers(0, len(x), size=(B, len(x)))
    v = fn(x[idx], axis=1)
    return tuple(np.quantile(v, [0.025, 0.975]))


def main():
    syn = load_synth()
    cells = cells_table(syn)
    cells.to_csv(f"{OUT}/cells.csv", index=False)
    cb = cells.set_index("dataset")
    # ------------------------------------------------ coverage.csv
    s = decorate(syn, "R")
    s["n_test"] = 20000
    s["alpha"] = ALPHA
    s["eps"] = np.where(s.family_noise == "mult", 1e-3, np.nan)
    bb = pd.DataFrame([band_bounds(int(n), 20000) for n in s.n_cal])
    for c in bb:
        s[c] = bb[c].values
    s["band_applies"] = ~s.method.str.endswith("_m")
    s["in_band99"] = np.where(s.band_applies, (s["cov"] >= s.band_lo99) & (s["cov"] <= s.band_hi99), np.nan)
    s["in_band95"] = np.where(s.band_applies, (s["cov"] >= s.band_lo95) & (s["cov"] <= s.band_hi95), np.nan)
    s["noise_family"] = s.family_noise
    sl = {(n, m): spec_label(n, m) for n in s.noise_family.unique() for m in s.method.unique()}
    s["spec"] = [sl[(n, m)] for n, m in zip(s.noise_family, s.method)]
    s = s.rename(columns={"seed": "seed_cal", "cov": "coverage"})
    s["seed_test"] = ""
    keys = ["track", "dataset", "noise_family", "D", "regime", "het", "n_cal", "alpha", "seed_cal", "seed_test", "family",
            "method", "method_label", "modifier", "eps", "ref_measure", "spec"]
    cov_cols = ["coverage", "n_test", "band_lo99", "band_hi99", "band_lo95", "band_hi95", "band_mean", "band_applies", "in_band99", "in_band95"]
    s[keys + cov_cols].to_csv(f"{OUT}/coverage_synth.csv", index=False)
    s_ = s
    # ------------------------------------------------ coverage_band.csv (K calibration redraws, fixed predictor)
    fb = sorted(glob.glob(f"{R}/band/*.csv"))
    if fb:
        b = pd.concat([pd.read_csv(f) for f in fb], ignore_index=True)
        b["dataset"] = b.family_noise + "_D" + b.D.astype(str) + "_" + b.regime + "_het" + b.het.astype(str)
        b = decorate(b, "R").rename(columns={"family_noise": "noise_family", "seed": "seed_cal"})
        b["n_test"] = 200000
        b["alpha"] = ALPHA
        b.to_csv(f"{OUT}/coverage_band.csv", index=False)
    # ------------------------------------------------ volume.csv
    v = s_[s_.noise_family != "mult"].copy()
    v = v.rename(columns={"logvolL": "log_vol_lebesgue", "logvolA": "log_vol_aitchison", "logvolAd": "log_vol_aitchison_trunc",
                          "oracle_logvol_L": "log_vol_oracle_lebesgue", "oracle_logvol_A": "log_vol_oracle_aitchison",
                          "regret_L": "regret_lebesgue", "regret_A": "regret_aitchison",
                          "regretM_L": "regret_matched_lebesgue", "regretM_A": "regret_matched_aitchison"})
    v["boundary_proximity_log10_min_mean"] = v.dataset.map(cb.bp_log10_min_mean)
    v["boundary_proximity_mass_lt_1e2"] = v.dataset.map(cb.bp_mass_min_lt_1e2)
    v["vol_method"] = np.where(v.family_code.isin(["metric"]), "radial MC (N=2000 directions)",
                       np.where(v.family_code == "density", "multiple importance sampling", "ILR: exact radial (A) / MIS (L)"))
    vcols = keys + ["log_vol_lebesgue", "log_vol_aitchison", "log_vol_aitchison_trunc", "frac_infA", "log_vol_oracle_lebesgue",
                    "log_vol_oracle_aitchison", "regret_lebesgue", "regret_aitchison", "regret_matched_lebesgue",
                    "regret_matched_aitchison", "frac_matched_ok", "condcov_mean", "condcov_min", "condcov_q10", "ess",
                    "boundary_proximity_log10_min_mean", "boundary_proximity_mass_lt_1e2", "vol_method"]
    v[[c for c in vcols if c in v.columns]].to_csv(f"{OUT}/volume_synth.csv", index=False)
    # ------------------------------------------------ strata.csv (worst stratum per stratification type)
    st = []
    for k in ("minyhat", "entropy", "x1", "class"):
        t = s_[keys + [f"mincov_{k}", f"gap_{k}"]].rename(columns={f"mincov_{k}": "min_stratum_coverage", f"gap_{k}": "gap"})
        t["strata_type"] = {"minyhat": "boundary proximity of yhat (terciles of min yhat)", "entropy": "entropy of yhat (terciles)",
                            "x1": "covariate x1 / dispersion driver (terciles)", "class": "argmax class"}[k]
        t["strata_code"] = k
        t["n_strata"] = 3
        st.append(t)
    st = pd.concat(st)
    st = st.merge(s_[keys + ["worst_gap"]], on=keys, how="left")
    st.to_csv(f"{OUT}/strata_synth.csv", index=False)
    # ------------------------------------------------ primary contrasts (i), (ii) and rank reversals
    primary_synth(s_, v, cells)
    headline_synth()
    fix_cost(s_)
    fix_cost_summary(s_)
    return s_


FAM_MEMBERS = {"metric": ["L1", "L2", "Linf", "Hel", "KL"], "log-ratio": ["ilrL2", "ilrL1", "ilrLinf", "alrL2", "mahal", "box"],
               "density": ["dirL", "dirA", "lnL", "lnA", "dirL_h", "dirA_h", "lnL_h", "lnA_h"],
               "modifier": ["L2_n", "ilrL2_n", "L2_m", "ilrL2_m"],
               "external": ["mahal_n", "L2_gcc", "ilrL2_gcc"]}


def crossfit_best(g, col, members):
    """g: rows (redraw x method) of one cell. Choose the best member of the family on one half of the redraws (by mean
    of `col`, +inf counted as +inf) and evaluate it on the other half, and vice versa (removes the winner's curse)."""
    seeds = np.sort(g.seed_cal.unique())
    half = {s: i % 2 for i, s in enumerate(seeds)}
    gg = g[g.method.isin(members)].copy()
    gg["h"] = gg.seed_cal.map(half)
    vals = []
    for h in (0, 1):
        sel = gg[gg.h == h].groupby("method")[col].apply(lambda x: np.mean(np.where(np.isfinite(x), x, 1e9)))
        if sel.empty:
            continue
        best = sel.idxmin()
        ev = gg[(gg.h != h) & (gg.method == best)].set_index("seed_cal")[col]
        vals.append(ev)
    return pd.concat(vals) if vals else pd.Series(dtype=float)


def primary_synth(s, v, cells):
    rows, rrows = [], []
    vv = v.rename(columns={"regret_lebesgue": "regL", "regret_aitchison": "regA", "regret_matched_lebesgue": "regML", "regret_matched_aitchison": "regMA"})
    for ds, g in vv.groupby("dataset"):
        info = cells.set_index("dataset").loc[ds]
        for meas, col in (("lebesgue", "regL"), ("aitchison", "regA"), ("lebesgue_matched", "regML"), ("aitchison_matched", "regMA")):
            for fam, mem in FAM_MEMBERS.items():
                ev = crossfit_best(g, col, mem)
                fin = ev[np.isfinite(ev)]
                lo, hi = boot_ci(fin.values)
                rows.append(dict(dataset=ds, noise_family=info.noise_family, D=info.D, regime=info.regime, het=info.het,
                                 family=fam, measure=meas, n_redraws=len(ev), frac_finite=len(fin) / max(len(ev), 1),
                                 regret_mean=fin.mean() if len(fin) else np.nan, regret_ci_lo=lo, regret_ci_hi=hi,
                                 regret_median=fin.median() if len(fin) else np.nan, selection="best member, cross-fitted over redraw halves"))
        # rank reversal: per redraw, Kendall tau between the method rankings by Lebesgue and by Aitchison regret
        for sd, gs in g.groupby("seed_cal"):
            gs = gs.set_index("method")
            for kind, (cL, cA) in {"nominal": ("regL", "regA"), "matched": ("regML", "regMA")}.items():
                a, b = gs[cL].replace([np.inf], 1e6), gs[cA].replace([np.inf], 1e6)
                ok = a.notna() & b.notna()
                if ok.sum() < 5:
                    continue
                tau = kendalltau(a[ok], b[ok])[0]
                bl, ba = a[ok].idxmin(), b[ok].idxmin()
                fl = {f: M.loc[a[ok][a[ok].index.isin(m)].idxmin(), "family"] if a[ok].index.isin(m).any() else "" for f, m in FAM_MEMBERS.items()}
                rrows.append(dict(track="R", dataset=ds, noise_family=info.noise_family, D=info.D, regime=info.regime, het=info.het,
                                  seed_cal=sd, regret_kind=kind, kendall_tau_lebesgue_vs_aitchison=tau, n_methods=int(ok.sum()),
                                  best_method_lebesgue=bl, best_method_aitchison=ba,
                                  best_family_lebesgue=M.loc[bl, "family"], best_family_aitchison=M.loc[ba, "family"],
                                  best_family_reversal=bool(M.loc[bl, "family"] != M.loc[ba, "family"]),
                                  best_method_reversal=bool(bl != ba)))
    pd.DataFrame(rows).to_csv(f"{OUT}/contrast_i_regret_synth.csv", index=False)
    # like-for-like with the real sets (real_rank.csv): tau-b between Lebesgue and *truncated* Aitchison (min y >= 1e-2) log-volume,
    # -inf (zero volume) ranked best. The oracle volume is common to all methods in a redraw, so for the nominal level this is also
    # the tau of the truncated-measure regrets. kinds: 'trunc' = all methods, 'trunc_core' = without modifier/external members.
    NEG = -1e6
    for ds, g in vv.groupby("dataset"):
        info = cells.set_index("dataset").loc[ds]
        for sd, gs in g.groupby("seed_cal"):
            gs = gs.set_index("method")
            for kind, mem in (("trunc", np.ones(len(gs), bool)), ("trunc_core", ~gs.family.isin(["modifier", "external"]).values)):
                s2 = gs[mem]
                a, b = s2.log_vol_lebesgue.replace(-np.inf, NEG), s2.log_vol_aitchison_trunc.replace(-np.inf, NEG)
                ok = np.isfinite(a) & np.isfinite(b)
                if ok.sum() < 6:
                    continue
                bl, ba = a[ok].idxmin(), b[ok].idxmin()
                rrows.append(dict(track="R", dataset=ds, noise_family=info.noise_family, D=info.D, regime=info.regime, het=info.het,
                                  seed_cal=sd, regret_kind=kind, kendall_tau_lebesgue_vs_aitchison=kendalltau(a[ok], b[ok])[0],
                                  n_methods=int(ok.sum()), best_method_lebesgue=bl, best_method_aitchison=ba,
                                  best_family_lebesgue=M.loc[bl, "family"], best_family_aitchison=M.loc[ba, "family"],
                                  best_family_reversal=bool(M.loc[bl, "family"] != M.loc[ba, "family"]),
                                  best_method_reversal=bool(bl != ba)))
    rk = pd.DataFrame(rrows)
    rk.to_csv(f"{OUT}/rank_synth.csv", index=False)
    # contrast (ii): worst-stratum gap per family (best member = smallest gap, cross-fitted)
    rows = []
    sg = s.rename(columns={"worst_gap": "wg"})
    for ds, g in sg.groupby("dataset"):
        info = cells.set_index("dataset").loc[ds]
        for fam, mem in FAM_MEMBERS.items():
            ev = crossfit_best(g, "wg", mem)
            lo, hi = boot_ci(ev.values)
            allm = g[g.method.isin(mem)].groupby("method").wg.mean()
            rows.append(dict(dataset=ds, noise_family=info.noise_family, D=info.D, regime=info.regime, het=info.het, family=fam,
                             n_redraws=len(ev), worst_gap_mean=ev.mean(), worst_gap_ci_lo=lo, worst_gap_ci_hi=hi,
                             worst_gap_family_min_method=allm.idxmin() if len(allm) else "", worst_gap_family_max=allm.max() if len(allm) else np.nan))
    pd.DataFrame(rows).to_csv(f"{OUT}/contrast_ii_gap_synth.csv", index=False)


PAIRS = [("L2", "L2_n"), ("L2", "L2_m"), ("ilrL2", "ilrL2_n"), ("ilrL2", "ilrL2_m"), ("dirL", "dirL_h"), ("lnL", "lnL_h"),
         ("dirA", "dirA_h"), ("lnA", "lnA_h"), ("L2", "L2_gcc"), ("ilrL2", "ilrL2_gcc"), ("ilrL2", "mahal_n")]


def fix_cost(s):
    """C3: change in worst-stratum gap (gain) and in log-volume regret (efficiency cost) when a score is fixed by dispersion
    normalisation / Mondrian / dispersion model / Gibbs-Cherian-Candes threshold / local ellipsoid.  Paired per redraw, per
    cell; bootstrap CI over redraws."""
    rows = []
    for ds, g in s.groupby("dataset"):
        for base, fix in PAIRS:
            a = g[g.method == base].set_index("seed_cal")
            b = g[g.method == fix].set_index("seed_cal")
            ix = a.index.intersection(b.index)
            if len(ix) < 3:
                continue
            r = dict(dataset=ds, noise_family=a.noise_family.iloc[0], D=a.D.iloc[0], regime=a.regime.iloc[0], het=a.het.iloc[0],
                     base=base, fixed=fix, n_redraws=len(ix))
            for name, col in (("worst_gap", "worst_gap"), ("regret_lebesgue", "regret_L"), ("regret_aitchison", "regret_A")):
                if col not in a:
                    continue
                d = (b.loc[ix, col] - a.loc[ix, col]).astype(float)
                d = d[np.isfinite(d)]
                r[f"d_{name}_mean"] = d.mean() if len(d) else np.nan
                r[f"d_{name}_ci_lo"], r[f"d_{name}_ci_hi"] = boot_ci(d.values)
                r[f"d_{name}_frac_finite"] = len(d) / len(ix)
            rows.append(r)
    pd.DataFrame(rows).to_csv(f"{OUT}/fix_cost_synth.csv", index=False)


def fix_cost_summary(s):
    """C3 summary on the 60 cells (D in {3,5}) where the dispersion fixes and both external baselines (Gibbs-Cherian-Candes
    threshold `_gcc`, local ILR ellipsoid `mahal_n`) were run: per score and heterogeneity, the median over cells of the cell-mean
    worst-stratum gap, of its paired change against the unfixed base score, and of the paired change in Lebesgue / Aitchison log-volume regret
    (cells with an oracle only; Aitchison: cells with finite regret in every redraw)."""
    f = pd.read_csv(f"{OUT}/fix_cost_synth.csv")
    ext = set(f[f.fixed == "L2_gcc"].dataset)
    f = f[f.dataset.isin(ext)]
    gap = s[s.dataset.isin(ext)].groupby(["dataset", "method"]).worst_gap.mean()
    # gap over the two stratifications inside the Gibbs-Cherian-Candes function class (terciles of min yhat, of the entropy of yhat)
    ing = s[s.dataset.isin(ext)].assign(g_in=lambda t: t[["gap_minyhat", "gap_entropy"]].max(axis=1)).groupby(["dataset", "method"]).g_in.mean()
    rows = []
    for (base, fixed), g in f.groupby(["base", "fixed"]):
        if fixed not in ("L2_n", "L2_m", "L2_gcc", "ilrL2_n", "ilrL2_m", "ilrL2_gcc", "mahal_n"):
            continue
        for het, h in list(g.groupby("het")) + [("all", g)]:
            ds = h.dataset
            gb = gap.loc[list(zip(ds, [base] * len(ds)))].values
            gf = gap.loc[list(zip(ds, [fixed] * len(ds)))].values
            ib = ing.loc[list(zip(ds, [base] * len(ds)))].values
            i_f = ing.loc[list(zip(ds, [fixed] * len(ds)))].values
            rl, ra = h.d_regret_lebesgue_mean.dropna(), h.d_regret_aitchison_mean[h.d_regret_aitchison_frac_finite == 1].dropna()
            rows.append(dict(base=base, fixed=fixed, het=het, n_cells=len(h), base_worst_gap_median=np.median(gb), fixed_worst_gap_median=np.median(gf),
                             d_worst_gap_median=np.median(gf - gb), d_worst_gap_q25=np.quantile(gf - gb, .25), d_worst_gap_q75=np.quantile(gf - gb, .75),
                             share_cells_gap_reduced=float(np.mean(gf < gb)),
                             base_gap_in_gcc_class_median=np.median(ib), fixed_gap_in_gcc_class_median=np.median(i_f), n_cells_regret=len(rl), d_regret_lebesgue_median=rl.median(),
                             d_regret_lebesgue_q25=rl.quantile(.25), d_regret_lebesgue_q75=rl.quantile(.75), n_cells_regret_aitchison=len(ra),
                             d_regret_aitchison_median=ra.median() if len(ra) else np.nan))
    pd.DataFrame(rows).to_csv(f"{OUT}/fix_cost_summary.csv", index=False)


def headline_synth():
    """Which family wins each cell (smallest cross-fitted mean regret) under each measure, and how often the winner differs
    between measures; cells are the unit, bootstrap over cells.  Families are the four of the Brief (external baselines are
    reported separately: they are run on the cells where their runs finished)."""
    c = pd.read_csv(f"{OUT}/contrast_i_regret_synth.csv")
    c = c[c.family.isin(["metric", "log-ratio", "density", "modifier"])]
    rows = []
    for meas in ("lebesgue", "aitchison", "lebesgue_matched", "aitchison_matched"):
        t = c[c.measure == meas].copy()
        t["r"] = t.regret_mean.where(t.frac_finite >= 0.5, np.inf)   # a family whose regret is infinite in most redraws cannot win
        for ds, g in t.groupby("dataset"):
            g = g.dropna(subset=["r"])
            w = g.loc[g.r.idxmin()]
            rows.append(dict(measure=meas, dataset=ds, noise_family=w.noise_family, D=w.D, regime=w.regime, het=w.het,
                             winner=w.family, winner_regret=w.r, runner_up_regret=np.sort(g.r.values)[1] if len(g) > 1 else np.nan))
    w = pd.DataFrame(rows)
    w.to_csv(f"{OUT}/winners_synth.csv", index=False)
    out = []
    for meas, g in w.groupby("measure"):
        for fam in ("metric", "log-ratio", "density", "modifier"):
            out.append(dict(measure=meas, family=fam, n_cells=len(g), cells_won=int((g.winner == fam).sum()), share_won=float((g.winner == fam).mean())))
    # truncated Aitchison measure (min y >= 1e-2, every volume finite): the winner is the family whose cross-fitted best member has
    # the smallest mean truncated log-volume.  The oracle region is common to all scores of a redraw, so the ordering of the
    # families by mean regret equals their ordering by mean log-volume and no truncated oracle volume is needed.  Zero volume
    # (log-volume -inf, density scores in boundary cells) is the best possible; it is counted as the smallest finite log-volume of
    # the cell (primary) and, as sensitivity, by the median over redraws and by dropping the zero-volume redraws.
    vol = pd.read_csv(f"{OUT}/volume_synth.csv", usecols=["dataset", "family", "method", "seed_cal", "log_vol_aitchison_trunc"])
    vol = vol[vol.family.isin(["metric", "log-ratio", "density", "modifier"]) | vol.method.isin(sum(FAM_MEMBERS.values(), []))]
    trows = []
    for ds, g in vol.groupby("dataset"):
        fin = g.log_vol_aitchison_trunc.replace(-np.inf, np.nan)
        floor = fin.min()
        for variant in ("primary", "median", "drop_zero"):
            gg = g.copy()
            gg["vT"] = gg.log_vol_aitchison_trunc
            gg["vT"] = gg.vT.replace(-np.inf, floor) if variant != "drop_zero" else gg.vT.replace(-np.inf, np.nan)
            res = {}
            for fam in ("metric", "log-ratio", "density", "modifier"):
                ev = crossfit_best(gg.dropna(subset=["vT"]), "vT", FAM_MEMBERS[fam])
                res[fam] = ev.median() if variant == "median" else ev.mean()
            win = min(res, key=lambda f: res[f] if np.isfinite(res[f]) else np.inf)
            trows.append(dict(variant=variant, dataset=ds, winner=win, n_zero_volume_rows=int((g.log_vol_aitchison_trunc == -np.inf).sum()), **{f"vol_{f}": v_ for f, v_ in res.items()}))
    tw = pd.DataFrame(trows)
    tw.to_csv(f"{OUT}/winners_synth_trunc.csv", index=False)
    lw = w[w.measure == "lebesgue"].set_index("dataset").winner
    for variant, g in tw.groupby("variant"):
        g = g.set_index("dataset")
        for fam in ("metric", "log-ratio", "density", "modifier"):
            ind = (g.winner == fam).values.astype(float)
            lo, hi = boot_ci(ind)
            out.append(dict(measure="aitchison_trunc" if variant == "primary" else f"aitchison_trunc[{variant}]", family=fam, n_cells=len(g),
                            cells_won=int(ind.sum()), share_won=float(ind.mean()), share_ci_lo=lo, share_ci_hi=hi))
        ok = lw.index.intersection(g.index)
        flip = (lw[ok] != g.winner[ok]).values
        lo, hi = boot_ci(flip.astype(float))
        out.append(dict(measure="lebesgue vs aitchison_trunc" if variant == "primary" else f"lebesgue vs aitchison_trunc[{variant}]",
                        family="winner differs between measures", n_cells=len(ok), cells_won=int(flip.sum()), share_won=float(flip.mean()),
                        share_ci_lo=lo, share_ci_hi=hi))
    a = w[w.measure == "lebesgue"].set_index("dataset").winner
    b = w[w.measure == "aitchison"].set_index("dataset").winner
    ok = a.index.intersection(b.index)
    flip = (a[ok] != b[ok]).values
    lo, hi = boot_ci(flip.astype(float))
    out.append(dict(measure="lebesgue vs aitchison", family="winner differs between measures", n_cells=len(ok), cells_won=int(flip.sum()),
                    share_won=float(flip.mean()), share_ci_lo=lo, share_ci_hi=hi))
    pd.DataFrame(out).to_csv(f"{OUT}/headline_synth.csv", index=False)


if __name__ == "__main__":
    main()
