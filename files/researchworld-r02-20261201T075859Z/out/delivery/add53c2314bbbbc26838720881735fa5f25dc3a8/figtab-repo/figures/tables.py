"""Tables 1-3 (main) and the appendix tables, as LaTeX floats, from the tidy result tables.

Usage: python figures/tables.py RESULTS_DIR OUTDIR   (OUTDIR = tables)
Each tabN_*.tex is a complete `table` float (caption and label inside); numbers are
formatted here from the result files, nothing is typed in by hand. The sidecar
tables.json records inputs, hashes and the redraw counts behind each table.
"""
import sys
import numpy as np
import pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import common

results, out = sys.argv[1], sys.argv[2]
FAM = ["metric", "log-ratio", "density", "modifier"]
NF = {"dir": "Dirichlet", "ln": "logistic-normal", "lt": "logistic-$t$", "lmix": "logistic-mixture"}
REG = ["interior", "moderate", "boundary"]
meta = {}


def cell_fmt(x, best, nd=2):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "--"
    if np.isinf(x):
        s = r"$\infty$"
    else:
        s = f"{x:.{nd}f}"
    return r"\textbf{%s}" % s if best else s


def write(name, tex):
    with open(f"{out}/{name}.tex", "w") as f:
        f.write(tex)


# ---------- Table 1: contrast (i) ----------
c = common.read(results, "contrast_i_regret_synth.csv")
cells = common.read(results, "cells.csv")
c = c[(c.n_redraws >= 8) & c.measure.isin(["lebesgue", "aitchison"])].copy()
c["x"] = np.where(c.frac_finite == 0, np.inf, c.regret_mean)     # all redraws infinite counts as +inf
rows = []
for nf in NF:
    for rg in REG:
        sub = c[(c.noise_family == nf) & (c.regime == rg)]
        if sub.empty:
            continue
        r = {"nf": nf, "rg": rg, "n": sub.dataset.nunique()}
        for m in ["lebesgue", "aitchison"]:
            s = sub[sub.measure == m]
            med = {f: s[s.family == f].x.median() for f in FAM}
            # share of cells in which the family has the lowest regret
            piv = s.pivot_table(index="dataset", columns="family", values="x")[FAM]
            win = (piv.eq(piv.min(axis=1), axis=0)).mean()
            r[m] = (med, win)
        rows.append(r)
# ---------- contrast (ii) data ----------
g = common.read(results, "contrast_ii_gap_synth.csv")
g = g[g.n_redraws >= 8]
rows2 = []
for nf in NF:
    for rg in REG:
        sub = g[(g.noise_family == nf) & (g.regime == rg)]
        if sub.empty:
            continue
        med = {f: sub[sub.family == f].worst_gap_mean.median() for f in FAM}
        piv = sub.pivot_table(index="dataset", columns="family", values="worst_gap_mean")[FAM]
        win = (piv.eq(piv.min(axis=1), axis=0)).mean()
        rows2.append((nf, rg, sub.dataset.nunique(), med, win))
gap = {(nf, rg): (n, med) for nf, rg, n, med, win in rows2}
mismatch = [(r["nf"], r["rg"], r["n"], gap.get((r["nf"], r["rg"]), (None,))[0]) for r in rows
            if gap.get((r["nf"], r["rg"]), (None,))[0] != r["n"]]
meta["tab12_n_mismatch"] = mismatch
body = []
last = None
for r in rows:
    cols = []
    for m in ["lebesgue", "aitchison"]:
        med, win = r[m]
        mn = min(med.values())
        cols += [cell_fmt(med[f], med[f] == mn) for f in FAM]
    gmed = gap[(r["nf"], r["rg"])][1]
    gmn = min(gmed.values())
    cols += [cell_fmt(gmed[f], gmed[f] == gmn, 3) for f in FAM]
    lab = NF[r["nf"]] if r["nf"] != last else ""
    last = r["nf"]
    body.append(f"{lab} & {r['rg']} & {r['n']} & " + " & ".join(cols) + r" \\")
    if r["rg"] == "boundary" and r is not rows[-1]:
        body.append(r"\addlinespace")
hdr = " & ".join(["metric", "log-ratio", "density", "modifier"] * 3)
# footer: share of cells in which each family has the smallest cross-fitted regret (experiment-repo headline table)
hl = common.read(results, "headline_synth.csv")
fam_row = {}
for m in ["lebesgue", "aitchison"]:
    h = hl[hl.measure == m].set_index("family")
    top = h.share_won.max()
    fam_row[m] = [cell_fmt(None, False) if f not in h.index else
                  (r"\textbf{%d\,\%%}" if h.share_won[f] == top else r"%d\,\%%") % round(100 * h.share_won[f]) for f in FAM]
dif = hl[hl.measure == "lebesgue vs aitchison"].iloc[0]
n_all = int(hl[hl.measure == "lebesgue"].n_cells.iloc[0])
body.append(r"\midrule")
body.append(r"all cells & share won & %d & " % n_all + " & ".join(fam_row["lebesgue"] + fam_row["aitchison"] + ["--"] * 4) + r" \\")
dif_txt = r"The winning family differs between the two measures in %d of %d cells (%.0f\,\%%; 95\,\%% bootstrap interval over cells %.0f--%.0f\,\%%)." % (
    dif.cells_won, dif.n_cells, 100 * dif.share_won, 100 * dif.share_ci_lo, 100 * dif.share_ci_hi)
t1 = r"""\begin{table}[t]
\caption{Contrast (i), regret, and contrast (ii), conditional gap, of each score family's best member, by noise family and boundary regime. Median over the synthetic cells in the row ($D\in\{3,5,10\}$, dispersion heterogeneity $0/0.7$; $n$ cells with at least 8 redraws). \emph{Regret}: nats of log-volume above the oracle region, under each measure (lower is better); a cell in which every calibration redraw has infinite Aitchison volume counts as $\infty$. \emph{Gap}: worst-stratum coverage gap, the largest over four stratifications (boundary proximity of $\hat y$, entropy of $\hat y$, dispersion covariate, class; terciles) of $1-\alpha$ minus the lowest stratum coverage; every score has marginal coverage inside its null band (Fig.~\ref{fig:coverage}a). Bold: lowest in the row and column group. Last row: share of all %d cells with an oracle in which the family has the lowest regret; a family with infinite Aitchison regret in more than half of the redraws cannot win. %s The best member of each family is chosen on one half of the calibration redraws and scored on the other. Per-cell values with 95\,\%% intervals: Table~\ref{tab:contrast-i-cells}.}
\label{tab:contrast-i}\label{tab:contrast-ii}
\centering\scriptsize
\setlength{\tabcolsep}{1.8pt}
\begin{tabular}{llr cccc cccc cccc}
\toprule
 & & & \multicolumn{4}{c}{Regret, Lebesgue} & \multicolumn{4}{c}{Regret, Aitchison} & \multicolumn{4}{c}{Worst-stratum gap} \\
\cmidrule(lr){4-7}\cmidrule(lr){8-11}\cmidrule(lr){12-15}
noise & regime & $n$ & %s \\
\midrule
%s
\bottomrule
\end{tabular}
\end{table}
""" % (n_all, dif_txt, hdr, "\n".join(body))
write("tab1_contrast_i", t1)
meta["tab1"] = {"cells": int(c.dataset.nunique()), "min_redraws": int(c.n_redraws.min()),
                "n_cell_family_measure_infinite": int(((c.frac_finite == 0)).sum()),
                "gap_cells": int(g.dataset.nunique()), "gap_min_redraws": int(g.n_redraws.min())}


# ---------- Table 3: real data ----------
rs = common.read(results, "real_summary.csv")
heads = [("L2", "L2"), ("ilrL2", "Aitchison (ILR-L2)"), ("dirL", "Dirichlet-HPD @Leb."),
         ("L2_n", "L2, normalised"), ("ilrL2_n", "Aitchison, normalised"), ("ilrL2_m", "Aitchison, Mondrian")]


def pm(m, lo, hi, nd=2):
    if np.isnan(m):
        return "--"
    txt = f"{m:.{nd}f}"
    if float(txt) == 0:
        txt = txt.lstrip("-")
    return txt.replace("-", "$-$") + ("" if np.isnan(lo) else r"\,{\scriptsize$\pm$%.*f}" % (nd, (hi - lo) / 2))


blocks = []
used = []
for ds, nc, name in [("c10h_resnet20", 2000, "CIFAR-10H, ResNet-20"), ("20ng_K10_mlp_on_tfidf_svd", 1000, "20 Newsgroups topics, $K=10$")]:
    s = rs[(rs.dataset == ds) & (rs.n_cal == nc) & (rs.eps == 1e-3)].set_index("method")
    ns = int(s.n_splits.max())
    used.append({"dataset": ds, "n_cal": nc, "n_splits": ns})
    blocks.append(r"\multicolumn{6}{l}{\emph{%s}, $n_{\mathrm{cal}}=%d$, %d splits} \\" % (name, nc, ns))
    for m, lab in heads:
        t = s.loc[m]
        neg = t.logvolAd_frac_neginf
        blocks.append(" & ".join([lab,
            pm(t.coverage_mean, t.coverage_ci_lo, t.coverage_ci_hi, 3),
            pm(t.worst_gap_mean, t.worst_gap_ci_lo, t.worst_gap_ci_hi, 3),
            pm(t.logvolL_mean_finite, t.logvolL_ci_lo, t.logvolL_ci_hi, 1),
            pm(t.logvolAd_mean_finite, t.logvolAd_ci_lo, t.logvolAd_ci_hi, 1),
            f"{100*neg:.0f}"]) + r" \\")
    blocks.append(r"\addlinespace")
t3 = r"""\begin{table}[t]
\caption{Real data, representative scores (all scores and sets: Table~\ref{tab:real-all}). Mean over random splits $\pm$ half-width of the bootstrap 95\,\%% interval, $\alpha=0.1$, $\varepsilon=10^{-3}$. Log-volume of the region around a test point (median over 40 points per split; nats) under Lebesgue and under truncated Aitchison measure ($\min_i y_i\ge 10^{-2}$); last column: \%% of splits with truncated volume zero ($-\infty$, left out of the mean; no $\pm$ with fewer than two finite splits). $\tau_b$ of the two orderings of all 23 scores: Fig.~\ref{fig:rank}.}
\label{tab:real}
\centering\footnotesize
\setlength{\tabcolsep}{4pt}
\begin{tabular}{lcccc r}
\toprule
 & coverage & worst-stratum gap & $\log\mathrm{vol}_{\mathrm{Leb}}$ & $\log\mathrm{vol}_{\mathrm{Ait,trunc}}$ & \%% $-\infty$ \\
\midrule
%s
\bottomrule
\end{tabular}
\end{table}
""" % "\n".join(blocks[:-1])
write("tab3_real", t3)
meta["tab3"] = used

# ---------- Appendix: all real-data scores, all sets ----------
lab = common.read(results, "methods.csv").set_index("method").label
real_sets = [("c10h_resnet20", 2000, "CIFAR-10H, ResNet-20"), ("c10h_resnet32", 2000, "CIFAR-10H, ResNet-32"),
             ("c10h_resnet44", 2000, "CIFAR-10H, ResNet-44"), ("c10h_resnet56", 2000, "CIFAR-10H, ResNet-56"),
             ("20ng_K5_mlp_on_tfidf_svd", 1000, "20 Newsgroups topics, $K=5$"),
             ("20ng_K10_mlp_on_tfidf_svd", 1000, "20 Newsgroups topics, $K=10$")]
SHORT = [("LogisticNormal-HPD", "LN-HPD"), ("Dirichlet-HPD", "Dir.-HPD"), ("@Aitchison", "@Ait."),
         ("@Lebesgue", "@Leb."), (", dispersion model", ", disp. model"), (" (global ellipsoid)", " (global)"),
         ("(min yhat terciles)", "(min $\\hat y$)"), ("KL(y||yhat)", "KL$(y\\,\\|\\,\\hat y)$"), ("dispersion-normalised", "disp.-normalised")]


def short(l):
    for a, b in SHORT:
        l = l.replace(a, b)
    return l


allmeta = []
parts = []
for gi, grp in enumerate([real_sets[0:2], real_sets[2:4], real_sets[4:6]]):
    rows = []
    for ds, nc, name in grp:
        s = rs[(rs.dataset == ds) & (rs.n_cal == nc) & (rs.eps == 1e-3)].sort_values(["family", "method"])
        ns = int(s.n_splits.max())
        allmeta.append({"dataset": ds, "n_cal": nc, "n_splits": ns, "n_scores": int(len(s))})
        rows.append(r"\multicolumn{6}{l}{\emph{%s}, $n_{\mathrm{cal}}=%d$, %d splits} \\" % (name, nc, ns))
        for m, t in s.set_index("method").iterrows():
            rows.append(" & ".join([short(lab[m]).replace("&", r"\&").replace("_", r"\_"),
                pm(t.coverage_mean, t.coverage_ci_lo, t.coverage_ci_hi, 3),
                pm(t.worst_gap_mean, t.worst_gap_ci_lo, t.worst_gap_ci_hi, 3),
                pm(t.logvolL_mean_finite, t.logvolL_ci_lo, t.logvolL_ci_hi, 1),
                pm(t.logvolAd_mean_finite, t.logvolAd_ci_lo, t.logvolAd_ci_hi, 1),
                f"{100*t.logvolAd_frac_neginf:.0f}"]) + r" \\")
        rows.append(r"\addlinespace")
    cap = ("All scores on the real data of Table~\\ref{tab:real}; same conventions. Dir.: Dirichlet, LN: logistic-normal; @Leb., @Ait.: reference measure of the HPD region; disp.: dispersion; Mondrian strata: terciles of the smallest coordinate of $\\hat y$." if gi == 0
           else "All scores on the real data, continued.")
    parts.append(r"""\begin{table}[p]
\caption{%s}
\label{tab:real-all%s}
\centering\footnotesize
\setlength{\tabcolsep}{3pt}
\begin{tabular}{@{}p{1.75in}cccc r@{}}
\toprule
 & coverage & worst-stratum gap & $\log\mathrm{vol}_{\mathrm{Leb}}$ & $\log\mathrm{vol}_{\mathrm{Ait,trunc}}$ & \%% $-\infty$ \\
\midrule
%s
\bottomrule
\end{tabular}
\end{table}
""" % (cap, "" if gi == 0 else "-" + "abc"[gi], "\n".join(rows[:-1])))
write("tabA_real_all", "\n".join(parts))
meta["tabA_real_all"] = allmeta

# ---------- Appendix: per-cell contrast (i) with CIs ----------
cc = common.read(results, "contrast_i_regret_synth.csv")
cc = cc[(cc.n_redraws >= 8) & cc.measure.isin(["lebesgue", "aitchison"])]
undefined = []
def cell_rows(g_all, m):
    out = []
    for ds, g_ in g_all.groupby("dataset", sort=False):
        cs = []
        for f in FAM:
            t = g_[(g_.measure == m) & (g_.family == f)]
            if t.empty:
                cs.append("--")
            elif t.frac_finite.iloc[0] == 0:
                cs.append(r"$\infty$")
            else:
                t = t.iloc[0]
                if np.isnan(t.regret_ci_lo) or np.isnan(t.regret_ci_hi):
                    # fewer than two finite redraws: mean from the finite ones, interval undefined
                    cs.append(f"{t.regret_mean:.2f}".replace("-", "$-$") + r"\,{\scriptsize[n/a]}$^\dagger$")
                    undefined.append((t.dataset, t.family, t.measure, int(round(t.frac_finite * t.n_redraws)), int(t.n_redraws)))
                    continue
                cs.append(f"{t.regret_mean:.2f}".replace("-", "$-$")
                          + r"\,{\scriptsize[%s, %s]}" % (f"{t.regret_ci_lo:.2f}".replace("-", "$-$"), f"{t.regret_ci_hi:.2f}".replace("-", "$-$"))
                          + ("*" if t.frac_finite < 1 else ""))
        out.append(ds.replace("_", r"\_") + " & " + " & ".join(cs) + r" \\")
    return out


# one float per noise family (a table that fits a page each; no longtable package needed);
# the first carries the label that the main text refers to
cap = (r"Per-cell regret of each family's best member (nats), with 95\,\%% percentile intervals over calibration redraws, "
       r"as in Table~\ref{tab:contrast-i}: %s. Cell names: noise family, $D$, regime, dispersion heterogeneity. "
       r"$\infty$: every redraw had infinite Aitchison volume; $*$: some redraws infinite, mean over the finite ones; $\dagger$: at most one redraw finite, so the interval is undefined (n/a) and the value is that redraw's.")
floats_ = []
for i, nf in enumerate(NF):
    sub = cc[cc.noise_family == nf]
    if sub.empty:
        continue
    body_ = []
    for m, mname in [("lebesgue", "Lebesgue measure"), ("aitchison", "Aitchison measure")]:
        body_.append(r"\multicolumn{5}{l}{\emph{%s}} \\" % mname)
        body_ += cell_rows(sub, m)
        body_.append(r"\addlinespace")
    lab_ = r"\label{tab:contrast-i-cells}" if not floats_ else ""
    floats_.append(r"""\begin{table}[t]
\caption{%s}
%s
\centering\scriptsize
\setlength{\tabcolsep}{3pt}
\begin{tabular}{l cccc}
\toprule
cell & metric & log-ratio & density & modifier \\
\midrule
%s
\bottomrule
\end{tabular}
\end{table}
""" % ((cap % ("%s noise" % NF[nf]) if not floats_ else r"Per-cell regret, " + NF[nf] + r" noise (Table~\ref{tab:contrast-i-cells}, continued); same conventions."),
       lab_, "\n".join(body_[:-1])))
write("tabA_contrast_i_cells", "\n".join(floats_))
meta["tabA_cells"] = {"floats": len(floats_), "cells": int(cc.dataset.nunique()),
                      "undefined_interval_cells": [list(u) for u in undefined]}



# ---------- Table 4: Track C ----------
tc = common.read(results, "trackc_summary.csv")
sel = [("LAC", "LAC"), ("L1", "TV, Hellinger, KL, $L_\\infty$ (same sets as LAC)"), ("L2", "$L_2$ on one-hot targets"),
       ("APS", "APS"), ("RAPS_0.1_2", "RAPS ($\\lambda=0.1$, $k_{\\mathrm{reg}}=2$)"),
       ("classwise_LAC", "class-conditional LAC"), ("clustered_LAC_5", "clustered LAC (5 clusters)"),
       ("ilrL2_1e-6", "ILR-L2, $\\varepsilon=10^{-6}$"), ("ilrL2_1e-4", "ILR-L2, $\\varepsilon=10^{-4}$"),
       ("ilrL2_1e-2", "ILR-L2, $\\varepsilon=10^{-2}$"), ("ilrLinf_1e-4", "ILR-$L_\\infty$, $\\varepsilon=10^{-4}$")]
blocks = []
used = []
for model in ["resnet20", "resnet56"]:
    t = tc[(tc.model == model) & (tc.alpha == 0.1) & (tc.n_cal == 2000)].set_index("method")
    blocks.append(r"\multicolumn{6}{l}{\emph{CIFAR-10, %s}, test accuracy %.3f, $n_{\mathrm{cal}}=2000$, %d splits} \\" % (
        model.replace("resnet", "ResNet-"), t.acc.iloc[0], int(t.n_splits.max())))
    used.append({"model": model, "n_splits": int(t.n_splits.max())})
    for m, labl in sel:
        r = t.loc[m]
        blocks.append(" & ".join([labl, pm(r.cov_mean, r.cov_ci_lo, r.cov_ci_hi, 3), pm(r.size_mean, r.size_ci_lo, r.size_ci_hi, 3),
                                  pm(r.ssc_min_mean, r.ssc_min_ci_lo, r.ssc_min_ci_hi, 3),
                                  pm(r.cc_gap_mean, r.cc_gap_ci_lo, r.cc_gap_ci_hi, 3),
                                  pm(r.size_minus_LAC_mean, r.size_minus_LAC_ci_lo, r.size_minus_LAC_ci_hi, 3)]) + r" \\")
    blocks.append(r"\addlinespace")
write("tab4_trackc", r"""\begin{table}[t]
\caption{Track C (hard labels, CIFAR-10 test set, one-hot targets), $\alpha=0.1$. Mean over random calibration/test splits $\pm$ half-width of the 95\,\%% interval over splits. Set size: mean number of classes in the set; size-stratified coverage: the lowest coverage among the size classes $\{1\},\{2\},\{3,4\},\{5,\dots,10\}$ (higher is better); class-conditional gap: $1-\alpha$ minus the lowest per-class coverage (lower is better); last column: paired difference of mean set size to LAC. For one-hot targets TV, Hellinger, KL and $L_\infty$ give exactly the LAC sets (unit test; fraction of identical sets 1.000).}
\label{tab:trackc}
\centering\footnotesize
\setlength{\tabcolsep}{3pt}
\begin{tabular}{@{}p{1.35in}ccccc@{}}
\toprule
 & coverage & set size & size-strat.\ coverage & class-cond.\ gap & size $-$ LAC \\
\midrule
%s
\bottomrule
\end{tabular}
\end{table}
""" % "\n".join(blocks[:-1]))
meta["tab4"] = used

# ---------- Appendix: C0 null-law check ----------
cb = common.read(results, "coverage_band.csv")
cs = common.read(results, "coverage_synth.csv")
cs = cs[cs.band_applies]
lines = []
def null_row(label, a, b):
    left = ["--", "--", "--"] if b.empty else [f"{len(b):,}", f"{100*b.in_band99.mean():.1f}", f"{100*b.in_band95.mean():.1f}"]
    return " & ".join([label] + left + [f"{len(a)}", f"{100*(a.ks_p < 0.01).mean():.1f}", "--" if a.frac_outside99.isna().all() else f"{100*a.frac_outside99.mean():.2f}"]) + r" \\"
mond = cb.modifier == "mondrian"
for f in FAM + ["external"]:
    a = cb[(cb.family == f) & ~mond]
    b = cs[cs.family == f]
    if a.empty and b.empty:
        continue
    lines.append(null_row("normalised" if f == "modifier" else f, a, b))
lines.append(null_row("Mondrian", cb[mond], cs.iloc[:0]))
lines.append(r"\midrule")
lines.append(null_row("all", cb, cs))
meta["tabA_null_band"] = {"runs": int(len(cs)), "pairs": int(len(cb)), "pairs_ks_lt_0.01": int((cb.ks_p < 0.01).sum()),
                          "pairs_no_mondrian": int((~mond).sum()), "pairs_no_mondrian_ks_lt_0.01": int((cb[~mond].ks_p < 0.01).sum())}
write("tabA_null_band", r"""\begin{table}[t]
\caption{Null-law check of marginal coverage (claim C0), synthetic cells, $n_{\mathrm{cal}}=500$. Left: share of runs whose pooled test coverage ($n_{\mathrm{test}}=20\,000$) lies inside the 99\,\%% and 95\,\%% Beta-binomial band (expected 99 and 95). Right: with the predictor fixed and $K=200$ calibration redraws per cell and score, the share of (cell, score) pairs with KS $p<0.01$ against the exact $\mathrm{Beta}(n+1-l,l)$ law (expected 1) and the mean share of redraws outside the 99\,\%% band (expected 1). The Mondrian scores (L2\_m, ILR-L2\_m) have no pooled-coverage band (the marginal band does not apply to them), so they appear only on the right, in their own row; the other rows of the right block are the 630 pairs of the 21 remaining scores (11 with $p<0.01$, 1.7\,\%%; all 690 pairs: 11, 1.6\,\%%). Last row: all runs and pairs; the outside-band share averages the pairs that have a band.}
\label{tab:null-band}
\centering\footnotesize
\setlength{\tabcolsep}{4pt}
\begin{tabular}{l rcc rcc}
\toprule
 & \multicolumn{3}{c}{test coverage vs band} & \multicolumn{3}{c}{fixed predictor, $K$ redraws} \\
\cmidrule(lr){2-4}\cmidrule(lr){5-7}
family & runs & \%% in 99\,\%% & \%% in 95\,\%% & pairs & \%% KS $p<0.01$ & \%% outside 99\,\%% \\
\midrule
%s
\bottomrule
\end{tabular}
\end{table}
""" % "\n".join(lines))



# ---------- Appendix: calibration-size sweep (synthetic, D = 5) ----------
sn = common.read(results, "sweep_n_synth.csv")
REP = [("L2", "L2"), ("ilrL2", "ILR-L2"), ("dirL", "Dirichlet-HPD"), ("lnL", "logistic-normal HPD"), ("ilrL2_n", "ILR-L2, normalised")]
NS = [100, 500, 2000]
body = []
for ds, g_ in sn.groupby("dataset", sort=False):
    g_ = g_.set_index(["method", "n_cal"])
    if not all((m, n) in g_.index for m, _ in REP for n in NS):
        continue
    info = g_.iloc[0]
    body.append(r"\multicolumn{7}{l}{\emph{%s noise, %s, het.\ %.1f}} \\" % (NF.get(info.family_noise, info.family_noise), info.regime, info.het))
    for m, lab in REP:
        cells_ = []
        for col in ["regret_lebesgue", "worst_gap"]:
            for n in NS:
                t = g_.loc[(m, n)]
                cells_.append(pm(t[col + "_mean"], t[col + "_ci_lo"], t[col + "_ci_hi"], 2))
        body.append(" & ".join([lab] + cells_) + r" \\")
    body.append(r"\addlinespace")
write("tabA_sweep_n", r"""\begin{table}[t]
\caption{Calibration-size sweep, $D=5$, dispersion heterogeneity $0.7$, $\alpha=0.1$: regret under Lebesgue measure (nats; left) and worst-stratum coverage gap (right) at $n_{\mathrm{cal}}\in\{100,500,2000\}$, for family representatives fixed in advance. Mean over calibration redraws $\pm$ half-width of the 95\,\%% bootstrap interval; at least %d redraws per entry. The Aitchison regret is infinite in a share of the redraws for the metric and log-ratio scores and is not tabulated here. ``--'': no finite log-volume was obtained for this score in any redraw.}
\label{tab:sweep-n}
\centering\scriptsize
\setlength{\tabcolsep}{2pt}
\begin{tabular}{@{}l ccc ccc@{}}
\toprule
 & \multicolumn{3}{c}{regret, Lebesgue} & \multicolumn{3}{c}{worst-stratum gap} \\
\cmidrule(lr){2-4}\cmidrule(lr){5-7}
score & $n=100$ & $n=500$ & $n=2000$ & $n=100$ & $n=500$ & $n=2000$ \\
\midrule
%s
\bottomrule
\end{tabular}
\end{table}
""" % (int(sn[sn.method.isin([m for m, _ in REP])].n_redraws.min()), "\n".join(body[:-1])))
meta["tabA_sweep_n"] = {"cells": int(sn.dataset.nunique()), "min_redraws": int(sn[sn.method.isin([m for m, _ in REP])].n_redraws.min())}

# ---------- Appendix: zero-replacement sweep on the zero-heavy synthetic cells ----------
se = common.read(results, "sweep_eps_synth.csv")
EPS = sorted(se.eps.unique())
body = []
for m, lab in REP + [("L2_m", "L2, Mondrian")]:
    d_ = se[se.method == m]
    if d_.empty:
        continue
    cells_ = []
    for e in EPS:
        v = d_[d_.eps == e].worst_gap_mean.dropna()
        cells_.append(f"{v.median():.2f}" + r"\,{\scriptsize[%.2f, %.2f]}" % (v.quantile(0.25), v.quantile(0.75)) if len(v) else "--")
    body.append(" & ".join([lab] + cells_) + r" \\")
write("tabA_sweep_eps", r"""\begin{table}[t]
\caption{Zero-replacement sweep on the zero-heavy multinomial cells ($%d$ cells: $D\in\{3,5,10\}$, three regimes, heterogeneity $0/0.7$; no oracle, so only the conditional-coverage gap is available): worst-stratum gap against the replacement constant $\varepsilon$. Median over cells of the per-cell mean over calibration redraws, with the interquartile range over cells in brackets; at least %d redraws per cell. Scores are fixed in advance. Fig.~\ref{fig:eps}c shows the same numbers.}
\label{tab:sweep-eps}
\centering\scriptsize
\setlength{\tabcolsep}{2pt}
\begin{tabular}{@{}l %s@{}}
\toprule
score & %s \\
\midrule
%s
\bottomrule
\end{tabular}
\end{table}
""" % (se.dataset.nunique(), int(se.n_redraws.min()), "c" * len(EPS),
       " & ".join(r"$\varepsilon=10^{%d}$" % round(np.log10(e)) if np.log10(e).is_integer() or abs(np.log10(e) - round(np.log10(e))) < 1e-9 else r"$\varepsilon=%.2g$" % e for e in EPS),
       "\n".join(body)))
meta["tabA_sweep_eps"] = {"cells": int(se.dataset.nunique()), "min_redraws": int(se.n_redraws.min())}

# ---------- Appendix: baselines of Sec. 5 (dispersion normalisation, Gibbs-Cherian-Candes, local ellipsoid) ----------
fx = common.read(results, "fix_cost_synth.csv")
FIXES = [("L2_n", r"$L_2$, dispersion-normalised"), ("L2_gcc", r"$L_2$, Gibbs--Cherian--Cand\`es"),
         ("ilrL2_n", r"ILR-$L_2$, dispersion-normalised"), ("ilrL2_gcc", r"ILR-$L_2$, Gibbs--Cherian--Cand\`es"),
         ("mahal_n", r"ILR local ellipsoid")]
rng = np.random.default_rng(0)


def med_ci(v, B=4000):
    """median over cells and its percentile bootstrap 95 % interval over cells"""
    v = np.asarray(v, float)
    v = v[~np.isnan(v)]
    if len(v) == 0:
        return None
    bs = np.median(rng.choice(v, (B, len(v))), axis=1)
    return np.median(v), np.quantile(bs, 0.025), np.quantile(bs, 0.975), len(v), int((v < 0).sum())


def mc(x, nd=3):
    f = lambda a: (f"{a:.{nd}f}" if round(a, nd) != 0 else f"{0:.{nd}f}").replace("-", "$-$")
    return f(x[0]) + r"\,{\scriptsize[%s, %s]}" % (f(x[1]), f(x[2]))


body = []
fmeta = {}
for fk, fl in FIXES:
    for hi, het in enumerate((0.0, 0.7)):
        s = fx[(fx.fixed == fk) & (fx.het == het)]
        g = med_ci(s.d_worst_gap_mean)
        r_ = med_ci(s.d_regret_lebesgue_mean)
        cs = [fl if hi == 0 else "", "%g" % het, str(s.dataset.nunique()), mc(g), "%d" % g[4],
              mc(r_, 2) if r_ else "--", str(r_[3]) if r_ else "--"]
        fmeta[f"{fk}_het{het}"] = {"cells": int(s.dataset.nunique()), "gap": g, "regret": r_,
                                   "redraws_min": int(s.n_redraws.min())}
        body.append(" & ".join(cs) + r" \\" + (r" \addlinespace" if hi == 1 else ""))
write("tabA_fixes_baselines", r"""\begin{table}[t]
\caption{Baselines of Section~\ref{sec:setup} on the synthetic cells: paired change from the plain score (negative = the fix helps), per cell the mean over %d calibration redraws, then the median over cells with its 95\,\%% percentile bootstrap interval over cells. $h$: dispersion heterogeneity of the cell. \emph{Gap}: worst-stratum coverage gap (largest over four stratifications); $n$ cells, ``falls'': the number of them in which it falls. \emph{Regret}: Lebesgue log-volume (nats), over the $n_R$ cells that have an oracle volume (the multinomial cells have none and are left out). The Gibbs--Cherian--Cand\`es threshold and the local ellipsoid were run only for $D\in\{3,5\}$ (%d cells per heterogeneity), the other fixes for $D\in\{3,5,10\}$ (%d); cells pool the noise families and regimes. Cells are not independent samples; read the intervals as spread over the cell design.}
\label{tab:fixes-baselines}
\centering\scriptsize
\setlength{\tabcolsep}{3.5pt}
\begin{tabular}{l c r cr cr}
\toprule
fix & $h$ & $n$ & $\Delta$ gap & falls & $\Delta$ regret & $n_R$ \\
\midrule
%s
\bottomrule
\end{tabular}
\end{table}
""" % (int(fx.n_redraws.min()), fx[(fx.fixed == "L2_gcc") & (fx.het == 0)].dataset.nunique(),
       fx[(fx.fixed == "L2_n") & (fx.het == 0)].dataset.nunique(), "\n".join(body)))
meta["tabA_fixes_baselines"] = fmeta


common.sidecar(f"{out}/tables", results,
               ["contrast_i_regret_synth.csv", "contrast_ii_gap_synth.csv", "real_summary.csv", "cells.csv",
                "methods.csv", "trackc_summary.csv", "coverage_band.csv", "coverage_synth.csv",
                "headline_synth.csv", "sweep_n_synth.csv", "sweep_eps_synth.csv", "fix_cost_synth.csv"], meta)
