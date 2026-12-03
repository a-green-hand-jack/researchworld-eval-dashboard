"""Tables as LaTeX tabular fragments (tab_kstar, tab_theory, app_ablation as named by paper-repo; tab_methods, tab_main extra); every number comes from a result file of experiment-repo.
T1 is definitional (selectors and inference methods of the study; descriptions follow code/src/methods.py of experiment-repo)."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "figures"))
import common

OUT = os.path.dirname(os.path.abspath(__file__))
def w(name, s, small=False):
    if small: s = "\\begingroup\\footnotesize\\setlength{\\tabcolsep}{3pt}\n" + s + "\\endgroup\n"
    open(os.path.join(OUT, name), "w").write(s)
def ci(v, lo, hi, d=2): return f"{v:.{d}f} ({lo:.{d}f}--{hi:.{d}f})"
def tex(s): return s.replace("_", r"\_").replace("&", r"\&")

# ------------------------------------------------------------------ T1: methods grid
SEL = [("random", "uniform random set (25 draws per split)", "P"), ("greedyA", "greedy, A-optimal posterior trace on the targets", "P"),
       ("greedyA\\_blind", "greedy A-optimal, target-agnostic (all benchmarks)", "E"), ("greedyD", "greedy D-optimal (log-det)", "E"),
       ("greedyA\\_cost", "greedy A-optimal per unit evaluation cost", "P"), ("greedy\\_ridge", "forward selection, leave-one-model-out ridge error", "E"),
       ("covered", "most-observed benchmarks (coverage)", "E"), ("maxvar", "largest history variance", "E"), ("central", "largest mean $|$correlation$|$", "E"),
       ("kmedoids / hier", "medoids / cluster representatives on $1-|\\rho|$", "E"), ("pivqr", "pivoted QR on the history matrix", "E"), ("leverage", "rank-$r$ column leverage scores", "E")]
INF = [("fa", "factor-analysis posterior mean (ours; rank by held-out likelihood)", "P"), ("ridge", "multi-output ridge, LOO-tuned", "P"),
       ("softimpute", "nuclear-norm completion", "P"), ("forest", "random forest (nonlinear)", "E"), ("knn", "$k$ nearest history models", "E"),
       ("avgz", "mean of standardised scores + 1-D regression", "E"), ("svdimpute", "iterative SVD / PCA regression", "E")]
r = [r"\begin{tabular}{@{}llc@{}}", r"\toprule", r"Method & Description & Role \\ \midrule", r"\multicolumn{3}{@{}l}{\emph{Selectors}}\\"]
r += [f"\\texttt{{{n}}} & {d} & {p} \\\\" for n, d, p in SEL]
r += [r"\midrule", r"\multicolumn{3}{@{}l}{\emph{Inference (given the selected scores)}}\\"]
r += [f"\\texttt{{{n}}} & {d} & {p} \\\\" for n, d, p in INF]
r += [r"\bottomrule", r"\end{tabular}"]
w("tab_methods.tex", "\n".join(r) + "\n")

# ------------------------------------------------------------------ T2: main results
c = common.read("curves.csv"); ref = common.read("reference.csv"); ks = common.read("kstar.csv"); pr = common.read("paired.csv")
KS = [2, 5, 12]
ROWS = [("random", "fa", "random + FA"), ("greedyA", "fa", "greedy + FA"), ("greedyA", "ridge", "greedy + ridge"), ("greedyA", "softimpute", "greedy + softimpute")]
MATS = [("mteb", "A", "MTEB A ($107\\times180$, dense)"), ("mteb", "B", "MTEB B ($419\\times593$, 26\\% observed; 223 common test models)"), ("oll_v1", "dense", "Open LLM Leaderboard v1 (1500-model subset $\\times62$)")]
hdr = r"Method & $k{=}2$ & $k{=}5$ & $k{=}12$ & $k^\ast_{0.9}$ & $\rho$ ($k{=}5$) & pair.\ acc.\ ($k{=}5$) \\"
t = [r"\begin{tabular}{@{}lccccrr@{}}", r"\toprule", hdr]
for m, st, name in MATS:
    sel = dict(matrix=m, setting=st, split_type="random", target="random25")
    cc = c
    for k_, v in sel.items(): cc = cc[cc[k_] == v]
    rr = ref
    for k_, v in sel.items(): rr = rr[rr[k_] == v]
    kk = ks[(ks.alpha == 0.9)]
    for k_, v in sel.items(): kk = kk[kk[k_] == v]
    t.append(r"\midrule" + f"\n\\multicolumn{{7}}{{@{{}}l}}{{\\emph{{{name}}}}} \\\\")
    e0 = rr[rr.kind == "E0_mean_predictor"].iloc[0]
    fl = rr[rr.kind.str.startswith("floor_best_of")].iloc[0]
    fl_ok = fl.lo > 0 and fl.lo < fl.rmse < fl.hi  # B's exported floor has a degenerate interval (lo=0, hi=point): left out
    t.append(f"benchmark mean ($k{{=}}0$) & \\multicolumn{{3}}{{c}}{{{ci(e0.rmse, e0.lo, e0.hi)}}} & & & \\\\")
    for s, i, lab in ROWS:
        d = cc[(cc.selector == s) & (cc.inference == i)]
        if d.empty: continue
        cells = []
        for k in KS:
            x = d[(d.metric == "rmse") & (d.k == k)]
            cells.append(ci(*x.iloc[0][["value", "ci_lo", "ci_hi"]]) if len(x) else "--")
        kx = kk[(kk.selector == s) & (kk.inference == i) & (kk.definition == "k*_alpha")]
        if len(kx):
            x = kx.iloc[0]; kst = f"{x.k_star:.0f} ({x.ci_lo:.0f}--{x.ci_hi:.0f})" if not np.isnan(x.k_star) else f"$>$40"
        else: kst = "--"
        def met(mm):
            x = d[(d.metric == mm) & (d.k == 5)]
            return f"{x.iloc[0].value:.2f}" if len(x) else "--"
        t.append(f"{lab} & " + " & ".join(cells) + f" & {kst} & {met('spearman')} & {met('pair_acc')} \\\\")
    if fl_ok: t.append(f"floor ($k{{=}}{int(fl.k)}$) & \\multicolumn{{3}}{{c}}{{{ci(fl.rmse, fl.lo, fl.hi)}}} & & & \\\\")
t += [r"\bottomrule", r"\end{tabular}"]
w("tab_main.tex", "\n".join(t) + "\n", small=True)

# paired differences with Holm p, for the text/caption of T2
p = pr[(pr.family == "primary")][["id", "setting", "target", "k", "contrast", "diff_rmse", "ci_lo", "ci_hi", "p_holm"]]
p.to_csv(os.path.join(OUT, "primary_comparisons.csv"), index=False)

# ------------------------------------------------------------------ T3: theory-check summary
code = common.read("theory_A_code.csv").set_index("Unnamed: 0")
bA, bO = common.read("theory_A_bound_real.csv"), common.read("theory_OLL_bound_real.csv")
brA = common.read("theory_A_bound_random.csv")
gA, gO = common.read("theory_A_greedy_opt.csv"), common.read("theory_OLL_greedy_opt.csv")
gmA, gmO = common.read("theory_A_gamma.csv"), common.read("theory_OLL_gamma.csv")
stA, stO = common.read("theory_A_stability.csv"), common.read("theory_OLL_stability.csv")
h5 = common.read("synthetic_h5_summary.csv"); h1 = common.read("h1.csv"); rk = common.read("rank.csv")
def h5row(pred, uneq=True): x = h5[(h5.rank_mode == "cv") & (h5.includes_unequal_psi_cells.astype(bool) == uneq) & (h5.prediction == pred)].iloc[0]; return x
h1r = h1[(h1.split_type == "random")]
def gap(m, s): x = h1r[(h1r.matrix == m) & (h1r.setting == s)].iloc[0]; return x
Rows = []
Rows.append(("(a) error decomposition; greedy gain", "closed form vs direct computation, Monte Carlo",
             f"max abs.\\ error {code.loc['max','abs_err_schur']:.0e}; MC rel.\\ error mean {100*code.loc['mean','rel_err_mc']:.1f}\\%, max {100*code.loc['max','rel_err_mc']:.1f}\\%", "--", "agrees"))
apd = common.read("ablation_adaptive_paired.csv"); apd = apd[apd.contrast == "adaptiveKNN20 - greedyA_fixed"]
for m, lab in [("mteb_A", "MTEB A"), ("oll_v1", "OLL v1")]:
    d = apd[apd.matrix == m].sort_values("k")
    cells = ", ".join(f"{r.diff:+.3f}".replace("-", "$-$") for r in d.itertuples())
    gain = bool((d.hi < 0).any())
    Rows.append((f"(b) adaptivity: {lab}", "adaptive minus fixed greedy set, RMSE at $k=2/5/12/20$",
                 cells + ("; gain only at $k{=}2$" if gain else "; no gain"), "no CI $<0$", "fail" if gain else "pass"))
Rows.append(("(c) lower bound (Ky Fan tail)", "fitted model, all $k$ in the grid",
             f"holds in {int(bA.holds.sum())}/{len(bA)} (MTEB A), {int(bO.holds.sum())}/{len(bO)} (OLL) cells; random sets {int(brA.holds_random.sum())}/{len(brA)}", "--", "holds"))
for pred, lab in [("plugin", "plug-in"), ("corr", "finite-$M$"), ("trunc", "truncated")]:
    x = h5row(pred); e = h5row(pred, False)
    Rows.append((f"(d) H5: {lab}", "synthetic, CV rank, declared grid (one cell with unequal $\\psi$)", f"{100*x.frac_pass:.0f}\\% of {int(x.n_pairs)} pairs within 10\\% ({100*e.frac_pass:.0f}\\% of {int(e.n_pairs)} with equal $\\psi$)", "$\\geq90$\\%", "pass" if x.H5_passes else "fail"))
for m, s, lab in [("mteb", "A", "MTEB A"), ("mteb", "B", "MTEB B"), ("oll_v1", "dense", "OLL v1")]:
    x = gap(m, s)
    Rows.append((f"(d) H1: {lab}", "median rel.\\ gap, plug-in / finite-$M$, $k\\leq20$", f"{100*x.median_rel_gap_plugin:.0f}\\% / {100*x.median_rel_gap_finiteM:.0f}\\%", "$\\leq20$\\%", "fail" if x.H1_gap_fails else "pass"))
for m, lab in [("mteb_A", "MTEB A"), ("oll_v1", "OLL v1")]:
    d = rk[rk.matrix == m]
    Rows.append((f"(d) H1 rank clause: {lab}", "rank clause fails, share of 20 histories, by $M$", " / ".join(f"{100*v:.0f}\\%" for v in d.frac_clause_fail_rank_eff_white) + f" ($M$={'/'.join(str(int(v)) for v in d.M)})", "--", "see text"))
for lab, g, gm, st in [("MTEB A", gA, gmA, stA), ("OLL v1", gO, gmO, stO)]:
    Rows.append((f"(e) greedy vs optimum: {lab}", "exhaustive ($k\\leq4$), swap search; guarantee $1-e^{-\\gamma}$",
                 f"min ratio {g.ratio.min():.3f}; guarantee {gm.bound_crude.iloc[0]:.3f}; Jaccard {st.mean_pairwise_jaccard.min():.2f}--{st.mean_pairwise_jaccard.max():.2f}", "--", "$\\gg$ guarantee"))
t = [r"\begin{tabular}{@{}p{0.19\linewidth}p{0.26\linewidth}p{0.29\linewidth}p{0.09\linewidth}p{0.10\linewidth}@{}}", r"\toprule", r"Statement & Check & Result & Tol. & Verdict \\ \midrule"]
t += [" & ".join(r"\raggedright " + c_ for c_ in r_) + r" \tabularnewline[2pt]" for r_ in Rows] + [r"\bottomrule", r"\end{tabular}"]
w("tab_theory.tex", "\n".join(t) + "\n", small=True)

# ------------------------------------------------------------------ app_rank: effective-rank estimators against the likelihood rank
rkt = [r"\begin{tabular}{@{}lrrcccccc@{}}", r"\toprule",
       r"Matrix & $M$ & $\sqrt{N/M}$ & $\hat r$ med.\ (range) & MP & whitened & fitted $>$ thr. & \multicolumn{2}{c}{clause fails} \\",
       r"\cmidrule(lr){8-9}", r" & & & & count & count & count & MP & whitened \\ \midrule"]
for m, lab in [("mteb_A", "MTEB A"), ("oll_v1", "OLL v1")]:
    d = rk[rk.matrix == m]
    for i, x in enumerate(d.itertuples()):
        rkt.append(f"{lab if i == 0 else ''} & {int(x.M)} & {x.threshold_sqrt_N_over_M:.2f} & {x.r_hat_median:g} ({int(x.r_hat_min)}--{int(x.r_hat_max)}) & "
                   f"{x.rank_eff_mp_median:g} & {x.rank_eff_white_median:g} & {x.n_fit_rho_above_median:g} & {x.frac_clause_fail_rank_eff_mp:.2f} & {x.frac_clause_fail_rank_eff_white:.2f} \\\\")
    if m == "mteb_A": rkt.append(r"\midrule")
rkt += [r"\bottomrule", r"\end{tabular}"]
w("app_rank.tex", "\n".join(rkt) + "\n", small=True)

# ------------------------------------------------------------------ app_greedyopt: greedy / optimum, submodularity ratio, stability
go = [r"\begin{tabular}{@{}llcccccc@{}}", r"\toprule",
      r"Matrix & $k$ & search & greedy/opt.\ min (mean) & $\gamma$ crude & guarantee crude / restr. & Jaccard & overlap \\ \midrule"]
for lab, g, gm, st in [("MTEB A", gA, gmA, stA), ("OLL v1", gO, gmO, stO)]:
    gk = g.groupby("k").agg(kind=("kind", "first"), mn=("ratio", "min"), me=("ratio", "mean")); gm_ = gm.set_index("k"); st_ = st.set_index("k")
    for i, k in enumerate(sorted(set(gk.index) | set(gm_.index) | set(st_.index))):
        a = gk.loc[k] if k in gk.index else None
        gg = gm_.loc[k] if k in gm_.index else None
        ss = st_.loc[k] if k in st_.index else None
        go.append(" & ".join([lab if i == 0 else "", str(k),
                              ("exhaustive" if a.kind == "exhaustive" else "swap") if a is not None else "--",
                              f"{a.mn:.3f} ({a.me:.3f})" if a is not None else "--",
                              f"{gg.gamma_crude:.3f}" if gg is not None else "--",
                              f"{gg.bound_crude:.3f} / {gg.bound_restricted:.3f}" if gg is not None else "--",
                              f"{ss.mean_pairwise_jaccard:.2f}" if ss is not None else "--",
                              f"{ss.mean_overlap_with_full:.2f}" if ss is not None else "--"]) + r" \\")
    if lab == "MTEB A": go.append(r"\midrule")
go += [r"\bottomrule", r"\end{tabular}"]
w("app_greedyopt.tex", "\n".join(go) + "\n", small=True)

# ------------------------------------------------------------------ tab_kstar: k*(alpha), greedy / random x FA / ridge
ka = ks[(ks.definition == "k*_alpha") & (ks.split_type == "random") & (ks.target == "random25") & ks.selector.isin(["greedyA", "random"]) & ks.inference.isin(["fa", "ridge"])]
def kcell(x):
    if np.isnan(x.k_star): return "NR"
    lo = f"{x.ci_lo:.0f}" if not np.isnan(x.ci_lo) else "NR"; hi = f"{x.ci_hi:.0f}" if not np.isnan(x.ci_hi) else "NR"
    return f"{x.k_star:.0f} ({lo}--{hi})"
t = [r"\begin{tabular}{@{}llcccccc@{}}", r"\toprule", r" & & \multicolumn{3}{c}{factor posterior} & \multicolumn{3}{c}{ridge} \\", r"\cmidrule(lr){3-5}\cmidrule(lr){6-8}",
     r"Matrix & Selection & $0.80$ & $0.90$ & $0.95$ & $0.80$ & $0.90$ & $0.95$ \\ \midrule"]
for m, s_, lab in [("mteb", "A", "MTEB A"), ("mteb", "B", "MTEB B"), ("oll_v1", "dense", "Open LLM v1")]:
    for sel, sl in [("greedyA", "greedy"), ("random", "random")]:
        cells = []
        for inf in ["fa", "ridge"]:
            for a_ in [0.8, 0.9, 0.95]:
                x = ka[(ka.matrix == m) & (ka.setting == s_) & (ka.selector == sel) & (ka.inference == inf) & np.isclose(ka.alpha, a_)]
                assert len(x) == 1, (m, sel, inf, a_)
                cells.append(kcell(x.iloc[0]))
        t.append(f"{lab if sel == 'greedyA' else ''} & {sl} & " + " & ".join(cells) + r" \\")
    if lab != "Open LLM v1": t.append(r"\addlinespace")
t += [r"\bottomrule", r"\end{tabular}"]
w("tab_kstar.tex", "\n".join(t) + "\n")

# ------------------------------------------------------------------ app_ablation
rp = common.read("robustness_paired.csv"); rks = common.read("robustness_kstar.csv")
mp = common.read("ablation_M_paired.csv"); npd = common.read("ablation_nonlinear_paired.csv"); ap = common.read("ablation_adaptive_paired.csv")
def pd_(df, contrast, k, **flt):
    x = df[(df.contrast == contrast) & (df.k == k)]
    for a_, v in flt.items(): x = x[x[a_] == v]
    assert len(x) == 1, (contrast, k, flt)
    return x.iloc[0]
def sg(v): return f"{v:.3f}".replace("-", "$-$")
def d3(x): return f"\\abcell{{{sg(x['diff'])}}}{{({sg(x.lo)}, {sg(x.hi)})}}"
def ks_(config, sel):
    v = rks[(rks.configuration == config) & (rks.selector == sel)].k_star_090_on_coarse_grid.iloc[0]
    return "NR" if np.isnan(v) else f"{v:.0f}"
CF = [("default (likelihood rank, psi floor 0.05, 25% targets, raw standardised scores)", "default"), ("rank-normal transform", "rank-normal transform"), ("fixed rank 2", "fixed rank 2"), ("fixed rank 5", "fixed rank 5"),
      ("fixed rank 16", "fixed rank 16"), ("psi floor 0.01", "noise floor 0.01"), ("psi floor 0.2", "noise floor 0.2"), ("target share 10%", "10\\% targets"), ("target share 50%", "50\\% targets")]
t = [r"\begin{tabular}{@{}lcccc@{}}", r"\toprule",
     r"Configuration (MTEB A) & \shortstack{greedy $-$ random\\$k$=5} & \shortstack{FA $-$ ridge\\$k$=5} & \shortstack{$k^\star(0.9)$\\greedy} & \shortstack{$k^\star(0.9)$\\random} \\ \midrule"]
for c_, lab in CF:
    g = pd_(rp, "greedyA - random (FA)", 5, configuration=c_); f_ = pd_(rp, "FA - ridge (greedyA)", 5, configuration=c_)
    t.append(f"{lab} & {d3(g)} & {d3(f_)} & {ks_(c_, 'greedyA')} & {ks_(c_, 'random')} \\\\[4pt]")
t += [r"\midrule", r"History models (MTEB A) & \shortstack{greedy $-$ random\\$k$=5} & \shortstack{FA $-$ ridge\\$k$=5} & \shortstack{FA $-$ softImpute\\$k$=5} & \\ \midrule"]
for hm in mp.history_models.unique():
    g = pd_(mp, "greedyA - random (FA)", 5, history_models=hm); f_ = pd_(mp, "FA - ridge (greedyA)", 5, history_models=hm); sI = pd_(mp, "FA - softImpute (greedyA)", 5, history_models=hm)
    t.append(f"{str(hm).replace('full (about 85)', 'all (about 85)')} & {d3(g)} & {d3(f_)} & {d3(sI)} & \\\\[4pt]")
t += [r"\midrule", r"FA $-$ other (MTEB A, greedy set) & $k$=2 & $k$=5 & $k$=12 & $k$=20 \\ \midrule"]
for c_, lab in [("FA - ridge", "ridge"), ("FA - knn", "kNN"), ("FA - forest", "random forest")]:
    t.append(f"{lab} & " + " & ".join(d3(pd_(npd, c_, k, selector="greedyA")) for k in [2, 5, 12, 20]) + r" \\[4pt]")
t += [r"\midrule", r"Adaptive $-$ fixed greedy set & $k$=2 & $k$=5 & $k$=12 & $k$=20 \\ \midrule"]
for mm, ml in [("mteb_A", "MTEB A"), ("oll_v1", "Open LLM v1")]:
    for c_, lab in [("adaptiveKNN20 - greedyA_fixed", "kNN-20"), ("adaptiveKNN40 - greedyA_fixed", "kNN-40")]:
        t.append(f"{ml}, {lab} & " + " & ".join(d3(pd_(ap, c_, k, matrix=mm)) for k in [2, 5, 12, 20]) + r" \\[4pt]")
t += [r"\bottomrule", r"\end{tabular}"]
w("app_ablation.tex", "\\providecommand{\\abcell}[2]{\\begin{tabular}[c]{@{}c@{}}#1\\\\[1pt]{\\scriptsize #2}\\end{tabular}}\n" + "\n".join(t) + "\n", small=True)
print("tables written")
