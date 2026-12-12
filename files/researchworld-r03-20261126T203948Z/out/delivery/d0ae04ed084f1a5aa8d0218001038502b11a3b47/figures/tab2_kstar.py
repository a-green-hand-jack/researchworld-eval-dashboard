"""Tab 2 (C1): k*_eps predicted from the history vs realized (family-held-out, PPCA inference).

Reads results/kstar.csv: split=family, target_set=random20, floor_type=F_hist (the pre-declared floor),
inference=ppca, selection greedyA and random. Cell: `predicted / realized`; `n.r.` = the realized
error never came within (1+eps)F_hist on the k grid (a finding, not a missing value); `--` = no
prediction reached (1+eps)F on the grid. Column E(kmax)/F is the realized error at the largest k.
Main table (tab2_kstar.tex): cells against the pre-declared F_hist, realized k* mostly `n.r. (x%)`. Appendix table (tab2b_kstar_fcv.tex, post hoc): predicted / realized k* against F_cv, the family-grouped cross-validated error of the history fit made from the
history alone (results/kstar_fcv.csv, pooled variant), with 95% family-bootstrap intervals of the realized k*; column F_cv/F_hist is
that floor over F_hist. The complete_S variant is written to tab2_kstar_fcv_complete.tex (appendix). F_cal (built from the realized
error at kmax, so agreement with it is partly circular) is not used.
Also writes tab2_kstar.md: what the table shows and the not-reached resample shares.
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

a = common.parse(__doc__)
ks = common.done_rows(common.load(a.results, "kstar.csv"))
prelim = common.require_final(a.results, ["kstar.csv", "kstar_fcv.csv"], a.preliminary)
kf = common.done_rows(common.load(a.results, "kstar_fcv.csv"))
kf = kf[(kf.split == "family") & (kf.target_set == "random20") & (kf.inference == "ppca")]
ks = ks[(ks.split == "family") & (ks.target_set == "random20") & (ks.inference == "ppca")]
FH = ks[ks.floor_type == "F_hist"]      # pre-declared floor: decides reached / not reached
ks = FH
MET = {"per_bench": "per-benchmark", "aggregate": "mean over T"}
SEL = {"greedyA": "greedy A", "random": "random"}
EPS = sorted(set(ks.eps))


def num(x):
    return "--" if not np.isfinite(x) else f"{x:.0f}"


def real_cv(r):
    """realized k* under F_cv with its 95% interval; n.r. side of an interval = more than 2.5% of resamples never cross."""
    if r.status not in ("ok", "reached"):
            return f"n.r.\\,({100 * r.frac_not_reached:.0f}\\%)"
    lo = num(r.kstar_real_lo) if np.isfinite(r.kstar_real_lo) else "n.r."
    hi = num(r.kstar_real_hi) if np.isfinite(r.kstar_real_hi) else "n.r."
    return f"{num(r.kstar_real)} [{lo},{hi}]"


def cell(r, c):
    return f"{num(c.kstar_pred)} / {real_cv(c)}"


HEAD = [r"\begingroup\footnotesize\setlength{\tabcolsep}{3.2pt}",
        r"\begin{tabular}{lllc" + "l" * len(EPS) + "}", r"\toprule"]
EPSHEAD = " & ".join(rf"$\varepsilon={100 * e:g}\%$" for e in EPS)
mats = [m for m in ["block60", "helm_mmlu"] if m in set(ks.matrix)]
fr = []
nb = 0


def body(floor_name, col4, rows_for):
    """rows of one block: cell = predicted / realized against the block's floor; col4(h, f) fills the fourth column"""
    global nb
    out = []
    for n, m in enumerate(mats):
        for met in MET:
            for sel in SEL:
                q = lambda D, e: D[(D.matrix == m) & (D.metric == met) & (D.selection == sel) & (D.eps == e)]
                h, c = rows_for(q)
                if h is None:
                    continue
                if floor_name == "F_cv":
                    fr.extend(r.frac_not_reached for r in h)
                lab1 = m.replace("_", r"\_") if (met == "per_bench" and sel == "greedyA") else ""
                lab2 = MET[met] if sel == "greedyA" else ""
                out.append(f"{lab1} & {lab2} & {SEL[sel]} & {col4(h, c)} & " + " & ".join(cell(a_, b_) for a_, b_ in zip(h, c)) + r" \\")
        if n < len(mats) - 1:
            out.append(r"\addlinespace")
    return out


def rows_cv(name):
    def f(q):
        D = kf[kf.floor_type == name]
        if any(q(D, e).empty for e in EPS):
            return None, None
        return [q(kf[kf.floor_type == "F_hist"], e).iloc[0] for e in EPS], [q(D, e).iloc[0] for e in EPS]
    return f


ratio_hist = lambda h, c: f"{h[0].err_at_kmax / h[0].floor:.2f}"
ratio_cv = lambda h, c: f"{c[0].floor / h[0].floor:.2f}"
ratio_both = lambda h, c: f"{h[0].err_at_kmax / h[0].floor:.2f} & {c[0].floor / h[0].floor:.2f}"


def rows_hist(q):
    h = [q(FH, e).iloc[0] for e in EPS]
    return h, h


HEAD_H = HEAD[:1] + [r"\begin{tabular}{lllc" + "l" * len(EPS) + "}", r"\toprule"]
lines = HEAD_H + [r"Matrix & Targets & Selection & $\frac{E(k_{\max})}{F_{\rm hist}}$ & " + EPSHEAD + r" \\", r"\midrule"]
lines += body("F_hist", ratio_hist, rows_hist)
HEAD6 = HEAD[:1] + [r"\begin{tabular}{lllcc" + "l" * len(EPS) + "}", r"\toprule"]
lcv = HEAD6 + [r"Matrix & Targets & Selection & $\frac{E(k_{\max})}{F_{\rm hist}}$ & $\frac{F_{\rm cv}}{F_{\rm hist}}$ & " + EPSHEAD + r" \\", r"\midrule"]
lcv += body("F_cv", ratio_both, rows_cv("F_cv"))
TAIL = [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
nok = sum(r.status == "ok" for r in FH.itertuples() if r.matrix in mats and r.selection in SEL)
os.makedirs(a.outdir, exist_ok=True)
PRE = "% PRELIMINARY\n" if prelim else ""
open(os.path.join(a.outdir, "tab2_kstar.tex"), "w").write(PRE + "\n".join(lines + TAIL) + "\n")
open(os.path.join(a.outdir, "tab2b_kstar_fcv.tex"), "w").write(PRE + "\n".join(lcv + TAIL) + "\n")
# appendix: the literal reading of F_cv (rows with every benchmark of C minus T and of T observed)
lc = HEAD + [r"Matrix & Targets & Selection & $\frac{F_{\rm cv,c}}{F_{\rm hist}}$ & " + EPSHEAD + r" \\", r"\midrule"]
lc += body("F_cv_complete", ratio_cv, rows_cv("F_cv_complete"))
open(os.path.join(a.outdir, "tab2_kstar_fcv_complete.tex"), "w").write(PRE + "\n".join(lc + TAIL) + "\n")


def cv_cells(name):
    D = kf[(kf.floor_type == name) & kf.matrix.isin(mats) & kf.selection.isin(list(SEL))]
    return D


def summary(name):
    D = cv_cells(name)
    reached = int((D.status == "reached").sum())
    both = D[D.kstar_pred.notna() & D.kstar_real.notna()]
    ratio = both.kstar_pred / both.kstar_real
    return len(D), reached, len(both), int((ratio > 1).sum()), int((ratio < 1).sum()), int((ratio == 1).sum()), ratio.min(), ratio.max(), int(D.kstar_pred.isna().sum())


nD, nreach, nboth, nover, nunder, ntie, rmin, rmax, nnopred = summary("F_cv")
cD, creach, cboth, cover, cunder, ctie, cmin, cmax, cnopred = summary("F_cv_complete")
rat = kf[(kf.floor_type == "F_cv")].merge(kf[kf.floor_type == "F_hist"], on=["matrix", "metric", "selection", "eps"], suffixes=("", "_h"))
rat = rat[rat.matrix.isin(mats)].drop_duplicates(["matrix", "metric"])
rr = (rat.floor / rat.floor_h)
# numbers the text quotes: random selection, per-benchmark, pooled F_cv
q = kf[(kf.floor_type == "F_cv") & (kf.metric == "per_bench") & (kf.selection == "random") & kf.matrix.isin(mats)]
quote = "; ".join(f"{m}: realized k* " + " / ".join(num(q[(q.matrix == m) & (q.eps == e)].kstar_real.iloc[0]) for e in EPS[::-1]) + " and predicted "
                  + " / ".join(num(q[(q.matrix == m) & (q.eps == e)].kstar_pred.iloc[0]) for e in EPS[::-1]) for m in mats)
nH = FH[FH.matrix.isin(mats) & FH.selection.isin(list(SEL))]
hreach = int((nH.status == "reached").sum())
hpred = int(nH.kstar_pred.notna().sum())
fr_h = nH.frac_not_reached
md = ("Tab 2 (pre-declared floor F_hist; source `kstar.csv`) proposed caption: Predicted (from the history alone) and realized k*_eps against the pre-declared floor F_hist, "
      "family-held-out, PPCA inference, targets = random 20% of the pool. Each cell: predicted / realized. Realized k* is the first k at which the error is within (1+eps)F_hist; "
      "n.r. (x%) = never within it on the k grid, x = share of family-bootstrap resamples without a crossing (a finding, not a missing value); `--` = the law's prediction never reaches the target on the grid. "
      f"Column 4 is the realized error at the largest k over F_hist: it is above 1+eps in every cell, so the realized k* is not reached in {len(nH) - hreach} of {len(nH)} cells "
      f"(share of resamples without a crossing {fr_h.min():.2f} to {fr_h.max():.2f}); the law predicts a k* in {hpred} of the {len(nH)} cells (against a floor the new rows do not reach). "
      f"The post hoc floor F_cv, against which a k* exists, is Tab 2b (`tab2b_kstar_fcv.tex`).\n"
      f"Tab 2b (`tab2b_kstar_fcv.tex`; post hoc; sources `kstar.csv`, `kstar_fcv.csv`) proposed caption: Predicted (from the history alone) and realized k*_eps, family-held-out, PPCA inference, "
      "targets = random 20% of the pool, against the post hoc floor F_cv. "
      "Each cell: predicted / realized [95% family-bootstrap interval of the realized k*], `--` = the law's prediction never reaches the target on the grid. "
      "F_cv is the family-grouped 5-fold cross-validated error of the history fit on all history rows (pooled variant), computed from the history alone (F_cal, which is built from the realized error at kmax, is not used); the prediction in each cell is made against the same floor. "
      f"F_cv is {rr.min():.2f} to {rr.max():.2f} times F_hist in the four matrix-metric pairs (column 5; both floors in `fcv.csv`); with F_hist the realized k* is not reached in {len(fr) - nok} of {len(fr)} cells (E(kmax)/F_hist in column 4), so F_cv, which lies above E(kmax) in these cells, is the floor against which a k* exists. "
      "In an interval, n.r. = more than 2.5% of resamples never cross (a resample without a crossing counts as k = +inf); n.r. (x%) = the point estimate is not reached either, x = share of resamples without a crossing. "
      f"Counts over the {nD} cells (2 matrices x 2 target metrics x 2 selections x 3 eps): realized reached in {nreach}; the prediction is above the realized k* in {nover} of the {nboth} cells where both exist, "
      f"below in {nunder}, equal in {ntie} (ratio {rmin:.2f} to {rmax:.2f}); the law predicts 'not reached' (`--`) in {nnopred} of {nD}. "
      f"The complete_S variant of F_cv (rows with every benchmark of C minus T and of T observed) is Tab A6: realized reached in {creach} of {cD}, prediction above in {cover} of {cboth}, below in {cunder}, equal in {ctie}.\n"
      f"Numbers the text quotes (eps = 20 / 10 / 5%; random selection, per-benchmark, pooled F_cv): {quote}.\n")
open(os.path.join(a.outdir, "tab2_kstar.md"), "w").write(md)
common.provenance(a.results, a.outdir, "tab2_kstar", ["kstar.csv", "kstar_fcv.csv"])
