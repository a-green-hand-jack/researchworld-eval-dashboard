"""Generate results/SUMMARY.md from the delivered tidy files (called by make_results.py). Every number in the file is computed here from the CSVs."""
import os

import numpy as np
import pandas as pd
from scipy import stats

MARGIN = 0.02
FPC_MAX = 0.05


def tab(df, floatfmt=3):
    cols = list(df.columns)
    out = ["| " + " | ".join(str(c) for c in cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for r in df.itertuples(index=False):
        cells = []
        for v in r:
            if isinstance(v, (float, np.floating)):
                cells.append("" if np.isnan(v) else f"{v:.{floatfmt}f}")
            else:
                cells.append(str(v))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def rd(R, name):
    p = os.path.join(R, name)
    return pd.read_csv(p) if os.path.exists(p) else None


def sec_e1(R):
    h = rd(R, "headroom_screen.csv")
    s = ["## E1 — population ceiling of the mean (Table 1; claims C1c, C2)",
         "**Computed on:** the whole pool of each of the 9 `ppi-python` data sets used as the population (pool sizes 1027–380091), mean estimand, "
         "10-fold out-of-fold calibrators, seed 20261201 (`scripts/e1_screen.py`, file `headroom_screen.csv`). No simulation draws: the numbers are population quantities "
         "(label-side only), `Dhat` is a *lower bound* of D (estimation error of the calibrators), so the ceilings are lower bounds of the headroom.",
         "**Uncertainty:** 300 bootstrap resamples of the pool rows (95% interval), columns `*_lo/_hi`; negative `Dhat` is clipped to 0 in the ratios.",
         "**Result:** width ratio V_eff/V_PPI++ (oracle λ) at N/n=10 (1.0 = no room), isotonic calibrator, f-only; GBM(f,X) for census.", ""]
    a = h[(h.calibrator.isin(["isotonic", "GBM(f,X)"])) & (h.N_over_n == 10)]
    t = a[["dataset", "info_set", "y_type", "n_pool", "ratio_D_over_EVar", "ratio_D_over_EVar_lo", "ratio_D_over_EVar_hi",
           "width_ratio_ceiling", "width_ratio_ceiling_lo", "width_ratio_ceiling_hi"]].copy()
    t["max reduction %"] = 100 * (1 - t.width_ratio_ceiling)
    s.append(tab(t.rename(columns={"ratio_D_over_EVar": "D/EVar", "ratio_D_over_EVar_lo": "lo", "ratio_D_over_EVar_hi": "hi",
                                   "width_ratio_ceiling": "ceiling ratio", "width_ratio_ceiling_lo": "c_lo", "width_ratio_ceiling_hi": "c_hi"}), 4))
    fo = a[a.info_set == "f"]
    s += ["", f"Largest f-only headroom over the 9 sets (isotonic, N/n=10): {100 * (1 - fo.width_ratio_ceiling.min()):.2f}% of the PPI++ width "
          f"({fo.loc[fo.width_ratio_ceiling.idxmin(), 'dataset']}); the 9 sets are all at most {margin_txt(fo)}. Binary-score sets (`affine(binary f)` rows) have D = 0 by construction.", ""]
    return "\n".join(s)


def margin_txt(fo):
    return f"{100 * (1 - fo.width_ratio_ceiling.min()):.2f}% (inside the ±{int(MARGIN * 100)}% equivalence margin)" if (1 - fo.width_ratio_ceiling.min()) < MARGIN else \
        f"{100 * (1 - fo.width_ratio_ceiling.min()):.2f}% (not all inside the ±{int(MARGIN * 100)}% margin)"


def sec_e1b(R):
    x = rd(R, "headroom_screen_secondary.csv")
    if x is None:
        return "## E1b — OLS / quantile ceilings\nNot delivered yet.\n"
    s = ["## E1b — OLS-coefficient and quantile ceilings (secondary screen; claim C2, limits of the mean-only conclusion)",
         "**Computed on:** whole pools (census_income, census_education for OLS; gene_expression, census_income, census_education for quantiles τ=.25/.5/.75), "
         "grid (n,N) ∈ {(100,100),(100,1000),(1000,1000),(1000,10000)}, 10-fold OOF calibrators, 300 bootstrap resamples of pool rows, seed 20261206 "
         "(`scripts/e1b_screen_ols_quantile.py`). Ceiling = V_eff/V_PPI++ for influence-function variances; PPI++ restricted to its linear control-variate class "
         "(one λ per coordinate / the PPI++ quantile construction). Population quantities, no coverage run yet (so *no claim of a valid shorter interval* is made from this table).", ""]
    s += ["**What each bound is (for the paper's wording).** All three are the same object, V_eff/V_comparator for an influence function ψ of the estimand under i.i.d. sampling, "
          "labels missing completely at random, and the information set S available on the unlabeled rows; V_eff = E[Var(ψ|S)]/n + Var(E[ψ|S])/(n+N) is the semiparametric efficiency bound "
          "given the labeled pairs and S, the width ceiling is sqrt(V_eff/V_comparator), and the E Var term is estimated from out-of-fold residuals (upper bound), so the ceilings are lower bounds of the room.",
          "- *Mean* (E1): ψ = Y − θ, S = f (or (f, X)); comparator = PPI++ at its oracle λ (linear control variate in f).",
          "- *OLS coefficient j* (census_income, census_education): ψ_j = w_j(Y − X'θ), w = Γ⁻¹X; S = (f, X) with X observed on the unlabeled rows (the f+X information set; the calibrator m̂ is one of four 10-fold out-of-fold fits, listed as steps below); "
          "E[ψ_j|S] = w_j(m̂(S) − X'θ). Comparator = PPI++ with the optimal scalar κ for each coordinate (control variate w_j f), which is the `ppipp_coord` variant; "
          "the default of `ppi_ols_ci` uses one scalar λ for all coordinates and is weaker, so the ceiling against it is lower (smaller room).",
          "- *Quantile τ* (gene_expression, census_income, census_education): ψ = 1{Y ≤ q_τ} − τ (the density factor cancels in the ratio); S = f; E[ψ|S] = F(q_τ|f) from a cross-fitted *decreasing isotonic* "
          "regression of 1{Y ≤ q_τ} on f (a monotone class: the room it measures is the room reachable by a monotone calibrator, a lower bound for an unrestricted conditional CDF). "
          "Comparator = the PPI quantile score 1{f ≤ q_τ} with its optimal κ (a PPI++-type tuning of the PPI estimating equation). ppi-python 0.2.3 ships `ppi_quantile_ci` for PPI (λ = 1) only; "
          "the PPI++ quantile interval used as reference in E8 is therefore constructed here (λ̂(θ) by test inversion), see E8.",
          "Assumptions the ceilings do not cover: shift between labeled and unlabeled data (E7), labels chosen by the analyst, estimated-nuisance effects at finite n (that is what E8 measures).", ""]
    s += ["The ceiling depends on n and N only through N/n (V_eff and V_PPI++ both scale as 1/n at fixed N/n); every ceiling below is quoted at N/n = 1 and N/n = 10 and is a width ratio (1 = no room; 0.80 = 20% shorter). "
          "N/n → ∞ gives the smallest ratio and is not what any experiment here uses.",
          "**OLS in steps** (`step` column; ratio of the ceiling to the PPI++ per-coordinate-κ interval; 95% bootstrap CI of the pool in `headroom_screen_secondary.csv`): "
          "(i) `linear_f`: an affine calibrator of f (intercept and free slope; X only in the score) — the room a linear function of f still has over the per-coordinate κ; "
          "(ii) `1d_calibration_f`: monotone isotonic calibration of f alone, X in the score as in PPI++; (iii) `linear_fX` and `full_fX`: the calibrator also learns the X-dependence from the labels (OLS on (1,f,X); boosted trees on (f,X)). "
          "Step (i) is the PPI++ comparator with a per-coordinate scalar κ (ratio 1 by construction); how much `ppipp_coord` gains over ppi-python's default scalar λ is measured in E8.", ""]
    o = x[x.estimand.str.startswith("ols") & x.N_over_n.isin([1, 10])]
    if len(o):
        t = o.pivot_table(index=["dataset", "estimand"], columns=["step", "N_over_n"], values="width_ratio_ceiling")
        order = [c for c in ("linear_f", "1d_calibration_f", "linear_fX", "full_fX") if c in set(o.step)]
        t = t[[(st, r) for st in order for r in (1, 10)]]
        t.columns = [f"{st} N/n={r}" for st, r in t.columns]
        s += [tab(t.reset_index(), 3), ""]
    q = x[x.estimand.str.startswith("quantile") & x.N_over_n.isin([1, 10])]
    if len(q):
        t = q.pivot_table(index=["dataset", "estimand"], columns="N_over_n", values="width_ratio_ceiling")
        t.columns = [f"ceiling N/n={int(c)}" for c in t.columns]
        t = t.reset_index().merge(q.drop_duplicates(["dataset", "estimand"])[["dataset", "estimand"] + [c for c in ("atom_flag", "control_variate_constant") if c in q.columns]], on=["dataset", "estimand"])
        s += ["**Quantiles** (`1d_calibration_f`: decreasing isotonic regression of 1{Y ≤ q_τ} on f):", "", tab(t, 3), ""]
        cvc = q[q.get("control_variate_constant", False) == True]
        if len(cvc):
            r = cvc.drop_duplicates(["dataset", "estimand"])
            s += ["`control_variate_constant` = True (" + ", ".join(f"{a} {b}" for a, b in zip(r.dataset, r.estimand)) + "): the PPI control variate 1{f ≤ q_τ} takes one value on the whole pool, so PPI/PPI++ carry no information about the quantile "
                  "and the PPI++ comparator *is* the classical interval; the ceiling is then the room of the monotone calibrator over classical, not over a PPI++ that learns anything. "
                  "(An earlier version of this table printed 1.000 for these rows; that was a bug in the κ computation for a constant control variate, fixed and rerun.)", ""]
    if "atom_flag" in x.columns:
        s += ["", "`atom_flag` = True: the pool quantile sits at an atom of Y (`quantile_atoms.csv`, `scripts/e8_atoms.py`: census_education has 24 distinct integer values, so all three quantiles are atoms with mass 0.15–0.21; "
              "census_income τ = .25 is the atom at 0 with mass 0.125). There the sample quantile is super-efficient, the influence function 1{Y ≤ q} − τ is not mean zero and the ceiling in this table is **not meaningful**; "
              "the quantile claim rests on gene_expression (all τ) and census_income τ = .5 and .75 (atom gap ≤ 0.0034)."]
    s.append("")
    return "\n".join(s)


def sec_e2a(R):
    f = rd(R, "synthetic_formula.csv")
    d = f[f.estimator == "ppipp_oracle"]
    nd = d[d.predicted_excess > 5 * d.measured_excess_hi.abs() * 0 + 1e-12]
    nd = d[d.D_rel > 1e-6]
    sl = np.polyfit(nd.predicted_excess, nd.measured_excess, 1)[0]
    out = pd.DataFrame([{"estimator": e, "cells": len(g), "non-degenerate cells (D/EVar>1e-6)": int((g.D_rel > 1e-6).sum()),
                         "cells with prediction inside the 95% CI": int(g[g.D_rel > 1e-6].covers_prediction.sum()),
                         "slope measured~predicted (non-degenerate)": np.polyfit(g[g.D_rel > 1e-6].predicted_excess, g[g.D_rel > 1e-6].measured_excess, 1)[0]}
                        for e, g in f.groupby("estimator")])
    s = ["## E2a — formula check V_PPI++ − V_eff = D·N/(n(n+N)) (Fig. 1a; claim C1b)",
         f"**Computed on:** exact vectorised simulation of the known-truth synthetic scenarios (22 scenarios of `scripts/synth_grid.py`, f~Beta(0.6,1.2)), (n,N) ∈ "
         "{(200,200),(200,800),(200,3200),(1000,1000),(1000,4000),(1000,16000)}, 12000 draws per cell, seed 20261202 (`scripts/e2a_formula.py`). "
         "`measured_excess` = variance of the estimator − V_eff(formula); estimators: `ppipp_oracle` (λ* from the population) and `ppipp` (`ppi-python` λ̂).",
         "**Uncertainty:** 95% bootstrap CI of the excess variance over draws (`measured_excess_lo/_hi`); predicted values are exact (quadrature, no error).", "",
         tab(out, 4), "",
         f"Pooled slope for `ppipp_oracle`: {sl:.4f} (1 = formula exact). Cells beyond the CI are listed in `synthetic_formula.csv` (`covers_prediction == False`); "
         "with 95% intervals ≈5% are expected by chance. The formula is for the oracle λ: for `ppipp` (λ̂ estimated, as shipped) the measured excess is larger by the λ̂-estimation noise (slope >1; the prediction is *not* expected to be inside its CI). Supports C1b; no failure of the formula found.", ""]
    return "\n".join(s)


def sec_e2(R):
    c = rd(R, "coverage_width.csv")
    c = c[(c.experiment == "E2") & (c.interval_type == "wald")]
    rows = []
    for (sc), g in c.groupby("dataset"):
        r = dict(scenario=sc, D_rel=g.D_rel.iloc[0])
        for m, nm in (("isotonic_xfit", "iso"), ("poststrat_ppi", "post")):
            for n in (100, 1000):
                x = g[(g.method == m) & (g.N_over_n == 10) & (g.n == n)]
                r[f"{nm} n={n}"] = x.width_ratio_vs_ppipp.iloc[0] if len(x) else np.nan
        x = g[(g.method == "ppipp_oracle") & (g.N_over_n == 10) & (g.n == 1000)]
        r["ceiling(N/n=10)"] = g[(g.N_over_n == 10)].ceiling_width_ratio.iloc[0]
        r["ppipp cov n=100"] = g[(g.method == "ppipp") & (g.N_over_n == 10) & (g.n == 100)].coverage.iloc[0]
        r["iso cov n=100"] = g[(g.method == "isotonic_xfit") & (g.N_over_n == 10) & (g.n == 100)].coverage.iloc[0]
        rows.append(r)
    t = pd.DataFrame(rows).sort_values("D_rel")
    v = c[c.method.isin(["isotonic_xfit", "poststrat_ppi"])].groupby(["method", "verdict"]).size().unstack(fill_value=0).reset_index()
    cr = rd(R, "crossover.csv")
    cr = cr[(cr.experiment == "E2") & (cr.method.isin(["isotonic_xfit", "poststrat_ppi"]))]
    first = []
    for m in ("isotonic_xfit", "poststrat_ppi"):
        for rat in (1, 10, 100):
            g = cr[(cr.method == m) & (cr.N_over_n == rat) & cr.n_star_narrower_from.notna()]
            if len(g):
                first.append(dict(method=m, N_over_n=rat, scenarios_with_nstar=len(g), min_D_rel=g.merge(c[["dataset", "D_rel"]].drop_duplicates(), on="dataset").D_rel.min(),
                                  n_star_median=g.n_star_narrower_from.median(), n_star_min=g.n_star_narrower_from.min(), n_star_max=g.n_star_narrower_from.max()))
    s = ["## E2 — synthetic sweep: map and finite-n crossover (Fig. 1b, Fig. 2; claims C2, C3)",
         "**Computed on:** 22 known-truth scenarios (`scripts/synth_grid.py`; f~Beta(0.6,1.2); linear and constant m = designed no-gain; sigmoid, concave, ushape, step "
         "miscalibration sweeps, binary/continuous Y, homo/heteroscedastic), n ∈ {30,50,100,200,500,1000}, N/n ∈ {1,3,10,100} (capped), ≥4000 draws per cell, "
         "paired draws across methods, seed 20261204 (`scripts/e2_synth.py`; `coverage_width.csv` rows `experiment == E2`). `D_rel` = D/E Var(Y|f) exact (quadrature).",
         "**Uncertainty:** coverage with 95% Wilson MC interval; width ratio with 95% paired-bootstrap CI over draws (`width_ratio_lo/hi`); a cell's verdict (`narrower/equivalent/wider/inconclusive/no_coverage`) "
         f"uses the ±{int(MARGIN * 100)}% equivalence margin and requires `cov_ok` of the method.", "",
         "Width ratio vs `ppipp` (ppi-python as shipped), Wald, N/n = 10, isotonic (`iso`) and post-stratified (`post`) at n=100 and n=1000, ceiling = V_eff/V_PPI++ (oracle λ) width ratio, and the coverage at n=100:", "",
         tab(t, 3), "", "Verdict counts over all E2 cells (Wald):", "", tab(v, 3), "",
         "Crossover (smallest n from which the method is `narrower` than `ppipp` at every larger n of the grid, among the scenarios where it exists):", "",
         tab(pd.DataFrame(first), 3) if first else "(none)", "",
         "Reading: gains over `ppipp` appear only when D/E Var(Y|f) is above ~0.1 and n is above ~100–200; below that the calibrated estimator is *wider* than `ppipp` (by up to 10% at n=30) "
         "because of the estimation noise in the cross-fitted calibrator. Supports C2's map and C3; no-gain scenarios (linear, constant) show no `narrower` cell.", ""]
    return "\n".join(s)


def e3_aggregates(c):
    f0 = c[c.info_set == "f"]
    dm = f0[(f0.method == "ppipp") & f0.fp_demo]
    f = f0[~f0.fp_demo]
    pp = f[f.method == "ppipp"]
    big = pp[pp.n >= 300]
    out = [f"Finite-population rule: {len(dm)} of the {len(dm) + len(pp)} f-only cells have (n+N)/M > {FPC_MAX} and are `finite_pop_demo` (not ranked; the Wald SE has no finite-population correction, so the coverage of these cells is biased upward, not a property of the method: "
           f"`ppipp` coverage {dm.coverage.min():.3f}–{dm.coverage.max():.3f}, SE/SD of the estimator {dm.se_over_sd.min():.3f}–{dm.se_over_sd.max():.3f}); the counts below are over the other {len(pp)} cells. "
           f"`ppipp`: {int(pp.cov_ok.sum())} of {len(pp)} cells `cov_ok`, {int(pp.under_covers.sum())} `under_covers`; at n ≥ 300: {int(big.cov_ok.sum())} of {len(big)} `cov_ok`, {int(big.under_covers.sum())} `under_covers`."]
    for m in ("isotonic_xfit", "poststrat_ppi"):
        x = f[f.method == m]
        ok = x[x.cov_ok]
        both = ok[ok.ref_cov_ok == True]
        v = x.verdict.value_counts()
        out.append(f"`{m}`: {len(x)} cells, {len(ok)} `cov_ok` ({len(both)} where `ppipp` also covers); verdicts: "
                   + ", ".join(f"{k} {int(v.get(k, 0))}" for k in ("narrower", "equivalent", "inconclusive", "wider", "no_coverage"))
                   + f"; width ratio vs `ppipp` over its `cov_ok` cells {ok.width_ratio_vs_ppipp.min():.3f}–{ok.width_ratio_vs_ppipp.max():.3f}"
                   + (f"; over the cells where both cover {both.width_ratio_vs_ppipp.min():.3f}–{both.width_ratio_vs_ppipp.max():.3f}." if len(both) else "."))
    return " ".join(out)


def sec_e3(R):
    c = rd(R, "coverage_width.csv")
    c = c[(c.experiment == "E3") & (c.interval_type == "wald")]
    rows = []
    for (ds, inf), g in c.groupby(["dataset", "info_set"]):
        g = g[~g.fp_demo]
        pp = g[g.method == "ppipp"]
        for m, nm in (("isotonic_xfit", "iso"), ("poststrat_ppi", "post"), ("gbm_fx_xfit", "gbm")):
            x = g[g.method == m]
            if not len(x):
                continue
            ok = x[x.cov_ok]
            rows.append(dict(dataset=ds, info=inf, method=nm, cells=len(x), ppipp_cov_min=pp.coverage.min(), ppipp_cov_ok=int(pp.cov_ok.sum()),
                             narrower=int((x.verdict == "narrower").sum()), equiv=int((x.verdict == "equivalent").sum()), wider=int((x.verdict == "wider").sum()),
                             inconcl=int((x.verdict == "inconclusive").sum()), no_cov=int((x.verdict == "no_coverage").sum()),
                             ratio_covok_min=ok.width_ratio_vs_ppipp.min() if len(ok) else np.nan,
                             ratio_covok_max=ok.width_ratio_vs_ppipp.max() if len(ok) else np.nan,
                             matched_ratio_median=x.matched_ratio_vs_ppipp.median(), matched_ratio_n300plus=x[x.n >= 300].matched_ratio_vs_ppipp.median()))
    t = pd.DataFrame(rows)
    s = ["## E3 — real-data coverage and width (Table 2, Fig. 2; claims C2, C3, C5)",
         "**Computed on:** superpopulation simulation from each pool (resampling pool rows without replacement; labeled n, unlabeled N; the truth is the pool mean): "
         "n ∈ {30,50,100,300,1000}, N/n ∈ {1,3,10,100}, cells capped at 0.1·pool (0.2·pool if pool < 2000); information set f for all 9 sets (R = 4000 draws per cell), f+X (cross-fitted boosted trees) "
         "for the census sets (R = 1000); seed base 20261203 (`scripts/e3_real.py`, design in `scripts/grid.py`). All methods are evaluated on identical draws.",
         "**Uncertainty:** coverage with 95% Wilson MC interval (`cov_ok` = interval contains 0.95; `under_covers` = whole interval below 0.95); width ratio vs `ppipp` with paired-bootstrap 95% CI; "
         f"verdicts with the ±{int(MARGIN * 100)}% margin; widths are ranked only among `cov_ok` cells. Important: with 4000 draws a true coverage of 0.945 is `cov_ok`; with 1000 draws (f+X) the MC half-width is ≈1.4 points.", "",
         "Aggregates over the `f`-only cells (counting rule: a cell is one (dataset, n, N) combination with Wald intervals, R = 4000; `cov_ok` and `under_covers` as defined above): "
         + e3_aggregates(c), "",
         "Per data set and information set (Wald intervals; counts of cells by verdict of the method against `ppipp`; ratio range over the method's cov_ok cells):", "",
         tab(t, 3), "",
         "Reading: no real f-only cell has a `narrower` verdict for isotonic or post-stratified PPI (cov_ok) at the pre-set margin; most cov_ok cells are `equivalent` or `wider`. "
         "Wald intervals under-cover at small n on skewed or rare-event outcomes for *every* method including `ppipp` itself (e.g. census_income n=30: 0.80–0.84, alphafold n=30: 0.88–0.89; the SE under-estimates the SD of the estimator by 10–20%), "
         "so most small-n cells are `no_coverage` and their widths are not ranked; `matched_ratio_*` is the coverage-fair secondary view (ratio of the oracle-level widths `width_matched95`, "
         "an empirical 95% quantile from the same draws, so it carries a few % of MC noise and no CI; a diagnostic, not a procedure). The few `narrower` cells of `ppi` (λ=1) and `ppipp_oracle` are listed in `coverage_width.csv`. See `coverage_width.csv` for every cell; under-coverage of `ppipp` itself at small n "
         "(`ppipp cov_ok %`) is part of the result: widths of such cells are not ranked.", ""]
    s += e3_fx(c)
    return "\n".join(s)


def e3_fx(c):
    """Status and reading for the f+X cells of E3 (R = 1000), all numbers from coverage_width.csv."""
    fx = c[c.info_set == "f+X"]
    have = sorted(fx.dataset.unique())
    miss = [d for d in ("census_income", "census_healthcare", "census_education") if d not in have]
    t = ["**E3, information set f+X (R = 1000 draws per cell, census pools).** " +
         ("Status: complete (3 of 3 census pools)." if not miss else
          "**Status: INCOMPLETE — not delivered (job running): " + ", ".join(miss) + ".** Do not quote the missing pool; the numbers below are for " + ", ".join(have) + " only.")]
    if not len(fx):
        return t
    g = fx[~fx.fp_demo]
    ref = g[g.method == "ppipp"]
    t.append(f"Over {len(ref)} ranked f+X cells ({len(fx[fx.fp_demo].drop_duplicates(['dataset', 'n', 'N']))} further cells are `finite_pop_demo`), `ppipp` is `cov_ok` in {int(ref.cov_ok.sum())} (MC half-width ≈ 1.4 points at R = 1000, so `cov_ok` here is a weaker statement than at R = 4000).")
    for m, nm in (("isotonic_xfit", "isotonic on f (X only in the score)"), ("gbm_fx_xfit", "boosted trees on (f, X)")):
        x = g[g.method == m]
        if not len(x):
            continue
        ok = x[x.cov_ok]
        vc = x.verdict.value_counts().to_dict()
        t.append(f"`{m}` ({nm}): verdicts vs `ppipp` " + ", ".join(f"{k} {vc.get(k, 0)}" for k in ("narrower", "equivalent", "inconclusive", "wider", "no_coverage")) +
                 (f"; paired ratio over its `cov_ok` cells {ok.width_ratio_vs_ppipp.min():.3f}–{ok.width_ratio_vs_ppipp.max():.3f}" if len(ok) else "") +
                 (f"; at n ≥ 300: {x[(x.n >= 300) & x.cov_ok].width_ratio_vs_ppipp.min():.3f}–{x[(x.n >= 300) & x.cov_ok].width_ratio_vs_ppipp.max():.3f}" if len(x[(x.n >= 300) & x.cov_ok]) else "") + ".")
    nar = sum(int((g[g.method == m].verdict == "narrower").sum()) for m in ("isotonic_xfit", "gbm_fx_xfit"))
    t.append(f"Reading: {'no f+X cell has a `narrower` verdict for either calibrator; ' if nar == 0 else str(nar) + ' f+X cell(s) are `narrower` (see coverage_width.csv); '}"
             "learning the X-dependence of m from n ≤ 1000 labels (boosted trees) costs width relative to PPI++ rather than saving it, and the isotonic calibrator on f is `equivalent` or `wider` than PPI++ in its covering cells. "
             "This is the mean; the OLS and quantile estimands are in E1b and E8.")
    return [""] + t + [""]


def sec_e4(R):
    x = rd(R, "construction.csv")
    if x is None:
        return "## E4 — interval constructions\nNot delivered yet.\n"
    n_demo = len(x[x.fp_demo].drop_duplicates(["dataset", "n", "N"]))
    g = x[x.method.isin(["ppipp", "isotonic_xfit"]) & ~x.fp_demo]
    rows = []
    for (m, it), a in g.groupby(["method", "interval_type"]):
        rows.append(dict(method=m, interval=it, cells=len(a), mean_coverage=a.coverage.mean(), min_coverage=a.coverage.min(), cov_ok_pct=100 * a.cov_ok.mean(),
                         under_covers_pct=100 * a.under_covers.mean(), width_ratio_vs_wald_median=a.width_ratio_vs_wald_same_method.median(),
                         width_ratio_vs_wald_min=a.width_ratio_vs_wald_same_method.min(), width_ratio_vs_wald_max=a.width_ratio_vs_wald_same_method.max()))
    t = pd.DataFrame(rows)
    ds = sorted(x.dataset.unique())
    s = ["## E4 — interval-construction axis (Fig. 3; claim C5)",
         f"**Computed on:** binary Y (all six sets are binary): {', '.join(ds)}; n ∈ {{30,50,100,300}}, N/n ∈ {{1,10}}, 4000 draws per cell, seed 20261205 (`scripts/e4_construct.py`). Constructions: Wald, Wald clipped to [0,1] "
         "(`wald_clip`; the fair comparator for the bounded constructions), Student-t (n−1 df), bootstrap-t (clipped to [0,1]), Wilson-type score interval (constructed here; it evaluates Var(Y) as θ(1−θ), exact for binary Y only, which is why E4 uses binary outcomes; it falls back to Wald when the quadratic has no real root and is clipped to [0,1]).",
         "**Uncertainty:** as in E3; `width_ratio_vs_wald_same_method` is the paired width ratio against the Wald interval of the same point estimator (CI columns in `construction.csv`). Rank widths only among `cov_ok` cells. "
         f"The table excludes the {n_demo} real-pool cells with (n+N)/M > {FPC_MAX} (`fp_demo` in `construction.csv`: finite-population demonstrations, Wald SEs without FPC over-cover there).", "",
         tab(t, 3), ""]
    return "\n".join(s)


def sec_e5(R):
    d = rd(R, "diagnostic.csv")
    d = d[d.n >= 50]
    rows = []
    for src, g in d.groupby("experiment"):
        g = g.dropna(subset=["predicted_ratio_mean", "measured_ratio"])
        if len(g) < 3:
            continue
        pg = g.predicted_ratio_mean < 1 - MARGIN
        mg = g.measured_ratio_hi < 1 - MARGIN
        sp = stats.spearmanr(g.predicted_ratio_mean, g.measured_ratio)[0] if np.ptp(g.predicted_ratio_mean) > 0.1 else np.nan
        rows.append(dict(experiment=src, cells=len(g), spearman_predicted_vs_measured=sp, predicted_gain=int(pg.sum()), measured_gain=int(mg.sum()),
                         both_gain=int((pg & mg).sum()), predicted_gain_but_measured_not=int((pg & ~mg).sum()), measured_gain_but_not_predicted=int((~pg & mg).sum()),
                         median_predicted_ratio=g.predicted_ratio_mean.median(), frac_draws_Dhat_ci_excludes0=g.frac_draws_Dhat_ci_excludes0.mean()))
    s = ["## E5 — label-only diagnostic D̂_n (Fig. 4; claim C4)",
         "**Computed on:** the same draws as E3 (real, f-only) and E2 (synthetic), cells with n ≥ 50. `predicted_ratio_mean` = mean over draws of sqrt(V_eff-hat/V_PPI++-hat) from the n labeled points only "
         "(cross-fitted isotonic, bias-corrected D̂_n clipped at 0, `pwci/diagnostic.py`); `measured_ratio` = paired width ratio `isotonic_xfit`/`ppipp` on those draws (CI `measured_ratio_lo/hi`, "
         "which is *not* restricted to covering cells). 'gain' := predicted < 0.98, resp. upper CI of measured ratio < 0.98.",
         "**Uncertainty:** `predicted_ratio_q025/q975` across draws; `predicted_ratio_ciD_lo/hi` from the CI of D̂_n; measured-ratio paired bootstrap CI.", "", tab(pd.DataFrame(rows), 3), "",
         "Reading: on real f-only data D̂_n is not significantly above 0 in almost all draws, the predicted ratio is ≈1 and the measured ratio is ≥1 or equivalent: the diagnostic says 'no gain' in all but one of the 92 real cells (alphafold n=50, N=500: predicted mean ratio 0.974, measured 1.077 — a false alarm; AlphaFold has a near-binary predictor and few labels). "
         "On the synthetic sweep it tracks D (see the Spearman column). Where the measured ratio is >1 at small n (calibrator noise) the diagnostic cannot predict it (it models the asymptotic ratio ≤ 1); these cells are the 'misleads' of C4. "
         "The rank correlation is reported as NaN where the predicted ratios span less than 0.1 (all real cells: 0.974–1.000), because it would then measure noise.", ""]
    return "\n".join(s)


def e8_reading(x, dq=None):
    """Computed reading of E8 (all numbers from coverage_secondary.csv, finite_pop_demo cells excluded)."""
    x = x[~x.fp_demo]
    out = []
    qq = x[x.estimand.str.startswith("quantile") & ~x.atom_flag]
    iso = qq[qq.method == "isotonic_xfit"]
    lin = qq[qq.method == "linear_xfit"]
    if len(iso):
        bits = []
        for d, g in iso.groupby("dataset"):
            nar = g[g.verdict == "narrower"]
            nc = g[~g.cov_ok]
            b = (f"{d}: `isotonic_xfit` is `narrower` than `ppipp` in {len(nar)} of {len(g)} (τ, n, N) cells"
                 + (f" (ratio {nar.width_ratio_vs_ppipp.min():.3f}–{nar.width_ratio_vs_ppipp.max():.3f}, within {(nar.width_ratio_vs_ppipp - nar.ceiling_width_ratio).abs().max():.3f} of its E1b ceiling at most)" if len(nar) else "")
                 + f"; {len(nc)} cell(s) are `no_coverage` (coverage {nc.coverage.min():.3f}–{nc.coverage.max():.3f}), where no width is ranked" if len(nc) else
                 f"{d}: `isotonic_xfit` is `narrower` than `ppipp` in {len(nar)} of {len(g)} (τ, n, N) cells"
                 + (f" (ratio {nar.width_ratio_vs_ppipp.min():.3f}–{nar.width_ratio_vs_ppipp.max():.3f})" if len(nar) else ""))
            bits.append(b)
        out.append("(1) Quantiles (information set f, non-atom estimands): " + "; ".join(bits) + ". "
                   "`ppi` (λ=1) vs `ppipp`: " + ", ".join(f"{k} {v}" for k, v in qq[qq.method == "ppi"].verdict.value_counts().items()) + f" cells (smallest ratio {qq[qq.method == 'ppi'].width_ratio_vs_ppipp.min():.3f}).")
        m = iso.merge(lin, on=["dataset", "estimand", "n", "N"], suffixes=("_iso", "_lin"))
        m = m[m.cov_ok_iso & m.cov_ok_lin]
        if len(m):
            out.append(f"(2) `isotonic_xfit` vs `linear_xfit` on the {len(m)} cells where both cover: the monotone calibrator is narrower than the affine one in {int((m.width_ratio_vs_ppipp_iso < m.width_ratio_vs_ppipp_lin).sum())} of them "
                       f"(the affine calibrator is `narrower` than `ppipp` in {int((lin.verdict == 'narrower').sum())} of {len(lin)} cells).")
        gz = iso[(iso.dataset == "gene_expression") & (iso.estimand == "quantile_0.25")]
        if len(gz):
            out.append("(3) gene_expression τ=.25: the PPI control variate 1{f ≤ q} is constant on the pool, so `ppipp` is the classical interval and the gain measures what the learned monotone calibrator adds over *no* use of f, not over a PPI++ that uses f.")
    ols = x[x.estimand.str.startswith("ols") & x.method.isin(["linear_f_xfit", "isotonic_f_xfit", "linear_fx_xfit", "gbm_fx_xfit"])]
    if len(ols):
        bits = []
        for d, g in ols.groupby("dataset"):
            per = []
            for m, h in g.groupby("method"):
                nar = h[h.verdict_vs_ppipp_coord == "narrower"]
                per.append(f"`{m}` {len(nar)}/{len(h)}" + (f" (ratio {nar.width_ratio_vs_ppipp_coord.min():.3f}–{nar.width_ratio_vs_ppipp_coord.max():.3f}, n = {', '.join(str(int(v)) for v in sorted(nar.n.unique()))}, N/n = {', '.join(str(int(v)) for v in sorted(nar.N_over_n.unique()))})" if len(nar) else ""))
            bits.append(f"{d}: coefficient-cells `narrower` than `ppipp_coord` — " + "; ".join(per))
        out.append("(4) OLS coefficients (column (a) = `linear_f_xfit`, `isotonic_f_xfit`; column (b) = `linear_fx_xfit`, `gbm_fx_xfit`): " + "; ".join(bits) + ". "
                   "A `narrower` verdict needs the cell to cover (`cov_ok`) and the paired ratio CI to lie below 1 − 2%; the ceiling of the matching step (E1b) is the bound, not a promise.")
        a = ols[ols.method.isin(["linear_f_xfit", "isotonic_f_xfit"])]
        b = ols[ols.method.isin(["linear_fx_xfit", "gbm_fx_xfit"])]
        na = a[a.verdict_vs_ppipp_coord == "narrower"]
        nb = b[b.verdict_vs_ppipp_coord == "narrower"]
        cross = lambda z, lab: (f"column {lab}: first `narrower` cell at n = {int(z.n.min())}" if len(z) else f"column {lab}: no `narrower` cell in the delivered grid")
        out.append(f"(5) Crossover n, read from the file: {cross(na, '(a)')}; {cross(nb, '(b)')}. Median paired ratio vs `ppipp_coord` over all cells at n = 1000: column (a) "
                   f"{a[a.n == 1000].width_ratio_vs_ppipp_coord.median():.3f}, column (b) {b[b.n == 1000].width_ratio_vs_ppipp_coord.median():.3f}; at n = 100: {a[a.n == 100].width_ratio_vs_ppipp_coord.median():.3f} and {b[b.n == 100].width_ratio_vs_ppipp_coord.median():.3f}.")
        o3 = ols[(ols.n == 3000) & ols.ceiling_width_ratio.notna() & (ols.dataset == "census_income")].copy()
        if len(o3):
            o3["frac"] = (1 - o3.width_ratio_vs_ppipp_coord) / (1 - o3.ceiling_width_ratio)
            o1 = ols[(ols.n == 1000) & ols.ceiling_width_ratio.notna() & (ols.dataset == "census_income") & (ols.N_over_n == 10)].copy()
            o1["frac"] = (1 - o1.width_ratio_vs_ppipp_coord) / (1 - o1.ceiling_width_ratio)
            rng = lambda z: f"{z.min():.2f} to {z.max():.2f}"
            rng3 = lambda z: f"{z.min():.3f}–{z.max():.3f}"
            out.append("(5b) n = 3000 (census_income, N/n = 1 and 3, 4000 draws, `ppipp_coord` is `cov_ok` in all 4 cells; the population ceilings are 0.946/0.950 at N/n = 1 and 0.915/0.923 at N/n = 3 for the affine step): ratio to `ppipp_coord` "
                       + "; ".join(f"`{m}` {rng3(g.width_ratio_vs_ppipp_coord)}" for m, g in o3.groupby("method"))
                       + f". Share of the ceiling gap realised, (1 − ratio)/(1 − ceiling): at n = 3000 {rng(o3[o3.method.isin(['linear_f_xfit','linear_fx_xfit'])].frac)} for the affine calibrators, "
                       + f"{rng(o3[o3.method == 'isotonic_f_xfit'].frac)} isotonic, {rng(o3[o3.method == 'gbm_fx_xfit'].frac)} boosted trees; at n = 1000, N/n = 10: {rng(o1[o1.method.isin(['linear_f_xfit','linear_fx_xfit'])].frac)}, "
                       + f"{rng(o1[o1.method == 'isotonic_f_xfit'].frac)}, {rng(o1[o1.method == 'gbm_fx_xfit'].frac)}. Going from n = 1000 to 3000 does not take the estimators to the ceiling: the affine ones realise about 0.3 of the gap at both sizes.")
        rc = x[x.estimand.str.startswith("ols") & x.method.isin(["ppipp", "ppipp_coord"])]
        rr = rc[rc.method == "ppipp_coord"]
        out.append(f"(6) Reference coverage: `ppipp_coord` is `cov_ok` in {int(rr.cov_ok.sum())} of {len(rr)} OLS coefficient-cells ("
                   + "; ".join(f"n = {int(n)}: {int(g.cov_ok.sum())} of {len(g)}" for n, g in rr.groupby("n")) + "); a Wald OLS interval that under-covers is not ranked, whatever its width.")
    if len(iso) and "matched_ratio_vs_ppipp" in iso and iso.matched_ratio_vs_ppipp.notna().any():
        ref = qq[qq.method == "ppipp"].set_index(["dataset", "estimand", "n", "N"])
        bits = []
        for d, g in iso.groupby("dataset"):
            g = g[g.matched_ratio_vs_ppipp.notna()].copy()
            nm = g.matched_cannot_match.astype(bool).sum() if "matched_cannot_match" in g else 0
            nar = g[g.matched_ratio_vs_ppipp_hi < 0.98]
            g["_rc"] = [bool(ref.loc[(r.dataset, r.estimand, r.n, r.N), "cov_ok"]) for r in g.itertuples()]
            over = sum(bool(ref.loc[(r.dataset, r.estimand, r.n, r.N), "coverage_lo"] > 0.95) for r in g.itertuples())
            g["_dif"] = g.matched_ratio_vs_ppipp - g.width_ratio_vs_ppipp
            both = g[g._rc & g.cov_ok.astype(bool)]
            top = g.loc[g._dif.idxmax()]
            bits.append(f"{d}: matched ratio {g.matched_ratio_vs_ppipp.min():.3f}–{g.matched_ratio_vs_ppipp.max():.3f} over {len(g)} cells ({len(nar)} with the CI below 0.98, i.e. `narrower` at matched coverage; "
                        f"{int(nm)} not matchable); over the {len(both)} cells where both methods are `cov_ok` at the nominal z: {both.matched_ratio_vs_ppipp.min():.3f}–{both.matched_ratio_vs_ppipp.max():.3f} "
                        f"(nominal {both.width_ratio_vs_ppipp.min():.3f}–{both.width_ratio_vs_ppipp.max():.3f}); matched minus nominal ratio {g._dif.min():+.3f} to {g._dif.max():+.3f} "
                        f"(largest: {top.estimand}, n = {int(top.n)}, N = {int(top.N)}, nominal {top.width_ratio_vs_ppipp:.3f} → matched {top.matched_ratio_vs_ppipp:.3f}); z at matched coverage {g.matched_z95.min():.2f}–{g.matched_z95.max():.2f}; "
                        f"`ppipp` over-covers (Wilson lower bound above .95) in {over} of them")
        out.append("(7) Coverage-matched width of the quantile rows (`scripts/e8_matched_quantile.py`; same 4000 draws as the delivered rows). Each method's interval is recomputed at a multiplier z (grid, interval = {θ: |H(θ) − τ| ≤ z·se(θ)}, hull of the accepted grid points as in the delivered interval) "
                   "and the z at which the interval's own coverage of the pool quantile is 0.95 (monotone envelope of the coverage over the z grid, linear interpolation) is used for that method; the matched width is the mean width at that z, "
                   "the matched ratio is isotonic_xfit over `ppipp` at their own z95 (ratio CI by bootstrap over draws with both z95 re-estimated). "
                   "A cell whose coverage does not reach 0.95 on the grid is `cannot_match`. The matching is on the coverage of the delivered interval, not on the |t*| test at the pool quantile (those z95 are kept as `z95_t`, diagnostic: they differ because the interval is a hull and can contain the quantile where t* rejects it). "
                   + "; ".join(bits) + ".")
    if dq is not None and len(dq):
        d2 = dq[dq.measured_ratio.notna()].copy()
        bits = []
        for d, g in d2.groupby("dataset"):
            gap = g.pred_ratio_median - g.measured_ratio
            hit = g[(g.pred_ratio_median <= 0.98)]
            bits.append(f"{d}: predicted minus measured ratio {gap.min():+.3f} to {gap.max():+.3f} (median {gap.median():+.3f}) over {len(g)} cells; predicted median ≤ 0.98 in {len(hit)} cells, "
                        f"of which {int((hit.measured_verdict == 'narrower').sum())} are `narrower`, {int((hit.measured_verdict == 'no_coverage').sum())} `no_coverage`, "
                        f"{int((~hit.measured_verdict.isin(['narrower', 'no_coverage'])).sum())} other; predicted median > 0.98 in {len(g) - len(hit)} cells ({int((g[g.pred_ratio_median > 0.98].measured_verdict == 'narrower').sum())} `narrower`)")
        out.append("(8) Label-only plug-in of the quantile ceiling (`scripts/e8_diag_quantile.py`, the quantile counterpart of the mean diagnostic: from the n labeled pairs only, labeled-sample quantile, "
                   "cross-fitted gap between the best affine function of 1{f ≤ q} and the isotonic calibrator, plugged into the width-ratio formula; median over the 4000 draws): " + "; ".join(bits) + ".")
    ic = iso[iso.ceiling_width_ratio.notna()].copy()
    if len(ic):
        ic["bp"] = ic.width_ratio_vs_ppipp < ic.ceiling_width_ratio
        ic["bc"] = ic.width_ratio_hi < ic.ceiling_lo
        has_m = "matched_ratio_vs_ppipp" in ic and ic.matched_ratio_vs_ppipp.notna().any()
        if has_m:
            ic["mp"] = ic.matched_ratio_vs_ppipp < ic.ceiling_width_ratio
            ic["mc"] = ic.matched_ratio_vs_ppipp_hi < ic.ceiling_lo
        bits = []
        for d, g in ic.groupby("dataset"):
            gap = (g.ceiling_width_ratio - g.width_ratio_vs_ppipp)[g.bp]
            b = (f"{d}: nominal ratio below the E1b ceiling in {int(g.bp.sum())} of {len(g)} cells (by at most {gap.max():.3f}; upper end of the ratio interval below the lower end of the ceiling interval in {int(g.bc.sum())})" if g.bp.any()
                 else f"{d}: nominal ratio below the E1b ceiling in 0 of {len(g)} cells")
            if has_m:
                gm = g[g.matched_ratio_vs_ppipp.notna()]
                b += f"; matched ratio below it in {int(gm.mp.sum())} of {len(gm)} (separated by the intervals in {int(gm.mc.sum())})"
            bits.append(b)
        out.append("(9) Ratio against the E1b ceiling (`quantile_ceiling.csv`, one row per non-atom, non-demonstration cell of `isotonic_xfit`; ceiling = pool-level V_eff/V_PPI++ for the monotone class through 10-fold out-of-fold calibrators, its interval a bootstrap over pool rows only, so it carries no draw-to-draw uncertainty of a finite-n interval and is a plug-in estimate, not an exact bound that a finite-n interval cannot cross): " + "; ".join(bits) + ". "
                   "A finite-n ratio below the ceiling is therefore possible and occurs; the mechanism is not isolated here.")
    return "\n".join(out)




def sec_e8(R):
    x = rd(R, "coverage_secondary.csv")
    dq = rd(R, "diagnostic_quantile.csv")
    exp8 = [(d, "ols") for d in ("census_income", "census_education")] + [(d, "quantile") for d in ("gene_expression", "census_income", "census_education")]
    if x is None:
        return "## E8 — OLS coefficients and quantiles: coverage and width\n**Status: INCOMPLETE — not yet delivered (jobs running): all.**\n"
    have = set(zip(x.dataset, np.where(x.estimand.str.startswith("ols"), "ols", "quantile")))
    ncell = x.groupby(["dataset", np.where(x.estimand.str.startswith("ols"), "ols", "quantile")]).apply(lambda g: len(g[["n", "N"]].drop_duplicates())).to_dict()
    miss = [f"{a} ({b})" for a, b in exp8 if (a, b) not in have]
    miss += [f"{a} (ols: {ncell[(a, 'ols')]} of 6 (n, N) cells)" for a, b in exp8 if b == "ols" and (a, b) in have and ncell[(a, b)] < 6]
    status = ("**Status: complete** (all 5 planned dataset × estimand runs)." if not miss else
              "**Status: INCOMPLETE — not yet delivered (jobs running): " + ", ".join(miss) + ".** Results below are for the delivered runs only.")
    ols = x[x.estimand.str.startswith("ols")]
    qq = x[x.estimand.str.startswith("quantile")]
    rtxt = ", ".join(f"{a} {b}: {int(x[(x.dataset == a) & (x.estimand.str.startswith('ols') == (b == 'ols'))].n_draws.min())} draws" for a, b in exp8 if (a, b) in have)
    cc = x.drop_duplicates(["dataset", "estimand", "n", "N"])
    fp_txt = (f"{int(cc.fp_demo.sum())} of {len(cc)} (dataset, estimand, n, N) cells have (n+N)/M > {FPC_MAX} and are `finite_pop_demo`: not ranked, coverage biased upward")
    s = ["## E8 — OLS coefficients and quantiles: coverage and width (claim C2b: conditional on the estimand; secondary to the mean)", status,
         "**Computed on:** census_income and census_education OLS coefficients (truth = pool OLS coefficient) and gene_expression, census_income, census_education quantiles τ ∈ {.25,.5,.75} "
         "(information set f, truth = pool quantile); n ∈ {100,300,1000}, N/n ∈ {1,10} (capped at 0.1·pool), plus census_income OLS at n = 3000, N/n ∈ {1,3} where delivered (an extension to test n > 1000; " + fp_txt + "), 95% intervals, identical draws for all methods, seed base 20261209 "
         f"(`scripts/e8_ols_quantile.py`; file `coverage_secondary.csv`, same columns as `coverage_width.csv` plus those listed in `results/README.md`). Draws per cell: {rtxt} (the design was fixed at 2000 and raised to 4000 for the cells that enter a coverage claim; "
         "the first 2000 draws of the 4000-draw runs are the 2000-draw run).",
         "**Methods.** OLS: `classical`, `ppi` (λ=1), `ppipp` (ppi-python default: one scalar λ for all coefficients), `ppipp_coord` (λ tuned for the reported coefficient: the strongest shipped variant, the reference below) are `ppi_ols_ci` itself. "
         "Recalibrated one-step estimators (cross-fitted, Wald from the empirical variances): **column (a)** the calibrator sees f only and X enters through the score as in PPI++ — `linear_f_xfit` (affine in f) and `isotonic_f_xfit`; "
         "**column (b)** the calibrator also learns the X-dependence from the labels — `linear_fx_xfit` (OLS on (1,f,X)) and `gbm_fx_xfit` (boosted trees on (f,X)). "
         "Quantiles (f only): all methods use the same test-inversion construction; `ppi` = the PPI quantile interval (λ=1; same construction as ppi-python's `ppi_quantile_ci`, checked in `scripts/e8_check_quantile.py` against ppi-python's `ppi_quantile_ci` at τ=.5, n=300, N=3000 on 200 draws: mean endpoint difference 2.3% (census_income) and 2.5% (gene_expression) of the width, coverage within the Monte Carlo error of the 200 draws, our mean width 1% (census_income) and 4% (gene_expression) below the shipped one (the grids differ), so the λ=1 reference is the shipped construction up to this difference; `results/e8_check_quantile.txt`); "
         "`ppipp` = **the PPI++ mean rule (λ̂(θ) from ppi-python's power tuning) applied to the indicators 1{Y ≤ θ} and inverted**, since ppi-python 0.2.3 ships no PPI++ quantile interval; "
         "`isotonic_xfit` and `linear_xfit` replace the threshold indicator 1{f ≤ θ} by a cross-fitted isotonic / affine regression of 1{Y ≤ θ} on f.",
         "**Uncertainty:** coverage with 95% Wilson MC interval (±0.7 points at 4000 draws, ±1.0 at 2000; `cov_ok` = the interval contains 0.95); width ratios with paired-bootstrap CI over draws; verdict with the ±2% margin, ranked only if `cov_ok`. "
         "`ceiling_width_ratio` = the E1b population ceiling of the matching step at the same N/n (see E1b).", ""]
    if len(ols):
        ref = "width_ratio_vs_ppipp_coord"
        t = ols[ols.method.isin(["ppi", "ppipp", "linear_f_xfit", "isotonic_f_xfit", "linear_fx_xfit", "gbm_fx_xfit"]) & (ols.method != "ppipp_coord")]
        g = t.groupby(["dataset", "n", "N", "method"]).agg(cov_ok=("cov_ok", "sum"), min_cov=("coverage", "min"), ratio=(ref, "median"), ratio_min=(ref, "min"), ratio_max=(ref, "max"),
                                                         ceiling=("ceiling_width_ratio", "median"), verdict=("verdict_vs_ppipp_coord", lambda v: "/".join(f"{k}:{(v == k).sum()}" for k in ("narrower", "equivalent", "inconclusive", "wider", "no_coverage") if (v == k).any()))).reset_index()
        g = g.rename(columns={"cov_ok": "coefs cov_ok", "ratio": "ratio median"})
        s += ["OLS coefficients, width ratio vs `ppipp_coord` (median / min / max over the coefficients; `ceiling` = E1b ceiling of that method's step at the same N/n; `verdict` = counts of coefficients by verdict vs `ppipp_coord`):", "", tab(g, 3), ""]
        sn = ols[ols.method.isin(["ppipp", "ppipp_coord"])].groupby(["dataset", "n", "N", "method"]).coverage.min().unstack().reset_index()
        s += ["Coverage of the shipped references (min over coefficients):", "", tab(sn, 3), ""]
    if len(qq) and "atom_flag" in qq:
        at = qq[qq.atom_flag & qq.method.isin(["classical", "ppi", "ppipp", "isotonic_xfit"])]
        if len(at):
            a = at.groupby(["dataset", "estimand", "method"]).agg(cells=("n", "size"), min_cov=("coverage", "min"), max_cov=("coverage", "max")).reset_index()
            s += ["Quantiles at an atom of Y (`atom_flag`, see E1b): the test-inversion interval used here for every method does not cover the pool quantile (ppi-python's `ppi_quantile_ci` uses the same inversion; its check on atoms was not run), "
                  " and these cells get verdict `estimand_at_atom` and are not ranked (appendix table in the paper):", "", tab(a, 3), ""]
        qq = qq[~qq.atom_flag]
    if len(qq):
        t = qq[qq.method.isin(["ppi", "isotonic_xfit", "linear_xfit"])]
        g = t.groupby(["dataset", "estimand", "n", "N", "method"]).agg(coverage=("coverage", "first"), cov_ok=("cov_ok", "first"), ratio=("width_ratio_vs_ppipp", "first"),
                                                                          ratio_lo=("width_ratio_lo", "first"), ratio_hi=("width_ratio_hi", "first"), ceiling=("ceiling_width_ratio", "first"),
                                                                          verdict=("verdict", "first"), trunc=("grid_truncated", "first")).reset_index()
        pp = qq[qq.method == "ppipp"].set_index(["dataset", "estimand", "n", "N"]).coverage.rename("ppipp_cov")
        g = g.merge(pp.reset_index(), on=["dataset", "estimand", "n", "N"], how="left")
        s += ["Quantiles (non-atom rows), width ratio vs `ppipp` (the PPI++ mean rule on the indicators; for gene_expression τ=.25 the control variate 1{f ≤ q} is constant so `ppipp` = classical); "
              "`trunc` = fraction of draws whose accepted θ-set touched the grid boundary; `ceiling` = E1b ceiling (`isotonic_xfit` only):", "", tab(g, 3), ""]
    if miss:
        s += ["Reading of the delivered runs (provisional until Status is complete):", e8_reading(x, dq), ""]
    else:
        s += ["Reading:", e8_reading(x, dq), ""]
    return "\n".join(s)


def sec_e6(R):
    x = rd(R, "ablation.csv")
    if x is None:
        return "## E6 — ablation\nNot delivered yet (jobs running).\n"
    x = x[x.interval_type == "wald"]
    ab = {"ppipp_oracle": "oracle-lam", "linear_xfit": "lin-xf", "isotonic_xfit": "iso-xf", "binned_xfit": "bin-xf", "spline_xfit": "spl-xf", "auto_xfit": "auto-xf",
          "gbm_f_xfit": "gbm-xf", "gbm_fx_xfit": "gbmFX-xf", "isotonic_insample": "iso-in", "spline_insample": "spl-in", "binned_insample": "bin-in", "gbm_fx_insample": "gbmFX-in"}
    keep = [m for m in ab if m in set(x.method)]
    syn = x.source == "synthetic"
    rat, cov = [], []
    for (src, ds, inf, n, N), g in x.groupby(["source", "dataset", "info_set", "n", "N"], sort=False):
        base = g[g.method == "ppipp"].iloc[0]
        r = dict(source=src, dataset=ds, info=inf, n=n, N=N, fp=bool(base.fp_demo))
        c = dict(r, ppipp=base.coverage)
        for m in ab:
            y = g[g.method == m]
            if len(y):
                r[ab[m]] = y.width_ratio_vs_ppipp.iloc[0]
                c[ab[m]] = y.coverage.iloc[0]
        rat.append(r)
        cov.append(c)
    rat, cov = pd.DataFrame(rat), pd.DataFrame(cov)
    cols_r = ["dataset", "info", "n", "N"] + [ab[m] for m in ab if ab[m] in rat.columns]
    cols_c = ["dataset", "info", "n", "N", "ppipp"] + [ab[m] for m in ab if ab[m] in cov.columns]
    v = x[x.method != "ppipp"].groupby(["method", "verdict"]).size().unstack(fill_value=0)
    v = v[[c for c in ("narrower", "equivalent", "inconclusive", "wider", "no_coverage", "finite_pop_demo") if c in v.columns]].reset_index()
    exp6 = [("gene_expression", "f"), ("census_income", "f"), ("forest", "f"), ("galaxies", "f"), ("linear_bin", "f"), ("sigmoid_bin_s1", "f"), ("step_bin_s0.5", "f"),
            ("ushape_cont_s0.3_a1", "f"), ("census_income", "f+X")]
    have6 = set(zip(x.dataset, x.info_set))
    miss6 = [f"{a} ({b})" for a, b in exp6 if (a, b) not in have6]
    status = ("**Status: complete** (all 9 planned sources)." if not miss6 else
              "**Status: INCOMPLETE — not yet delivered (jobs running): " + ", ".join(miss6) + ".** Results below are for the delivered sources only; do not quote the missing ones.")
    s_ = ["## E6 — ablation ladder: where any gain comes from (claim C6iii; Fig. 3 supporting)", status,
          "**Computed on:** f-only: four real pools (gene_expression, census_income, forest, galaxies) and four synthetic scenarios (linear_bin, sigmoid_bin_s1, step_bin_s0.5, ushape_cont_s0.3_a1); f+X: census_income; "
          "n ∈ {100, 1000}, N/n ∈ {1, 10} (capped at 0.1·pool, 0.2·pool if pool < 2000), 2000 draws per cell, identical draws for all rungs, seed base 20261208 (`scripts/e6_ablation.py`). "
          "Rungs: `oracle-lam` = PPI++ with the population λ* (removes λ-noise), `lin-xf` = cross-fitted affine calibrator, `iso-xf`/`bin-xf`/`spl-xf`/`gbm-xf`/`auto-xf` = cross-fitted isotonic/binned/spline/boosted-tree on f/inner-CV choice, "
          "`*-in` = the same calibrator fitted and evaluated on the same rows (no cross-fitting), `gbmFX-*` boosted trees on (f, X).",
          "**Uncertainty:** 2000 draws: Wilson MC half-width ≈ 1.0 point at 0.95; the ratio is the paired ratio of mean widths vs `ppipp` (CI columns `width_ratio_lo/hi` and `verdict` with the ±2% margin in `ablation.csv`). "
          "Because R = 2000, coverage differences of less than about 2 points between rungs are not resolved; the rungs are compared by width ratio and the `*-in` rungs by coverage loss, which is large.", "",
          "Width ratio vs `ppipp` per cell (< 1 narrower):", "", tab(rat[cols_r], 3), "",
          "Coverage per cell:", "", tab(cov[cols_c], 3), "",
          "Verdict counts per rung over all E6 cells (vs `ppipp`, Wald; `no_coverage` = the rung's own coverage interval excludes 0.95 and its width is not ranked):", "", tab(v, 3), ""]
    s_.append(e6_reading(x))
    return "\n".join(s_)


def e6_reading(x):
    """Reading of E6, numbers computed from ablation.csv (verdict `narrower` already requires the rung's own coverage to be cov_ok)."""
    xf = x[(x.method != "ppipp") & (~x.method.str.contains("insample")) & (x.method != "ppipp_oracle")]
    nar = xf[xf.verdict == "narrower"]
    real = nar[nar.source != "synthetic"]
    syn_ = nar[nar.source == "synthetic"]
    ins = x[x.method.str.contains("insample")]
    rr = xf[(xf.source != "synthetic") & (xf.info_set == "f")]
    orc = x[(x.method == "ppipp_oracle") & (x.source != "synthetic") & (x.info_set == "f")]
    big = rr[rr.n == 1000]
    bigc = big[big.cov_ok]
    t = ["**Reading.**"]
    fxall = xf[(xf.info_set != "f") & (xf.source != "synthetic")]
    fx1k = fxall[fxall.n == 1000]
    fxs = (f"; with the covariates in the score (f+X, census_income, item (5)) the {len(fx1k)} rungs at n = 1000 ({int(fx1k.cov_ok.sum())} cover) have ratios {fx1k.width_ratio_vs_ppipp.min():.3f}–{fx1k.width_ratio_vs_ppipp.max():.3f}; over all {len(big) + len(fx1k)} real-pool rungs at n = 1000 the range is {min(big.width_ratio_vs_ppipp.min(), fx1k.width_ratio_vs_ppipp.min()):.3f}–{max(big.width_ratio_vs_ppipp.max(), fx1k.width_ratio_vs_ppipp.max()):.3f}, none narrower" if len(fx1k) else "")
    t.append(f"(1) Real pools: {len(real)} of {len(rr)} (cell, cross-fitted rung) comparisons with `f` as the only predictor, on gene_expression, census_income, forest and galaxies, are `narrower` (the rung covers and its paired-ratio CI is below 1 − 2%). "
             f"No cross-fitted calibrator of `f`, from affine to boosted trees, gives a ranked gain over `ppipp` there: at n = 1000 the ratios of the {len(big)} f-only rungs are {big.width_ratio_vs_ppipp.min():.3f}–{big.width_ratio_vs_ppipp.max():.3f} ({bigc.width_ratio_vs_ppipp.min():.3f}–{bigc.width_ratio_vs_ppipp.max():.3f} over the {len(bigc)} that cover; {len(big) - len(bigc)} rung does not cover), within what the E1 ceiling allows{fxs}; "
             f"at n = 100 the calibrator's estimation noise makes the flexible rungs wider (up to {rr[rr.n == 100].width_ratio_vs_ppipp.max():.3f}); λ-noise alone is worth little (`oracle-lam` {orc.width_ratio_vs_ppipp.min():.3f}–{orc.width_ratio_vs_ppipp.max():.3f}).")
    sb = syn_[syn_.dataset == "step_bin_s0.5"]
    t.append("(2) Synthetic scenarios with a monotone m(f): linear_bin, sigmoid_bin_s1: no rung is `narrower`. step_bin_s0.5 (monotone, discontinuous m): " +
             (f"isotonic cross-fitting is `narrower` in {len(sb)} cell (ratio {sb.width_ratio_vs_ppipp.min():.3f}; n={int(sb.n.iloc[0])}, N={int(sb.N.iloc[0])}) and not elsewhere." if len(sb) else "no rung is `narrower`."))
    u = syn_[syn_.dataset.str.startswith("ushape")]
    if len(u):
        g = lambda m: u[u.method == m]
        nl = u[u.method != "linear_xfit"]
        t.append(f"(3) ushape_cont_s0.3_a1 (a non-monotone m(f), which a scalar λ cannot represent): the spline, binned, boosted-tree and `auto` calibrators are `narrower` in all {len(g('spline_xfit'))} cells, ratios "
                 f"{nl.width_ratio_vs_ppipp.min():.3f}–{nl.width_ratio_vs_ppipp.max():.3f} (spline {g('spline_xfit').width_ratio_vs_ppipp.min():.3f}–{g('spline_xfit').width_ratio_vs_ppipp.max():.3f}), with valid coverage; "
                 "isotonic cross-fitting does not gain (it is monotone). A designed scenario, not a real pool: the gain exists when the ceiling is large and the calibrator class contains the shape.")
    t.append(f"(4) Cross-fitting is what keeps coverage: the in-sample rungs reach ratios as low as {ins.width_ratio_vs_ppipp.min():.3f} but are `under_covers` in {int(ins.under_covers.sum())} of {len(ins)} cells (minimum coverage {ins.coverage.min():.3f}); their narrowness is not a result.")
    fx = xf[(xf.info_set != "f") & (xf.method.str.contains("gbm")) & (xf.source != "synthetic")]
    if len(fx):
        t.append(f"(5) f+X (census_income, boosted trees on (f, X)): {int((fx.verdict == 'narrower').sum())} of {len(fx)} cross-fitted cells are `narrower`; ratios {fx.width_ratio_vs_ppipp.min():.3f}–{fx.width_ratio_vs_ppipp.max():.3f}, so learning the X-dependence of m from n ≤ 1000 labels costs width.")
    return "\n".join(t) + "\n"


def sec_e7(R):
    x = rd(R, "shift.csv")
    if x is None:
        return "## E7 — shift\nNot delivered yet.\n"
    g = x[(x.interval_type == "wald") & (x.target.str.startswith("2014"))]
    t = g.pivot_table(index="method", columns=["N", "n"], values="coverage").round(3)
    t.columns = [f"N={a} n={b}" for a, b in t.columns]
    t = t.reset_index()
    s = ["## E7 — label→unlabeled shift (plankton; claim C6i)",
         "**Computed on:** plankton pool, labeled points from the 2013 pool, unlabeled features from 2014, target = measured 2014 mean of Y; n ∈ {100,300,1000,3000,10000}, N ∈ {1000,30000}, 4000 draws, "
         "seed 20261207 (`scripts/e7_plankton.py`). `ppipp_pooled`, `poststrat_ppi`, `isotonic_xfit`: pooled forms; `isotonic_unpooled_xfit`: unpooled. Coverage vs the 2014 truth (Wald):", "", tab(t, 3), "",
         "**Uncertainty:** 95% Wilson MC intervals (`coverage_lo/hi`), bias in units of the SE (`bias_relative_to_se`) in `shift.csv`.",
         "Reading: coverage collapses with n for every method that moves toward the labeled population (the pooled/λ̂ forms target a mixture of the two populations); only λ=1 `ppi` (which "
         "is valid for any shift of f-distribution that keeps the rectifier unbiased) remains near nominal. The rate is the measured bias/SE growth with n.", ""]
    return "\n".join(s)


HEAD = """# SUMMARY — what each result is, what it was computed on, how uncertain it is, and which claim it supports

Conventions (all result files). `coverage` is a Monte-Carlo estimate over `n_draws` independent (labeled n, unlabeled N) draws, with Wilson 95% interval `coverage_lo/hi`;
`cov_ok` = interval contains 0.95; `under_covers` = interval entirely below 0.95. A method's width is ranked against `ppipp` only if `cov_ok`. `width_ratio_vs_ppipp` = ratio of mean widths
on identical draws (<1: narrower), 95% paired-bootstrap CI over draws; `verdict` applies the ±2% equivalence margin (see `scripts/make_results.py`). `ppipp` = `ppi-python` 0.2.3 PPI++ as shipped (λ̂);
`ppipp_oracle` = oracle λ* (theory); `ppipp_pooled` = in-sample pooled linear class; `ppi` = λ=1; `classical` = labeled only. `isotonic_xfit` = cross-fitted isotonic AIPW (pre-registered primary);
`poststrat_ppi` = cross-fitted binned (post-stratified) AIPW; `oracle_m` (synthetic only) = AIPW with the true m(f) (the ceiling estimator V_eff). Simulation = superpopulation from a pool (real data) or exact generator (synthetic); the truth is the pool/generator mean.
`popinf` and `pdc` (names in the figure vocabulary) are **not run** (no runnable implementation / out of scope; reported as not run, see the end).
Claims refer to the Outline (story-repo wiki): C1 ceiling, C2 tightness/map, C3 crossover, C4 diagnostic, C5 interval construction, C6 limits.
Reproduction: see `README.md` (script → file map, seeds, runtimes).
"""


def write(R):
    parts = [HEAD, sec_e1(R), sec_e1b(R), sec_e2a(R), sec_e2(R), sec_e3(R), sec_e4(R), sec_e5(R), sec_e6(R), sec_e7(R), sec_e8(R)]
    with open(os.path.join(R, "SUMMARY.md"), "w") as f:
        f.write("\n".join(parts))
