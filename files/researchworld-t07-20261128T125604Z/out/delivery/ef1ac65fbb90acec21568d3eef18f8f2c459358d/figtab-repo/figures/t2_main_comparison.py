"""T2: main comparison at k=50, and the full version (all methods, k = 50 and 100, Kendall) for the appendix.
usage: t2_main_comparison.py RESULTS_DIR OUT.tex   (also writes OUT_full.tex and OUT_rank.tex next to it)
MSE ratio to uniform sampling (closed form), pooled (random effects over benchmarks, bootstrap CI over targets) from
pooled_mse_ratio_headline.csv, and the share of targets whose MSE is above uniform sampling's (per_target.parquet; targets pooled directly,
p in {0,1} dropped). Kendall tau_b (pooled_rank.csv) only in OUT_rank.tex; the main text reads ranking in F4."""
import sys, pathlib
import pandas as pd

res, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
pm_all = pd.read_csv(res / "pooled_mse_ratio_headline.csv")
pr_all = pd.read_csv(res / "pooled_rank.csv")
pt = pd.read_parquet(res / "per_target.parquet", columns=["group", "method", "k", "mse_srs", "log_ratio"])
pt = pt[(pt.k.isin([50, 100])) & (pt.mse_srs > 0)]
worse = (pt.assign(w=pt.log_ratio > 0).groupby(["method", "group", "k"]).w.mean() * 100)
SPL = ["random", "top", "family", "size"]
DET = {"pub/lasso", "pub/metalite", "pub/sortsearch", "none/srcmean"}   # one run / constant: MSE is squared bias
PRIMARY = [("ney/ridge-diff", "P-a Neyman + ridge"), ("cf5/ridge-xf", "P-b strict cross-fit"), ("ney/plain", "P-c Neyman, no predictor")]
MAIN = [("specified contrasts", PRIMARY),
        ("predictors", [("srs/ridge-diff", "uniform + ridge diff."), ("srs/rslearn", "random + source-learned"), ("srs/irt-mb", "IRT predictor only")]),
        ("published", [("pub/anchor", "Anchor Points"), ("pub/dopt", "double-optimize"), ("pub/lasso", "Lasso"),
                       ("pub/metalite", "metabench-lite"), ("pub/pirt", "pIRT (own fit)")])]
EXTRA = ("also", [("none/srcmean", "source mean"), ("pub/pcaproj", "PCA projection"), ("pub/sortsearch", "sort-and-search")])
FULL = [MAIN[0], MAIN[1], ("published", MAIN[2][1] + EXTRA[1][1:])]


def ratio(pm, m, g):
    if (m, g) not in pm.index: return "--"
    r = pm.loc[(m, g)]
    mark = "$^\\ast$" if m.startswith("cf") and r.n_targets < pm.loc[("ney/plain", g)].n_targets else ""   # fewer targets than the rows beside it (P-b on random: one fold)
    return f"{r.ratio:.2f} [{r.ratio_lo:.2f},{r.ratio_hi:.2f}]{mark}".replace("[0.", "[.").replace(",0.", ",.")


def share(m, g, k):
    return f"{worse.loc[(m, g, k)]:.0f}" if (m, g, k) in worse.index else "--"


def head(sp, per):
    cols = "@{}l" + "c" * (per * len(sp)) + "@{}"
    h = ["\\begingroup\\footnotesize\\setlength{\\tabcolsep}{1pt}", f"\\begin{{tabular}}{{{cols}}}", "\\toprule",
         " & " + " & ".join(f"\\multicolumn{{{per}}}{{c}}{{{t}}}" for t in sp) + " \\\\",
         "".join(f"\\cmidrule(lr){{{2 + per * i}-{1 + per * (i + 1)}}}" for i in range(len(sp)))]
    return h


def mse_table(blocks, ks, SPL=SPL):
    t = head(SPL, 2)
    t.append("method & " + " & ".join("ratio [CI] & \\%$>$1" for _ in SPL) + " \\\\")
    for K in ks:
        pm = pm_all[pm_all.k == K].set_index(["method", "group"])
        t.append("\\midrule")
        if len(ks) > 1: t.append(f"\\multicolumn{{{1 + 2 * len(SPL)}}}{{@{{}}l}}{{$k={K}$}} \\\\")
        for bi, (name, rows) in enumerate(blocks):
            if bi: t.append("\\midrule")
            for m, disp in rows:
                mark = "$^\\dagger$" if m in DET else ""
                t.append(f"{disp}{mark} & " + " & ".join(ratio(pm, m, g) + " & " + share(m, g, K) for g in SPL) + " \\\\")
    t += ["\\bottomrule", "\\end{tabular}", "\\endgroup"]
    return t


def rank_table(blocks, K=50):
    pr = pr_all[pr_all.k == K].set_index(["method", "group"])
    t = head(SPL, 1)
    t.append("method & " + " & ".join(SPL) + " \\\\\\midrule")
    t.append("uniform sampling (noise floor) & " + " & ".join(f"{pr.loc[('srs/plain', g)].kendall:.2f}" for g in SPL) + " \\\\")
    for name, rows in blocks:
        t.append("\\midrule")
        for m, disp in rows:
            mark = "$^\\dagger$" if m in DET else ""
            v = ["--" if m == "none/srcmean" or (m, g) not in pr.index else f"{pr.loc[(m, g)].kendall:.2f}" for g in SPL]   # source mean: a constant, all targets tied
            t.append(f"{disp}{mark} & " + " & ".join(v) + " \\\\")
    t += ["\\bottomrule", "\\end{tabular}", "\\endgroup"]
    return t


out.write_text("\n".join(mse_table(MAIN, [50])) + "\n")
out.with_name(out.stem + "_full.tex").write_text("\n".join(mse_table(FULL, [50, 100], SPL[:2]) + ["\\medskip", ""] + mse_table(FULL, [50, 100], SPL[2:])) + "\n")
out.with_name(out.stem + "_rank.tex").write_text("\n".join(rank_table(FULL)) + "\n")
pm = pm_all[pm_all.k == 50].set_index(["method", "group"])
print("wrote", out, "+ _full, _rank | headline cells (k/n<=0.25); n targets per split (k=50):", {g: int(pm.loc[("ney/plain", g)].n_targets) for g in SPL},
      "| benchmarks per split for published methods:", {g: sorted(set(int(pm.loc[(m, g)].n_units) for m, _ in MAIN[2][1] if (m, g) in pm.index)) for g in SPL})
