"""Table fragments (booktabs, \\footnotesize) from the result tables.

usage: python3 tables.py RESULTS_TABLES_DIR OUT_DIR
Writes table1_datasets.tex, table2a_headline.tex, table2b_fit.tex and the appendix tables tableA1-A4. A cell the result file leaves empty is
written as '--' and the generator prints it, so an unfinished table is never mistaken for a finished one.
"""
import argparse
import os
import numpy as np
import pandas as pd
import style

ap = argparse.ArgumentParser()
ap.add_argument("tables"); ap.add_argument("out")
args = ap.parse_args()
os.makedirs(args.out, exist_ok=True)
NAMES = {k: v[0] for k, v in style.DATASETS.items()}
SHORT = {"arena": "Arena 55k", "mth": "MT-Bench human", "mtg": "MT-Bench GPT-4", "nba": "NBA"}
SHORT2 = {"arena": "Arena 55k", "mth": "MT-B human", "mtg": "MT-B GPT-4", "nba": "NBA"}  # narrow tables; Table 1 spells MT-B out
missing = []


def f(x, fmt="{:.3g}", what=""):
    if pd.isna(x):
        missing.append(what)
        return "--"
    return fmt.format(x)


def H(c):
    """Header cell; 'a|b' stacks two lines."""
    return r"\shortstack{" + c.replace("|", r"\\") + "}" if "|" in c else c


def write(name, lines):
    with open(os.path.join(args.out, name), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print("wrote", name)


# ---- Table 1: datasets
d = pd.read_csv(f"{args.tables}/datasets.csv")
print(style.provenance(args.tables, ["datasets.csv", "summary.csv", "summary_by_zband.csv", "fits.csv"]))
L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{@{}llrrrrrr@{}}", r"\toprule",
     r"dataset & design & leaderboards & items & votes $N$ & ties & direct-pair density & conclusions \\", r"\midrule"]
for r in d.itertuples():
    L.append(" & ".join([SHORT.get(r.key, r.key), str(r.design).split(" (")[0].replace("_", r"\_").replace("sports results, one leaderboard per season", "sports results"),
                         f(r.slices, "{:g}", f"T1 slices {r.key}"), f(r.items_median, "{:g}", f"T1 items {r.key}"),
                         f(r.votes_median_N, "{:,.0f}", f"T1 N {r.key}").replace(",", r"\,"),
                         f(r.tie_rate_median, "{:.2f}", f"T1 ties {r.key}"),
                         f(r.graph_density_direct, "{:.2f}", f"T1 density {r.key}"),
                         f(r.pair_conclusions, "{:,.0f}", f"T1 conclusions {r.key}").replace(",", r"\,")]) + r" \\")
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
write("table1_datasets.tex", L)

# ---- Table 2a: headline numbers per dataset and budget, with 95% resampling intervals
s = pd.read_csv(f"{args.tables}/summary.csv")


def iv(r, col, fmt, what, scale=1.0):
    v, lo, hi = getattr(r, col), getattr(r, col + "_lo"), getattr(r, col + "_hi")
    if pd.isna(v) or pd.isna(lo) or pd.isna(hi):
        missing.append(f"{what} {r.dataset}/{r.budget}")
        return "--"
    return (fmt + " [" + fmt + "," + fmt + "]").format(v * scale, lo * scale, hi * scale)


L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{2pt}", r"\begin{tabular}{@{}llrcccc@{}}", r"\toprule",
     " & ".join(H(c) for c in ["dataset", "budget", "passing|of total", "median $k$", "median|share (\\%)", "share|$<$1\\%", "ampl.|$>2$"]) + r" \\", r"\midrule"]
for r in s.itertuples():
    L.append(" & ".join([SHORT2.get(r.dataset, r.dataset), r.budget, f"{r.n_passing:,}/{r.n_conclusions:,}".replace(",", r"\,"),
                         iv(r, "k_median", "{:.0f}", "T2a k"), iv(r, "share_median", "{:.2f}", "T2a share", 100),
                         iv(r, "frac_share_lt_1pct", "{:.2f}", "T2a lt1"), iv(r, "frac_ampl_gt2", "{:.2f}", "T2a ampl>2")]) + r" \\")
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
write("table2a_headline.tex", L)

# variant for the main text: the last column is the share of noise references beyond N (point value; the
# denominator is the passing conclusions that have a noise reference)
L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{2pt}", r"\begin{tabular}{@{}llrcccc@{}}", r"\toprule",
     " & ".join(H(c) for c in ["dataset", "budget", "passing|of total", "median $k$", "median|share (\\%)", "share|$<$1\\%", "$k_{\\mathrm{noise}}$|$>N$"]) + r" \\", r"\midrule"]
for r in s.itertuples():
    L.append(" & ".join([SHORT2.get(r.dataset, r.dataset), r.budget, f"{r.n_passing:,}/{r.n_conclusions:,}".replace(",", r"\,"),
                         iv(r, "k_median", "{:.0f}", "T2a k"), iv(r, "share_median", "{:.2f}", "T2a share", 100),
                         iv(r, "frac_share_lt_1pct", "{:.2f}", "T2a lt1"), f(r.frac_noise_beyond_N, "{:.2f}", "T2a beyond N")]) + r" \\")
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
write("table2a_headline_noise.tex", L)

# Table A5: the same summary with the decision-rule extras and without pairs never played directly
L = [r"\begingroup\scriptsize\setlength{\tabcolsep}{2pt}", r"\begin{tabular}{@{}llrcccccc@{}}", r"\toprule",
     " & ".join(H(c) for c in ["dataset", "budget", "passing, no|direct votes", "median share|(\\%), all passing", "median share|(\\%), direct only", "share $<$1\\%|direct only", "share|$<$0.1\\%", "ampl.|$>10$", "$k_{\\mathrm{noise}}>N$"]) + r" \\",
     r"\midrule"]
for r in s.itertuples():
    L.append(" & ".join([SHORT2.get(r.dataset, r.dataset), r.budget, f"{r.n_passing_no_direct_votes:,}".replace(",", r"\,"),
                         f"{100 * r.share_median:.2f}", f"{100 * r.share_median_direct_only:.2f}",
                         f"{r.frac_share_lt_1pct_direct_only:.2f}", f"{r.frac_share_lt_0p1pct:.2f}",
                         f(r.frac_ampl_gt10, "{:.2f}", "A5 ampl>10"), f(r.frac_noise_beyond_N, "{:.2f}", "A5 beyond N")]) + r" \\")
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
write("tableA5_direct_only.tex", L)

# ---- Table 2b: (A) exponents of the law, pooled fit and direct-votes-only variant; (B) the constant a per dataset
fits = pd.read_csv(f"{args.tables}/fits.csv")
def pick(bud, prefix, term):
    q = fits[(fits.budget == bud) & fits.spec.str.startswith(prefix) & (fits.term == term)]
    return q.iloc[0]
def est(r):
    m = lambda x: f"{x:.2f}".replace("-", "$-$")
    if pd.isna(r.ci_lo):
        return m(r.estimate)
    return f"{m(r.estimate)} [{m(r.ci_lo)},{m(r.ci_hi)}]"
POOLED = lambda b: f"log k_{b} ~ dataset FE"
VAR = "variant: passing conclusions whose pair has"
L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{@{}llccc@{}}", r"\toprule",
     r"fit & exponent & pred. & delete & flip \\", r"\midrule"]
for k, (lab, pre) in enumerate((("pooled, pre-spec.", POOLED), ("direct votes only", lambda b: VAR))):
    for term, sym, pv in (("b_log_z", r"$b$ (of $z$)", "1"), ("d_log_neff", r"$d$ (of $n_{\mathrm{eff}}$)", "0.5"),
                          ("largest_abs_intercept_gap", r"max $|$intercept gap$|$", "0")):
        L.append(" & ".join([lab if term == "b_log_z" else "", sym, pv] +
                            [est(pick(b, pre(b), term)) for b in ("delete", "flip")]) + r" \\")
    if k == 0:
        L.append(r"\midrule")
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup", r"\par\medskip", "",
      r"\begingroup\footnotesize\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{@{}lcccc@{}}", r"\toprule",
      r" & \multicolumn{2}{c}{delete} & \multicolumn{2}{c}{flip} \\", r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}",
      r"$a$ (median $k/(z\sqrt{n_{\mathrm{eff}}})$) & refit & first-order & refit & first-order \\", r"\midrule"]
for ds in ("arena", "mth", "mtg", "nba"):
    row = [SHORT.get(ds, ds)]
    for b in ("delete", "flip"):
        r = fits[(fits.budget == b) & (fits.term == f"a_fitted_{ds}")].iloc[0]
        fo = fits[(fits.budget == b) & (fits.term == f"a_firstorder_{ds}")].iloc[0]
        row += [est(r), f"{fo.estimate:.2f}"]
    L.append(" & ".join(row) + r" \\")
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
write("table2b_fit.tex", L)

# Table A6: leave-one-dataset-out prediction of k, fixed exponents (b=1, d=1/2) vs exponents fitted on the other datasets
L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{@{}lrcccc@{}}", r"\toprule",
     r" & & \multicolumn{2}{c}{delete} & \multicolumn{2}{c}{flip} \\", r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}",
     r"held-out dataset & passing & fixed & fitted & fixed & fitted \\", r"\midrule"]
def lodo(b, kind, ds):
    q = fits[(fits.budget == b) & fits.spec.str.startswith(f"LODO ({kind}") & (fits.term == f"heldout_{ds}")].iloc[0]
    return q
for ds in ("arena", "mth", "mtg", "nba"):
    row = [SHORT.get(ds, ds), f"{int(lodo('delete', 'fixed', ds).n_rows):,}".replace(",", r"\,")]
    for b in ("delete", "flip"):
        for kind in ("fixed", "fitted"):
            q = lodo(b, kind, ds)
            ratio = float(q.note.split("median ratio ")[1])
            row.append(f"{q.estimate:.2f} ({ratio:.2f})")
    L.append(" & ".join(row) + r" \\")
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
write("tableA6_lodo.tex", L)

# Table A6b: the law beside the null predictors, same rule, same held-out conclusions (lodo_nulls.csv)
nl = pd.read_csv(os.path.join(args.tables, "lodo_nulls.csv"))
PRED = (("law (b=1, d=1/2)", r"law ($b{=}1$, $d{=}\frac12$)"), ("null k = c z", r"null $k=cz$"),
        ("null k/N = c", r"null $k/N=c$"), ("null k = c", r"null $k=c$"))
L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{@{}llrcc@{}}", r"\toprule",
     r"held-out dataset & predictor & conclusions & delete & flip \\", r"\midrule"]
for i, ds in enumerate(("arena", "mth", "mtg", "nba")):
    for j, (p, lab) in enumerate(PRED):
        q = {b: nl[(nl.budget == b) & (nl.heldout == ds) & (nl.predictor == p)].iloc[0] for b in ("delete", "flip")}
        row = [SHORT2[ds] if j == 0 else "", lab, f"{int(q['delete'].n_heldout):,}".replace(",", r"\,") if j == 0 else ""]
        row += [f"{100 * q[b].hit_within_factor2:.1f}\\% ({q[b].median_abs_log2_ratio:.2f})" for b in ("delete", "flip")]
        L.append(" & ".join(row) + r" \\")
    if i < 3: L.append(r"\midrule")
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
write("tableA6b_lodo_nulls.tex", L)

# ---- Appendix tables
SHORT.update({"arena55k_top20": "Arena top-20"})
def tab(cols, rows, name, spec, size="footnotesize"):
    L = [r"\begingroup" + chr(92) + size + r"\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{@{}" + spec + r"@{}}", r"\toprule", " & ".join(H(c) for c in cols) + r" \\", r"\midrule"]
    L += [" & ".join(r) + r" \\" for r in rows] + [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
    write(name, L)

# A1: ablations (E4): median ratio of the variant's k to the base k, with 10--90% spread
ab = pd.read_csv(f"{args.tables}/ablation_summary.csv")
VAR = [("inject", "inject votes"), ("drop_delete", "ties dropped (delete)"), ("drop_flip", "ties dropped (flip)"),
       ("flip_tie", "flip incl.\\ tie votes"), ("delete_pair", "delete: two items"), ("flip_pair", "flip: two items")]
rows = []
for v, lab in VAR:
    row = [lab]
    for ds in ("arena", "arena55k_top20", "mth", "mtg", "nba"):
        r = ab[(ab.dataset == ds) & (ab.variant == v)]
        row.append("n/a" if r.empty or pd.isna(r.median_ratio_to_base.iloc[0]) else
                   f"{r.median_ratio_to_base.iloc[0]:.2f} ({r.q10.iloc[0]:.2f}--{r.q90.iloc[0]:.2f})")
        if row[-1] == "n/a":
            missing.append(f"A1 {v} {ds}")
    rows.append(row)
tab(["variant", "Arena|55k", "Arena|top-20", "MT-Bench|human", "MT-Bench|GPT-4", "NBA"], rows, "tableA1_ablations.tex", "lccccc", "scriptsize")

# A2: search slack of each strategy against the best (E0b): excess of its k over the best, as a fraction
sl = pd.read_csv(f"{args.tables}/validity_search_slack.csv")
rows = []
for bud in ("delete", "flip"):
    for ds in ("arena", "mth", "mtg", "nba"):
        x = sl[sl.ds == ds]
        row = [bud, SHORT2[ds], str(len(x))]
        for st in ("g1", "g01", "g03", "n1", "swap", "fw"):
            c = f"rel_{bud}_{st}"
            row.append(f"{x[c].mean():.3f}/{(x[c] == 0).mean():.2f}" if c in x else "--")
        rows.append(row)
tab(["budget", "dataset", "$n$", "greedy|1", "greedy|0.1", "greedy|0.3", "one-step|Newton", "swap", "Frank-|Wolfe"],
    rows, "tableA2_search_slack.tex", "llrcccccc", "scriptsize")

# A3: top-1 and top-k conclusions
t = pd.read_csv(f"{args.tables}/summary_top1_topk.csv")
rows = []
for ds in ("arena", "mth", "mtg", "nba"):
    for ty in ("top1", "topk3", "topk5"):
        x = t[(t.ds == ds) & (t.type == ty) & (t.tie == "half")]
        if x.empty:
            continue
        rows.append([SHORT[ds], ty.replace("topk", "top-"), str(len(x)), f"{x.pass_cluster.mean():.2f}",
                     f"{x.k_delete.median():.0f}", f"{100 * x.share_delete.median():.2f}\\%",
                     f"{x.k_flip.median():.0f}", f"{100 * x.share_flip.median():.2f}\\%"])
tab(["dataset", "conclusion", "n", "passing", "median $k$, delete", "share", "median $k$, flip", "share"],
    rows, "tableA3_topk.tex", "llrrrrrr")

# A4: design-effect sweep of the amplification (noise variance times DE)
def fmt_ampl(v):
    if pd.isna(v):
        return "--"
    return f"{float(f'{v:.3g}'):,.0f}".replace(",", r"\,") if v >= 100 else f"{v:.3g}"


de = pd.read_csv(f"{args.tables}/design_effect_sweep.csv")
rows = []
for bud in ("delete", "flip"):
    for ds in ("arena", "mth", "mtg", "nba"):
        x = de[(de.dataset == ds) & (de.budget == bud) & de.design_effect.notna()].set_index("design_effect")
        meas = de[(de.dataset == ds) & (de.budget == "delete") & de.design_effect.isna()].ampl_median
        rows.append([bud, SHORT[ds]] + [fmt_ampl(x.ampl_median.get(k, np.nan)) for k in (1, 2, 4, 8, 16)] +
                    [f"{meas.iloc[0]:.2f}" if len(meas) else "--"])
tab(["budget", "dataset", "DE 1", "DE 2", "DE 4", "DE 8", "DE 16", "measured DE"], rows,
    "tableA4_design_effect.tex", "llrrrrrr")
if missing:
    print("EMPTY CELLS in result files:", sorted(set(missing)))
