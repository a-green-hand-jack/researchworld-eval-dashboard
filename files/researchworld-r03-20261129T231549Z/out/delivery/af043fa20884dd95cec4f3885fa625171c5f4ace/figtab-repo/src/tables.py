"""T1 (data), T2 (primary comparisons), T3 (robustness): LaTeX fragments (tabular only; the caption and float are the paper's).
Reads results/*.csv; every number is computed here from them or copied from the facts files named in the comments."""
import sys
import numpy as np
import pandas as pd

RES, OUT = sys.argv[1], sys.argv[2]
NEG = "$-$"


def f(x, nd=3):
    s = f"{abs(x):.{nd}f}"
    return (NEG if x < 0 and float(s) != 0 else "") + s


def p(x):
    return "$<$0.001" if x < 0.0005 else f"{x:.3f}" if x < 0.995 else "1"


def sigmask(d):
    return (d.p_holm < 0.05) & ((d.ci_lo > 0) | (d.ci_hi < 0))


z = pd.read_csv(f"{RES}/common_rnd20.csv")
zp = z[z.family == "primary"].set_index(["selector", "predictor", "k"])
assert len(zp) == 56

# ---------------- T2 ----------------
lab = {"facility": "facility", "kmedoids": "$k$-medoids", "pivqr": "pivoted QR", "aopt": "leverage greedy"}
KS = [1, 3, 8, 20]
L = [r"\begin{minipage}{\linewidth}\centering{\footnotesize\setlength{\tabcolsep}{3.2pt}",
     r"\begin{tabular}{@{}rl rrr rrr@{}}", r"\toprule",
     r" & & \multicolumn{3}{c}{ridge} & \multicolumn{3}{c}{kNN} \\",
     r"\cmidrule(lr){3-5}\cmidrule(l){6-8}",
     r"$k$ & selector & $\Delta$ & 95\% CI & Holm $p$ & $\Delta$ & 95\% CI & Holm $p$ \\", r"\midrule"]
for i, k in enumerate(KS):
    for j, s in enumerate(["facility", "kmedoids", "pivqr", "aopt"]):
        cells = []
        for pr in ["ridge", "knn"]:
            r = zp.loc[(s, pr, k)]
            sg = bool(sigmask(zp).loc[(s, pr, k)])
            d_ = f(r.diff_common_vs_random)
            d_ = r"\textbf{" + d_ + "}" if sg else d_
            cells += [d_, f"[{f(r.ci_lo)}, {f(r.ci_hi)}]", p(r.p_holm)]
        L.append(f"{k if j == 0 else ''} & {lab[s]} & " + " & ".join(cells) + r" \\")
    if i < len(KS) - 1:
        L.append(r"\addlinespace[2pt]")
L += [r"\bottomrule",
      r"\end{tabular}", r"\par\smallskip{\raggedright $\Delta$: RMSE of the selector minus RMSE of random (z-scale) on the tasks neither revealed; negative favours the selector. Bold: Holm $p<0.05$ over the 56 primary comparisons and the CI excludes 0.\par}}", r"\end{minipage}"]
open(f"{OUT}/T2_primary.tex", "w").write("\n".join(L) + "\n")

# ---------------- T3 ----------------
def sign_agree(a, b):
    return int((np.sign(a) == np.sign(b)).sum())

rows = []
rows.append(("z-scale (main result)", "56", "--", str(int(sigmask(zp).sum())), "--"))
for name, fn in [("Rank-normalised scores", "common_rank_rnd20.csv"), ("Temporal split, 19 test models", "common_temporal_rnd20.csv")]:
    d = pd.read_csv(f"{RES}/{fn}")
    d = d[d.family == "primary"].set_index(["selector", "predictor", "k"])
    assert len(d) == 56
    both = int((sigmask(d) & sigmask(zp.loc[d.index])).sum())
    rows.append((name, "56", str(sign_agree(d.diff_common_vs_random, zp.loc[d.index].diff_common_vs_random)),
                 str(int(sigmask(d).sum())), f"{both} of these in z"))
# sparse history: exploratory, one predictor (rank-r ALS), 20 cells per rho; agreement is with rho = 0 of the same run
sp = pd.read_csv(f"{RES}/common_sparse_rnd20.csv").set_index(["rho", "selector", "k"])
base = sp.loc[0.0]
for rho in (0.3, 0.6):
    d = sp.loc[rho]
    assert len(d) == 20
    nsig = int(((d.ci_lo > 0) | (d.ci_hi < 0)).sum())
    rows.append((f"Sparse history, $\\rho={rho}$", "20", str(sign_agree(d.diff_common_vs_random, base.loc[d.index].diff_common_vs_random)),
                 f"{nsig}$^*$", "vs $\\rho=0$"))
# Open LLM block: cell = (selector, predictor in ridge/kNN, k <= 4); sign of the mean over benchmarks vs the MTEB z-scale cell
for name, fn in [("Open LLM block, family-grouped folds", "matched_olb_grouped_pt.csv"), ("Open LLM block, ungrouped folds", "matched_olb_ungrouped_pt.csv")]:
    o = pd.read_csv(f"{RES}/{fn}")
    o = o[(o.k <= 4) & o.predictor.isin(["ridge", "knn"])]
    g = o.groupby(["selector", "predictor", "k"])
    m = g.sq_err_diff_vs_matched_random.mean()
    allsig = g.apply(lambda t: bool(((t.ci_lo > 0).all() or (t.ci_hi < 0).all())), include_groups=False)
    assert len(m) == 32
    ref = z.set_index(["selector", "predictor", "k"]).loc[m.index].diff_common_vs_random
    rows.append((name, "32", str(sign_agree(m, ref)), f"{int(allsig.sum())}$^*$", "6 benchmarks"))
L = [r"\begin{minipage}{\linewidth}\centering{\footnotesize\setlength{\tabcolsep}{4pt}",
     r"\begin{tabular}{@{}lrrrl@{}}", r"\toprule",
     r"Check & Cells & Same sign as z-scale & Significant & Note \\", r"\midrule"]
for i, r in enumerate(rows):
    L.append(" & ".join(r) + r" \\")
    if i == 0 or i == 2 or i == 4:
        L.append(r"\addlinespace[2pt]")
L += [r"\bottomrule",
      r"\end{tabular}", r"\par\smallskip{\raggedright First three rows: the 56 primary cells, Holm over 56; significant means Holm $p<0.05$ and the CI excludes 0; ``of these in z'' counts the cells also significant on the z-scale. Temporal and sparse rows are exploratory. Sparse history: one predictor (rank-$r$ ALS), 4 selectors $\times$ 5 values of $k$; sign compared with $\rho=0$ of the same run. Open LLM: selector $\times$ \{ridge, kNN\} $\times$ $k\le4$; sign of the mean squared-error difference over the benchmarks, compared with the MTEB z-scale cell. $^*$No multiplicity correction: the CI of the difference excludes 0 (Open LLM: for every benchmark with that cell, on the same side).\par}}", r"\end{minipage}"]
open(f"{OUT}/T3_robustness.tex", "w").write("\n".join(L) + "\n")
print("\n".join(" | ".join(r) for r in rows))

# ---------------- T1 ----------------
T1 = r"""{\footnotesize\setlength{\tabcolsep}{4pt}
\begin{tabular}{@{}p{1.1in}rrp{1.95in}p{1.1in}@{}}
\toprule
Matrix & Models & Tasks & Source and version & Structure \\
\midrule
MTEB dense block & 95 & 188 & MTEB results repository, commit \texttt{6dabbcc}, CC0-1.0; complete block cut from 548 model directories by the peeling rule & top factor 57\%, participation ratio 2.8 \\
MTEB, sparse history & 95 & 188 & the same block; 30\% or 60\% of the training cells removed at random & not measured \\
MTEB, temporal split & 76 / 19 & 188 & the same block; test models are the last 20\% by release date & not measured \\
Open LLM block & 4,476 & 6 & Open LLM Leaderboard \texttt{contents}, revision \texttt{9c09a7c}; no licence stated by the dataset & not measured \\
HELM Lite & 90 & 10 & v1.13.0 core scenarios, pinned release; one of 91 models lacks GSM8K & top factor 63\%, participation ratio 2.3 \\
\bottomrule
\end{tabular}}
"""
open(f"{OUT}/T1_data.tex", "w").write(T1)

# ---------------- T4 (appendix): ridge RMSE at matched evaluation cost ----------------
cm = pd.read_csv(f"{RES}/cost_matched.csv")
cm = cm[cm.predictor == "ridge"]
BUD = [48, 179, 668, 2487]
cm = cm[cm.budget_s.round(0).isin(BUD)].assign(b=lambda t: t.budget_s.round(0).astype(int)).set_index(["selector", "b"])
lab4 = {"cheap": "cheapest first", "aopt_cost": "leverage greedy, cost-weighted", "facility_cost": "facility, cost-weighted",
        "facility": "facility", "aopt": "leverage greedy", "random": "random"}
L = [r"\begin{minipage}{\linewidth}\centering{\footnotesize\setlength{\tabcolsep}{5pt}",
     r"\begin{tabular}{@{}rlrcr@{}}", r"\toprule",
     r"Budget (s) & selector & RMSE & 95\% CI & $k$ \\", r"\midrule"]
for bi, b in enumerate(BUD):
    first = True
    for s in ["cheap", "aopt_cost", "facility_cost", "facility", "aopt", "random"]:
        if (s, b) not in cm.index:
            continue
        r = cm.loc[(s, b)]
        L.append(f"{f'{b:,}' if first else ''} & {lab4[s]} & {r.rmse:.3f} & [{r.ci_lo:.3f}, {r.ci_hi:.3f}] & {int(r.k_median)}" + r" \\")
        first = False
    if bi < len(BUD) - 1:
        L.append(r"\addlinespace[2pt]")
L += [r"\bottomrule", r"\end{tabular}",
      r"\par\smallskip{\raggedright Ridge RMSE (z-scale) on the common targets at equal total evaluation time of the revealed tasks; $k$ is the median number of tasks revealed within the budget. A rule is listed only at the budgets for which the results hold a revealed set within the budget (facility and the unregularised leverage greedy choose without regard to cost; random only at the two largest budgets of its grid). Pivoted QR and k-medoids are in the released table. Budgets above about 670 s reach the cap of $k=80$ for the cost-aware rules. Exploratory.\par}}",
      r"\end{minipage}"]
open(f"{OUT}/T4_cost_matched.tex", "w").write("\n".join(L) + "\n")

# ---------------- T5 (appendix): the H2 family on fresh seeds, declared and exploratory rows ----------------
ht = pd.read_csv(f"{RES}/h2_family_tests.csv")
assert (ht.family.isin(["H2a", "H2b", "H2b'"]).sum() == 27) and ht[ht.family.isin(["H2a", "H2b", "H2b'"])].claim.sum() == 13
PRS = [("fa", "factor-analysis"), ("ridge", "ridge"), ("knn", "kNN")]
nm = {"S1": "Bayesian greedy", "S2": "history-CV greedy", "S3": "hybrid", "facility": "facility", "kmedoids": "$k$-medoids", "random": "random"}


def cell(r, with_p):
    d_ = f(r.mean_diff)
    ci = f"[{f(r.ci_lo)}, {f(r.ci_hi)}]"
    if with_p:
        return (r"\textbf{" + d_ + "}" if r.claim else d_) + f" {ci} & {p(r.p_holm)}"
    return (r"\textbf{" + d_ + "}" if (r.ci_lo > 0 or r.ci_hi < 0) else d_) + f" {ci}"


def t5_rows(fams, order, with_p):
    out = []
    for fam, sel, ref, ks in order:
        for k in ks:
            cs = []
            for pr, _ in PRS:
                r = ht[(ht.family == fam) & (ht.selector == sel) & (ht.reference == ref) & (ht.predictor == pr) & (ht.k == k)]
                assert len(r) == 1
                cs.append(cell(r.iloc[0], with_p))
            out.append(f"{k} & " + " & ".join(cs) + r" \\")
        out.insert(len(out) - len(ks), r"\multicolumn{7}{@{}l}{" + f"{nm[sel]} $-$ {nm[ref]}" + r"} \\")
    return out


decl = [("H2a", "S1", "random", [1, 2, 3]), ("H2b", "S2", "random", [8, 12, 20]), ("H2b'", "S2", "facility", [8, 12, 20])]
expl = [("exploratory", "S1", "facility", [1, 2, 3]), ("exploratory", "S3", "random", [8, 12, 20]),
        ("exploratory", "facility", "random", [8, 12, 20]), ("exploratory", "kmedoids", "random", [8, 12, 20])]
L = [r"\begin{minipage}{\linewidth}\centering{\scriptsize\setlength{\tabcolsep}{2.4pt}",
     r"\begin{tabular}{@{}r ll ll ll@{}}", r"\toprule",
     r" & \multicolumn{2}{c}{factor-analysis} & \multicolumn{2}{c}{ridge} & \multicolumn{2}{c}{kNN} \\",
     r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(l){6-7}",
     r"$k$ & $\Delta$ [95\% CI] & Holm $p$ & $\Delta$ [95\% CI] & Holm $p$ & $\Delta$ [95\% CI] & Holm $p$ \\", r"\midrule",
     r"\multicolumn{7}{@{}l}{\emph{Declared family (27 comparisons, Holm over 27)}} \\"]
L += t5_rows(None, decl, True)
L += [r"\midrule", r"\multicolumn{7}{@{}l}{\emph{Exploratory (no multiplicity correction; bold: CI excludes 0)}} \\"]
# the exploratory block has no Holm p: repeat the row layout with the p columns empty
for fam, sel, ref, ks in expl:
    for k in ks:
        cs = []
        for pr, _ in PRS:
            r = ht[(ht.family == fam) & (ht.selector == sel) & (ht.reference == ref) & (ht.predictor == pr) & (ht.k == k)]
            assert len(r) == 1
            cs.append(cell(r.iloc[0], False) + " & ")
        L.append(f"{k} & " + " & ".join(cs) + r" \\")
    L.insert(len(L) - len(ks), r"\multicolumn{7}{@{}l}{" + f"{nm[sel]} $-$ {nm[ref]}" + r"} \\")
L += [r"\bottomrule", r"\end{tabular}",
      r"\par\smallskip{\raggedright $\Delta$: RMSE of the first-named selector minus RMSE of the reference (z-scale) on the 40 common targets, seeds 10 to 14, 95 models; negative favours the selector. Bold in the declared block: a claim (Holm $p<0.05$ over the 27 comparisons, one-sided in the direction of improvement, and the 95\% bootstrap CI excludes 0).\par}}",
      r"\end{minipage}"]
open(f"{OUT}/T5_h2_family.tex", "w").write("\n".join(L) + "\n")

# ---------------- T6 (appendix): rank sensitivity of S1 and S2 ----------------
rs = pd.read_csv(f"{RES}/h2_rsens_summary.csv")
rs["r"] = rs["rank"].str.extract(r"r = (\d)")[0].astype(int)
L = [r"\begin{minipage}{\linewidth}\centering{\scriptsize\setlength{\tabcolsep}{2.2pt}",
     r"\begin{tabular}{@{}r rrr rrr rrr@{}}", r"\toprule",
     r" & \multicolumn{3}{c}{factor-analysis} & \multicolumn{3}{c}{ridge} & \multicolumn{3}{c}{kNN} \\",
     r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}\cmidrule(l){8-10}",
     r"$k$ & $r=3$ & $r=5$ & $r=8$ & $r=3$ & $r=5$ & $r=8$ & $r=3$ & $r=5$ & $r=8$ \\", r"\midrule"]
blocks = [("S1", "random", [1, 2, 3]), ("S2", "random", [8, 12, 20]), ("S2", "facility", [8, 12, 20])]
for bi, (sel, ref, ks) in enumerate(blocks):
    L.append(r"\multicolumn{10}{@{}l}{" + f"{nm[sel]} $-$ {nm[ref]}" + r"} \\")
    for k in ks:
        cs = []
        for pr, _ in PRS:
            for r_ in (3, 5, 8):
                v = rs[(rs.selector == sel) & (rs.r == r_) & (rs.reference == ref) & (rs.predictor == pr) & (rs.k == k)]
                assert len(v) == 1
                v = v.iloc[0]
                s_ = f(v.mean_diff)
                cs.append(r"\textbf{" + s_ + "}" if (v.ci_lo > 0 or v.ci_hi < 0) else s_)
        L.append(f"{k} & " + " & ".join(cs) + r" \\")
    if bi < len(blocks) - 1:
        L.append(r"\addlinespace[2pt]")
L += [r"\bottomrule", r"\end{tabular}",
      r"\par\smallskip{\raggedright $\Delta$ as in the table of the second family with the working rank $r$ of the selector's pipeline fixed at 3 or 5; $r=8$ is the family's chosen rank (the same numbers as there). Bold: the 95\% bootstrap CI excludes 0. A robustness check, not a Holm family; the intervals are in the released table.\par}}",
      r"\end{minipage}"]
open(f"{OUT}/T6_h2_rank.tex", "w").write("\n".join(L) + "\n")

# ---------------- T7 (body): which conclusions carry to a second matrix; T8 (appendix): HELM Lite differences ----------------
hd = pd.read_csv(f"{RES}/helm_diff.csv")
hk = pd.read_csv(f"{RES}/helm_all_kfrac.csv")
mk = pd.read_csv(f"{RES}/common_all_kfrac.csv")
h2t = pd.read_csv(f"{RES}/h2_family_tests.csv")
hint = pd.read_csv(f"{RES}/common_helm.csv")  # HELM Lite, intersection estimator


def bold_if(v, lo, hi):
    s_ = f(v)
    return r"\textbf{" + s_ + "}" if (lo > 0 or hi < 0) else s_


def mteb(sel, k):  # ridge, common targets; facility, leverage greedy and pivoted QR from the primary family, Bayesian greedy from the second
    if sel == "S1":
        r = h2t[(h2t.selector == "S1") & (h2t.reference == "random") & (h2t.predictor == "ridge") & (h2t.k == k) & (h2t.family == "H2a")]
        assert len(r) == 1
        return r.iloc[0].mean_diff, r.iloc[0].ci_lo, r.iloc[0].ci_hi
    if sel == "S1f":
        r = h2t[(h2t.selector == "S1") & (h2t.reference == "facility") & (h2t.predictor == "ridge") & (h2t.k == k)]
        assert len(r) == 1
        return r.iloc[0].mean_diff, r.iloc[0].ci_lo, r.iloc[0].ci_hi
    r = zp.loc[(sel, "ridge", k)]
    return r.diff_common_vs_random, r.ci_lo, r.ci_hi


def helm_int(sel, pr, k):  # HELM Lite, intersection estimator
    r = hint[(hint.selector == sel) & (hint.predictor == pr) & (hint.k == k)]
    assert len(r) == 1 and r.iloc[0].share_draws_used == 1.0
    return r.iloc[0].diff_common_vs_random, r.iloc[0].ci_lo, r.iloc[0].ci_hi


def helm(sel, k):
    if sel == "S1f":
        r = hd[(hd.design == "common") & (hd.comparison == "S1 minus facility") & (hd.predictor == "ridge") & (hd.k == k)]
    else:
        r = hd[(hd.design == "common") & (hd.comparison == "minus random") & (hd.selector == sel) & (hd.predictor == "ridge") & (hd.k == k)]
    assert len(r) == 1
    return r.iloc[0].mean_diff, r.iloc[0].ci_lo, r.iloc[0].ci_hi


def kfirst(d, sel, fr):
    r = d[(d.selector == sel) & (d.predictor == "ridge") & (d.fraction == fr)]
    assert len(r) == 1
    return int(r.iloc[0].k_first)


T7A = [("facility", "facility $-$ random"), ("aopt", "leverage greedy $-$ random"), ("pivqr", "pivoted QR $-$ random")]
T7B = [("S1", "Bayesian greedy $-$ random"), ("S1f", "Bayesian greedy $-$ facility")]
L = [r"\begin{minipage}{\linewidth}\centering{\footnotesize\setlength{\tabcolsep}{4pt}",
     r"\begin{tabular}{@{}l rrr rrr@{}}", r"\toprule",
     r" & \multicolumn{3}{c}{MTEB ($95\times188$)} & \multicolumn{3}{c}{HELM Lite ($90\times10$)} \\",
     r"\cmidrule(lr){2-4}\cmidrule(l){5-7}",
     r"$k$ & 1 & 2 & 3 & 1 & 2 & 3 \\", r"\midrule",
     r"\multicolumn{7}{@{}l}{\emph{Intersection estimator (targets neither arm revealed)}} \\"]
for sel, name in T7A:
    cs = [bold_if(*mteb(sel, k)) for k in (1, 2, 3)] + [bold_if(*helm_int(sel, "ridge", k)) for k in (1, 2, 3)]
    L.append(name + " & " + " & ".join(cs) + r" \\")
L.append(r"\multicolumn{7}{@{}l}{\emph{Common-target design, exploratory}} \\")
for sel, name in T7B:
    cs = [bold_if(*fn(sel, k)) for fn in (mteb, helm) for k in (1, 2, 3)]
    L.append(name + " & " + " & ".join(cs) + r" \\")
L.append(r"\midrule")
for fr, name in [(0.5, "first $k$ closing 50\\% of the gap"), (0.75, "first $k$ closing 75\\% of the gap")]:
    cs = [rf"\multicolumn{{3}}{{c}}{{{kfirst(d, 'random', fr)} (random), {kfirst(d, 'facility', fr)} (facility)}}" for d in (mk, hk)]
    L.append(name + " & " + " & ".join(cs) + r" \\")
L += [r"\bottomrule", r"\end{tabular}",
      r"\par\smallskip{\raggedright RMSE differences (z-scale, ridge); negative favours the first-named selector. Bold: 95\% bootstrap CI over models excludes 0. MTEB: primary family; Bayesian greedy: second family. HELM Lite intervals are descriptive, outside the Holm family; $N=10$ (effective $N$ below 10); $k=7$ is the full pool.\par}}",
      r"\end{minipage}"]
open(f"{OUT}/T7_second_matrix.tex", "w").write("\n".join(L) + "\n")

# T8: HELM differences to random with intervals, three blocks (intersection estimator, common-target design, own unrevealed tasks)
nmh = {"facility": "facility", "kmedoids": "$k$-medoids", "aopt": "leverage greedy", "pivqr": "pivoted QR", "S1": "Bayesian greedy"}
vs = {"better": "better", "worse": "worse", "no clear difference": "--"}


def verdict(lo, hi):  # the rule of helm_diff.csv: CI wholly below / above 0
    return "better" if hi < 0 else "worse" if lo > 0 else "--"


L = [r"\begin{minipage}{\linewidth}\centering{\scriptsize\setlength{\tabcolsep}{2.6pt}",
     r"\begin{tabular}{@{}ll rrr l@{}}", r"\toprule",
     r"selector & predictor & \multicolumn{1}{c}{$k=1$} & \multicolumn{1}{c}{$k=2$} & \multicolumn{1}{c}{$k=3$} & verdict \\", r"\midrule"]
blocks8 = [("int", "Intersection estimator (targets neither arm revealed; as in the primary MTEB comparisons)"),
           ("common", "Common-target design (the same targets for every selector)"),
           ("complement", "Each selector on its own unrevealed tasks (not comparable with the primary MTEB comparisons)")]
for di, (design, title) in enumerate(blocks8):
    L.append(r"\multicolumn{6}{@{}l}{\emph{" + title + r"}} \\")
    for sel in ["facility", "kmedoids", "aopt", "pivqr"] + (["S1"] if design == "common" else []):
        for pr, pn in [("ridge", "ridge"), ("knn", "kNN"), ("lowrank", "low-rank")]:
            cs, vd = [], []
            for k in (1, 2, 3):
                if design == "int":
                    d_, lo, hi = helm_int(sel, pr, k)
                    vd.append(verdict(lo, hi))
                else:
                    r = hd[(hd.design == design) & (hd.comparison == "minus random") & (hd.selector == sel) & (hd.predictor == pr) & (hd.k == k)]
                    assert len(r) == 1
                    d_, lo, hi = r.iloc[0].mean_diff, r.iloc[0].ci_lo, r.iloc[0].ci_hi
                    vd.append(vs[r.iloc[0].verdict])
                    assert vd[-1] == verdict(lo, hi)
                cs.append(bold_if(d_, lo, hi) + f" [{f(lo)}, {f(hi)}]")
            L.append(f"{nmh[sel] if pr == 'ridge' else ''} & {pn} & " + " & ".join(cs) + " & " + "/".join(vd) + r" \\")
        L.append(r"\addlinespace[1pt]")
    if di < len(blocks8) - 1:
        L.append(r"\midrule")
L += [r"\bottomrule", r"\end{tabular}",
      r"\par\smallskip{\raggedright RMSE of the selector minus RMSE of random (z-scale), HELM Lite ($90$ models, $10$ scenarios); negative favours the selector; 95\% bootstrap CI over models; bold: CI excludes 0; verdict at $k=1/2/3$ (-- no clear difference). Descriptive, outside the Holm family; $N=10$.\par}}",
      r"\end{minipage}"]
open(f"{OUT}/T8_helm.tex", "w").write("\n".join(L) + "\n")
