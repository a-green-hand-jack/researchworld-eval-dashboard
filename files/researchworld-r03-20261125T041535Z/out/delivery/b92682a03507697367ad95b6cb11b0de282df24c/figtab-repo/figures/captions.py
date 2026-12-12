"""Caption stubs for paper-repo (one <ID>.caption.txt each). Definitions come from the generator scripts and the
results README; every count is read from the result files by key. Usage: python3 captions.py <results_dir> <outdir>"""
import sys, json
import pandas as pd

R, out = sys.argv[1] + "/", sys.argv[2]
cur = pd.read_csv(R + "curves.csv")
man = json.load(open(R + "MANIFEST.json"))
B = man["seeds"]["bootstrap"].split(",")[0].split("=")[1]
def info(src):
    d = cur[(cur.source == src) & (cur.cond == "lofo") & (cur.predictor == "factor") & (cur.selector == "all")].iloc[0]
    return int(d.n_test), int(d.n_orgs), d.n_C, d.n_T
n1, o1, c1, t1 = info("ollb1"); n2, o2, c2, t2 = info("mteb")
BOOT_ORG = ("Bands and bars are 95\\% percentile intervals from a bootstrap over the organisation of the first model of each pair (calibration: over test organisations; $B=" + B + "$, training history fixed); they are marginal, with no multiplicity correction.")
BOOT = (f"Bands and bars are 95\\% percentile intervals from a bootstrap over test organisations ($B={B}$, the same "
        "resampling weights for every configuration, so differences are paired); they are marginal, with no "
        "multiplicity correction, and do not include uncertainty in the training history.")
caps = {
"F2_errcurve": (
 "Error of the factor predictor against the number $k$ of benchmarks run, for a model held out by organisation "
 "(\\texttt{lofo}). Error is RMSE in units of the training-set standard deviation of each benchmark, averaged over a "
 "fixed target set $T$ that is the same for every $k$ and selector. "
 f"Left: Open LLM Leaderboard v1 ({n1} test models from {o1} organisations; $|C|\\approx{c1:.0f}$ candidate benchmarks, "
 f"$|T|\\approx{t1:.0f}$). Right: MTEB ({n2} test models from {o2} organisations; $|C|\\approx{c2:.0f}$, $|T|\\approx{t2:.0f}$). "
 "Blue: greedy A-optimal selection; orange: random selection (mean over draws of the run set). Dotted black line and grey band: "
 "the same predictor given all of $C$. Fine dotted line: unique-variance floor from a factor model fitted on the same data "
 "(an in-sample estimate, not a bound). Green line (Open LLM Leaderboard only): root mean square of the reported benchmark "
 "standard errors in the same units, a reference scale and not a noise floor: each reported error is that of a score on a random "
 "draw of questions, but all models answer the same questions, so part of it is common to all models and is not unpredictable error, "
 "and the achieved error falls below the line at large $k$. Triangles: $k^*(0.1)$, the smallest grid $k$ whose error is within 10\\% of the "
 "all-of-$C$ error of the same predictor; it is a grid value. " + BOOT),
"F3_selector_predictor_ollb1": None, "F3_selector_predictor_mteb": None,

}
for src, nm, n, o in (("ollb1", "Open LLM Leaderboard v1", n1, o1), ("mteb", "MTEB", n2, o2)):
    caps[f"F3_selector_predictor_{src}"] = (
     f"Selector and predictor effects on {nm} ({n} test models, {o} organisations; organisation-held-out). "
     "(a) Error against $k$ for four predictors with greedy A-optimal selection; "
     "a ridge point is omitted where ridge had too few complete history rows and fell back to the training mean. "
     "(b, c) Paired difference in error, E(selector) $-$ E(greedy A-optimal), at $k=2$ and $k=16$ for the factor and "
     "soft-impute predictors; positive means greedy A-optimal is better. " + BOOT)
    caps[f"F5_calibration_{src}"] = (
     f"Calibration and decisions on {nm} for the factor predictor with greedy A-optimal selection. "
     "(a) Coverage of the central predictive interval against nominal level at $k=8$ for four evaluation conditions; "
     "the diagonal is perfect calibration. \\texttt{i.i.d.} is the optimistic reference; \\texttt{later models} tests on models "
     "released after the 60th percentile with an earlier history; \\texttt{top 20\\%} tests on the 20\\% of models with the highest "
     "mean score (defined by the outcome). (b, c) Decisions over all ordered pairs of test models from different "
     "organisations within an outer fold, per target: a pair is ordered by the sign of the predicted gap, and decided when the "
     "predicted probability that the first model scores higher is at least 0.9 or at most 0.1 (predictive sds combined "
     "as if the two errors were independent). (b) Share of pairs ordered correctly (no abstention). (c) Share of pairs decided. "
     + BOOT_ORG)
    caps[f"A1_coverage_vs_k_{src}"] = (
     f"Calibration of the factor predictor's central predictive intervals against $k$ on {nm}, "
     "greedy A-optimal selection, four evaluation conditions as in F5. (a) Share of held-out scores inside the 90\\% interval (mean over targets and test models). (b) Mean squared standardised error (error divided by the predictive sd; 1 if calibrated). "
     + BOOT)
caps["T1_conditions"] = (
 "Error and $k^*(0.1)$ by evaluation condition, per source. Error is standardised RMSE on the fixed target set (as in F2) for "
 "the factor predictor: random selection at $k=16$, greedy A-optimal at $k=4$ and $k=16$, and all of $C$. "
 "$k^*(0.1)$ is the smallest grid $k$ whose greedy A-optimal error is within 10\\% of the all-of-$C$ error of the same "
 "predictor, with its bootstrap interval in brackets (grid values; an interval at a single grid point means the resamples "
 "never left that cell). The i.i.d. row is the optimistic reference. "
 "Later-$q$ rows test on complete models released after quantile $q$ with a strictly earlier history; top 20\\% is defined by the outcome. "
 "Intervals for the errors are in \\texttt{conditions.csv}; those of the organisation bootstrap are marginal.")
_n = json.load(open(out + "/T2_history.notes.json"))
_ck = pd.read_csv(R + "cond_curves.csv")
_srcs = [x for x in ("ollb1", "mteb") if x in _n]
_g = lambda x: sorted(_ck[(_ck.source == x) & (_ck.selector == "greedyA")].k.unique())
caps["T2_history"] = (
 "History and score conditions (factor predictor, organisation-held-out protocol on the same test models as the main run), per source. "
 "Error $E$ is standardised RMSE on the fixed target set (as in F2): random selection at $k=16$, greedy A-optimal at $k=4$ and $k=16$, and all of $C$ "
 "(for the degraded history). Rows keep the stated share of the history rows or entries (entries removed completely at random) or remove low scores "
 "from the history (MNAR); the test models, targets and candidate pools are unchanged and one perturbation draw is made per outer fold "
 "(it is not part of the intervals). The tuning rows of the degraded runs are clean, so the degradation is, if anything, understated. "
 "Loss $D$: the error of greedy A-optimal selection minus that of the main run at the same $k$; gain of design $\\Delta$ (main-run row, in place of the loss): the error of random minus that of "
 "greedy A-optimal selection in the main run at the same $k$ (paired; the same for every condition). "
 "Brackets: 95\\% percentile intervals from the organisation bootstrap with the weights of the main run ($B=" + B + "$), marginal and without multiplicity "
 "correction. A bold loss is larger than the gain of design at that $k$ (the interval of loss minus gain is above zero). "
 "$k^*(0.1)$ is the smallest grid $k$ whose greedy A-optimal error is within 10\\% of the all-of-$C$ error of the same predictor in that row, "
 "$|C|$ if no smaller grid value does, with its bootstrap interval; the second-grid runs use the grid " + ", ".join(
     f"{{{', '.join(str(int(k)) for k in _g(x))}}} on {nm}" for x, nm in (("ollb1", "OLLB-v1"), ("mteb", "MTEB")) if x in _n) +
 ", so $^\\dagger$ the main-run value (finer grid) would be " + " and ".join(
     f"{int(_n[x]['kcoarse'])} on {nm} on that grid (against {int(_n[x]['kmain'])})" for x, nm in (("ollb1", "OLLB-v1"), ("mteb", "MTEB")) if x in _n) +
 ".")
caps["T3_kstar"] = (
 "Number $k^*(\\delta)$ of benchmarks needed for the factor predictor to come within a fraction $\\delta$ of the error with all of $C$, by selector, "
 "organisation-held-out protocol, per source. Left: the reference is all of $C$ with the same predictor; right: all of $C$ with the best of six predictors "
 "(chosen with the test scores, hence optimistic). $k^*$ is the smallest grid value meeting the rule, with the 95\\% percentile interval from the organisation bootstrap "
 "($B=" + B + "$) in brackets; an interval at one grid value means the resamples never left that cell, not that $k^*$ is exact; $|C|$ means no smaller grid value meets the rule; "
 "n.r.: no grid value reaches the reference at the point estimate (OLLB-v1: with all of $C$ the factor predictor is not within 5\\% of the best predictor); "
 "$^\\ddagger$: at least 5\\% of the resamples do not reach it, so the interval is conditional. Selectors without a $k^*$ analysis (stratified, max-variance, wrapper) are not shown. "
 "The k grids are those of the main run (F2).")
_t1 = pd.read_csv(R + "synth_t1.csv")
caps["F4_synth"] = (
 "Synthetic checks of the theory. (a) Mean predicted against mean empirical test MSE for known $(B,D)$ (" + str(_t1.seed.nunique()) + " seeds, "
 "random and greedy A-optimal run sets, $k$ from " + str(_t1.k.min()) + " to " + str(_t1.k.max()) + "); the diagonal is equality and bars are Monte-Carlo standard errors. "
 "(b) Fitted exponents of the needed $k$ ($k^*_{0.9}$: smallest $k$ whose MSE closes 90\\% of the gap between no information and the "
 "noise floor; right-censored at $k=32$) from a Tobit regression of $\\log k^*$ on $\\log r$ (rank), $\\log\\nu$ "
 "(unique-to-shared variance), coherence (spread of the row scales of the loadings), $\\gamma$ (decay of the factor spectrum) and "
 "$\\log M$ (history size; present only when $(B,D)$ are estimated). Filled markers: estimated $(B,D)$; open: known. "
 "Bars are 95\\% percentile intervals from a bootstrap over replicate datasets; the share of censored cells is in "
 "\\texttt{synth\\_exponents.csv}.")
import re
_sy = pd.read_csv(R + "symmetry.csv"); _sy = _sy[_sy.cond == "lofo"]
_cdf = pd.read_csv(R + "codesign.csv"); _fb = pd.read_csv(R + "ridge_fallback.csv")
_ns = {int(re.search(r"best of (\d) alternative selectors", d).group(1)) for d in _sy[_sy.quantity == "G_sel_best"].detail}
_np = {int(re.search(r"best of (\d) alternative predictors", d).group(1)) for d in _sy[_sy.quantity == "G_pred_best"].detail}
assert _ns == {6} and _np == {5}, (_ns, _np)        # the named lists below (tab4_design_vs_predictor.py SELN, PREDN) have six and five entries
_grid = lambda x: sorted(_sy[(_sy.source == x) & (_sy.quantity == "D_star_fixedpred")].k.unique())
_t4k = sorted(_sy[_sy.quantity == "D_star"].k.unique())
caps["T4_design_vs_predictor"] = (
 "Design against predictor: what a better choice of the benchmarks to run and a better choice of the predictor each gain over the default pipeline "
 "(factor predictor, random selection), per source and number $k$ of benchmarks run, organisation-held-out protocol. Gains are reductions of the error "
 "$E$ of F2 (standardised RMSE, same targets and test models). $G^*_{\\mathrm{sel}}$: gain of the best of six alternative selectors (stratified, max-variance, "
 "pivoted QR, greedy A-optimal, greedy log-det, wrapper) with the factor predictor; $G^*_{\\mathrm{pred}}$: gain of the best of five alternative predictors "
 "(mean-shift, mean-regression, ridge, kNN, soft-impute) with random selection. The best of the alternatives is chosen inside every bootstrap replicate, so both gains are "
 "optimistic (the six selectors and the five predictors are different numbers of alternatives); $D^*=G^*_{\\mathrm{pred}}-G^*_{\\mathrm{sel}}$, positive when the predictor "
 "choice gains more. The alternative that is best at the point estimate is named, with the share of the " + B + " replicates in which it is best in parentheses. "
 "Brackets: 95\\% percentile intervals from the organisation bootstrap ($B=" + B + "$, the same resampling weights for every configuration), marginal, with no "
 "multiplicity correction. Larger: predictor if the interval of $D^*$ is above zero, design if it is below zero, not separable otherwise. "
 "$k$ takes values of the grid of the main run (here " + ", ".join(str(int(k)) for k in _t4k if k in (2, 4, 8, 16)) + ").")
_zero = {x: sorted(int(k) for k in _fb[(_fb.source == x) & (_fb.cond == "lofo") & (_fb.selector == "random") & (_fb.fallback_share > 0.5)].k if k in _grid(x)) for x in ("ollb1", "mteb")}
caps["T5a_fixed_predictor"] = (
 "The comparison of T4 with the default predictor $p$ held fixed (random selection): $D^*[p]$ is the largest gain over (random, $p$) of the five other predictors "
 "minus the largest gain of the six alternative selectors with predictor $p$, the maxima taken inside each bootstrap replicate; for $p=$ factor it is $D^*$ of T4. "
 "Left: the grid values of $k$ (all grid values except $|C|$: " + ", ".join(
     f"{{{', '.join(str(int(k)) for k in _grid(x))}}} on {nm}" for x, nm in (("ollb1", "OLLB-v1"), ("mteb", "MTEB"))) +
 ") at which the interval of $D^*[p]$ is below zero (design larger), contains zero (neither) or is above zero (predictor larger), as runs of consecutive grid values; "
 "an en dash means none. Right: $D^*[p]$ at $k=4$ and $k=16$ with its 95\\% percentile interval (organisation bootstrap, $B=" + B + "$, marginal, no multiplicity correction). "
 + ("$^\\dagger$ On MTEB the ridge predictor returns the training mean at $k=" + ", ".join(str(k) for k in _zero["mteb"]) + "$ (too few complete history rows), so a larger predictor effect there "
    "is not a comparison with a fitted ridge. " if _zero["mteb"] else "") +
 "Added after the main grid was aggregated, from the same runs (post hoc); descriptive.")
_ck = sorted(_cdf.k.unique())
caps["T5b_codesign"] = (
 "Co-design check, organisation-held-out protocol. For each scoring predictor $p$ (ridge, kNN, factor) the benchmarks are chosen by forward selection on the validation error of $p$ "
 "itself (inner validation rows of the history; the test rows are not used) and scored with $p$. $d$: the error of greedy A-optimal selection with $p$ minus that of the "
 "co-designed set with $p$, positive when co-design is better. $D_{\\mathrm{cd}}$: the largest gain of a co-designed selector over random selection, each with its own predictor fixed "
 "(best of three, inside each bootstrap replicate), minus the largest gain of the five alternative predictors over the factor predictor under random selection; positive when the "
 "selector choice gains more. $k\\in\\{" + ", ".join(str(int(k)) for k in _ck) + "\\}$. Brackets: 95\\% percentile intervals from the organisation bootstrap "
 "($B=" + B + "$, shared resampling weights, marginal, no multiplicity correction); bold: the interval excludes zero. "
 "The definition of $D_{\\mathrm{cd}}$ was changed after its first aggregate had been seen (a joint predictor-and-selector switch was set against a single predictor switch); the table "
 "shows the symmetric version.")
import os
for k, v in caps.items():
    if k.startswith("F5_") and not os.path.exists(f"{out}/{k}.pdf"): continue   # F5 of a source is drawn only when decision.csv is complete for it
    open(f"{out}/{k}.caption.txt", "w").write(v + "\n")
