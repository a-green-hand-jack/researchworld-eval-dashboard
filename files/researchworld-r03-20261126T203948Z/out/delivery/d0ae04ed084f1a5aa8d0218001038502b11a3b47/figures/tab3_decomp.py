"""Tab 3 (C2): which decision matters. Family-held-out, random 20% targets, per-benchmark squared error in z units.

Main table (tab3_decomp.tex): the eight contrasts of claims.csv. Each row names an arm X and the arm Y it is compared with (selection rows: PPCA inference, X vs random; inference rows: random selection, X vs PPCA);
the cell is the paired advantage err(Y) - err(X) (positive = X has the lower error) with its 95% family-clustered bootstrap CI
(paired.csv; the stored difference is A - B for `pair = A-vs-B|...`, flipped here where X is B), at k = 3, 10, 24; the last column
counts the k-cells (grid points of the k sweep; those where the pool is exhausted are void and excluded by claims.csv) at which
X is better / inconclusive / worse (claims.csv: CI excludes 0 on the claimed side / contains 0 / excludes 0 on the other side).
Bold = CI excludes 0.
Appendix (tab3_decomp_shares.tex): block-level variance shares of the selection x inference grid (decomposition.csv: mean+offset,
ridge, Soft-Impute, PPCA; decomposition_model_arms.csv: the three model-based arms only). OLS-on-factors arms are left out of both
grids (unstable near k ~ r+1). The same two tables for HELM-MMLU go to tab3_decomp_helm.tex / tab3_decomp_shares_helm.tex.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

a = common.parse(__doc__)
dec = common.load(a.results, "decomposition.csv")
decm = common.load(a.results, "decomposition_model_arms.csv")
pr = common.load(a.results, "paired.csv")
cl = common.load(a.results, "claims.csv")
prelim = common.require_final(a.results, ["decomposition.csv", "decomposition_model_arms.csv", "paired.csv", "claims.csv"], a.preliminary)
KS = [3, 10, 24]
W = len(KS) + 2
# claim_id -> (label, pair key in paired.csv, sign: +1 if the stored difference is already err(Y)-err(X))
CLAIMS = [("sel_greedyA", r"greedy A / random", "random-vs-greedyA|ppca", 1),
          ("sel_wrapper", r"wrapper / random", "random-vs-wrapper|ppca", 1),
          ("sel_highvar", r"high-var. / random", "random-vs-highvar|ppca", 1),
          ("sel_qr", r"pivoted QR / random", "random-vs-qr|ppca", 1),
          ("inf_ridge", r"ridge / PPCA", "ridge-vs-ppca|random", -1),
          ("inf_softimp", r"Soft-Impute / PPCA", "softimp-vs-ppca|random", -1),
          ("inf_offset", r"mean+offset / PPCA", "offset-vs-ppca|random", -1),
          ("joint", r"greedy A+ridge / rand.+PPCA", "greedyA+ridge-vs-random+ppca", -1)]
SH = [("share_selection", "selection"), ("share_inference", "inference"), ("share_interaction", "interaction"),
      ("share_residual", "residual")]
hdr = " & ".join(f"$k={k}$" for k in KS)


def fmt(x):
    """3 decimals, no leading zero (|x| < 1 throughout); proper minus sign"""
    t = f"{abs(x):.3f}".lstrip("0")
    return ("$-$" if x < 0 and float(f"{abs(x):.3f}") > 0 else "") + t


def ntok(x):
    return 0 if not isinstance(x, str) else len(x.split())


def contrasts(m, mn):
    c = cl[(cl.matrix == m) & (cl.split == "family")].set_index("claim_id")
    p = pr[(pr.matrix == m) & (pr.split == "family")]
    L = [rf"\multicolumn{{{W}}}{{l}}{{\textit{{{mn}}}}} \\", rf"X / Y & {hdr} & k-cells $>$/tie/$<$ \\", r"\cmidrule(lr){2-" + str(W - 1) + r"}\cmidrule(l){" + str(W) + "-" + str(W) + "}"]
    for cid, lab, key, sg in CLAIMS:
        cells = []
        for k in KS:
            r = p[(p.pair == key) & (p.k == k)]
            if r.empty:
                cells.append("--"); continue
            r = r.iloc[0]
            d, lo, hi = (r["diff"], r.lo, r.hi) if sg > 0 else (-r["diff"], -r.hi, -r.lo)
            t = f"{fmt(d)} ({fmt(lo)},{fmt(hi)})"
            cells.append(rf"\textbf{{{t}}}" if (lo > 0 or hi < 0) else t)
        q = c.loc[cid]
        L.append(f"{lab} & " + " & ".join(cells) + f" & {int(q.n_cells_hold)}/{ntok(q.fail_k_inconclusive)}/{ntok(q.fail_k_reversed)}" + r" \\")
    return L


def shares(m, mn):
    d = dec[(dec.matrix == m) & (dec.split == "family")]
    dm = decm[(decm.matrix == m) & (decm.split == "family")]
    Wd = len(KS) + 1
    L = [rf"\multicolumn{{{Wd}}}{{l}}{{\textit{{{mn}}}}} \\", rf" & {hdr} \\", r"\cmidrule(lr){2-" + str(Wd) + "}"]
    for dd, title in ((d, r"variance share, \%: mean + offset, ridge, Soft-Impute, PPCA"),
                      (dm, r"variance share, \%: model-based arms only (ridge, Soft-Impute, PPCA)")):
        L.append(rf"\multicolumn{{{Wd}}}{{l}}{{{title}}} \\")
        for col, lab in SH:
            L.append(f"\\quad {lab} & " + " & ".join(f"{100 * dd[dd.k == k][col].iloc[0]:.1f}" for k in KS) + r" \\")
    return L


def table(blocks, spec):
    L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{1.8pt}", r"\begin{tabular}{" + spec + "}", r"\toprule"]
    for n, b in enumerate(blocks):
        L += b
        if n < len(blocks) - 1:
            L.append(r"\midrule")
    return L + [r"\bottomrule", r"\end{tabular}", r"\endgroup"]


os.makedirs(a.outdir, exist_ok=True)
pre = "% PRELIMINARY\n" if prelim else ""
SPEC_C, SPEC_S = "l" + "c" * len(KS) + "c", "l" + "c" * len(KS)
MATS = [("block60", "MTEB block60", ""), ("helm_mmlu", "HELM-MMLU", "_helm")]
for m, mn, suf in MATS:
    open(os.path.join(a.outdir, f"tab3_decomp{suf}.tex"), "w").write(pre + "\n".join(table([contrasts(m, mn)], SPEC_C)) + "\n")
    open(os.path.join(a.outdir, f"tab3_decomp_shares{suf}.tex"), "w").write(pre + "\n".join(table([shares(m, mn)], SPEC_S)) + "\n")
open(os.path.join(a.outdir, "tab3_decomp.md"), "w").write(
    "Tab 3 proposed caption (block60; HELM-MMLU is tab3_decomp_helm.tex in the appendix): Which decision matters, family-held-out, random 20% targets, "
    "per-benchmark squared error in z units. Each row compares an arm X with the arm Y after the slash (selection rows use PPCA inference, inference rows random selection); cells are the paired advantage "
    "err(Y) - err(X) at k = 3, 10, 24 (positive = X has the lower error) with 95% family-clustered bootstrap CIs; bold = CI excludes 0. "
    "Last column ($>$/tie/$<$): number of k-cells (k = 1 ... pool size, void cells excluded) at which X is better / the CI contains 0 / X is worse. "
    "Appendix Tab A3 (tab3_decomp_shares.tex): block-level variance shares of the selection x inference grid: over mean + offset, ridge, Soft-Impute, PPCA the inference "
    "share is mostly the gap between mean + offset and the model-based arms; over the three model-based arms alone, selection is the larger share at every k in 3, 10, 24 on block60 "
    "(see the file). Shares are block-level (`share_*`); the residual is between-model variation.\n")
common.provenance(a.results, a.outdir, "tab3_decomp", ["decomposition.csv", "decomposition_model_arms.csv", "paired.csv", "claims.csv"])
