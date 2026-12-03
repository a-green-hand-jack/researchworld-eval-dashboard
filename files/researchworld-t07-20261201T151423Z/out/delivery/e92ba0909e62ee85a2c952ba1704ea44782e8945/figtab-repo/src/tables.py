"""T1, T2 (metrics and contrasts), T4 as LaTeX `tabular` bodies (booktabs; the float, caption and label are
paper-repo's). Numbers are printed as delivered in the tidy files; nothing is recomputed.
Usage: python tables.py RESULTS_DIR OUT_DIR [--pilot]
Writes T1.tex, T2a.tex, T2b.tex, T4.tex into OUT_DIR. All text is set at \\footnotesize (8 pt) by the tables
themselves; widths are chosen to stay within the 5.5 in text width.
"""
import json
import re
import os
import pandas as pd
import argparse
from common import load, cell, GROUPS, LABEL, HEADLINE

MINUS = "$-$"


def num(x, d=2, scale=1.0):
    if pd.isna(x):
        return "--"
    s = f"{x * scale:.{d}f}"
    return s.replace("-", MINUS)


def ci(v, lo, hi, d=2, scale=1.0):
    if pd.isna(v):
        return "--"
    return f"{num(v, d, scale)} [{num(lo, d, scale)}, {num(hi, d, scale)}]"


def esc(s):
    return s.replace("_", r"\_")


T_LABEL = {"SRS_CAL_LIN": "SRS + linear calibration", "KNN_PLAIN": "kNN, unadjusted", "TINY_PIRT": "tinyBenchmarks, p-IRT",
           "TINY_TUNED": "tinyBenchmarks, tuned", "SRS_IRT": "SRS + IRT", "SADE_W0": "SADE, $w{=}0$ (imputation only)",
           "SADE_W1": "SADE, $w{=}1$ (design-unbiased)", "SRS_DIFF": "SRS + difference est.", "BESTK": "Best-$k$ from sources\\textdagger{}"}


def label(m):
    return T_LABEL.get(m, LABEL.get(m, esc(m)))


def wrap(colspec, header, body):
    return ("\\footnotesize\n\\setlength{\\tabcolsep}{3pt}\n"
            f"\\begin{{tabular}}{{{colspec}}}\n\\toprule\n{header}\\\\\n\\midrule\n{body}\\bottomrule\n\\end{{tabular}}\n")


def t1(res, a):
    d = load(res, "datasummary", a.pilot)
    d = d.assign(_o=d["group"].map({g: i for i, g in enumerate(GROUPS)})).sort_values(["_o", "benchmark"])
    rows, last = [], None
    for _, r in d.iterrows():
        gl = GROUPS[r["group"]]
        if gl != last:
            rows.append(f"\\multicolumn{{9}}{{l}}{{\\emph{{{gl}}}}}\\\\\n")
            last = gl
        rows.append(" & ".join([esc(r["benchmark"]), f"{int(r['N']):,}".replace(",", "\\,"), f"{r['S_all']:.0f}",
                                f"{int(r['n_families'])}", f"{r['n_targets_mean']:.0f}",
                                f"{num(r['acc_min'], 2)}--{num(r['acc_max'], 2)}", num(r["acc_sd"], 3),
                                f"{int(r['n_dup_rows'])}", f"{int(r['n_all_zero_items'])}"]) + "\\\\\n")
    hdr = ("Benchmark & $N$ & $S$ & Fam. & Targets (mean) & Accuracy range & SD & Dup. rows & All-0 items")
    return wrap("lrrrrrrrr", hdr, "".join(rows))


def t2a(res, a, full=False):
    d = load(res, "cells", a.pilot)
    d = cell(d, level="group", **HEADLINE)
    order = ["SADE", "SRS", "SRS_CAL_ISO", "SRS_DIFF", "BESTK", "SRC_MEAN", "TINY_GP", "AP", "KNN_ADJ", "METABENCH",
             "ASSESSOR", "STRAT", "ORACLE_IRT_D1"]
    if not full:   # main text: compact rows; the other methods are in F2 and in T2a_full
        order = [m for m in order if m not in ("METABENCH", "ASSESSOR", "STRAT")]
    rows = []
    for g in [g for g in GROUPS if g in set(d["group"])]:
        dg = d[d["group"] == g]
        nf = int(dg["n_families"].iloc[0])
        rows.append(f"\\multicolumn{{7}}{{l}}{{\\emph{{{GROUPS[g]}}} ({int(dg['n_benchmarks'].iloc[0])} benchmarks, {nf} families)}}\\\\\n")
        for m in order:
            def v(metric):
                r = cell(dg, method=m, metric=metric)
                return r.iloc[0] if len(r) else None
            e, mae, rm = v("ESS_RATIO"), v("MAE"), v("RMSE")
            if e is None:
                continue
            tau, sp, top = v("TAU"), v("SPEARMAN"), v("TOP_ACC")
            f = lambda r, d=3, s=1.0: "--" if r is None or pd.isna(r["value"]) else num(r["value"], d, s)
            name = ("\\textit{" + label(m) + "}") if m.startswith("ORACLE") else label(m)
            rows.append(" & ".join([name, f(mae, 2, 100), f(rm, 2, 100), ci(e["value"], e["ci_lo"], e["ci_hi"]),
                                    f(tau), f(sp), f(top)]) + "\\\\\n")
    hdr = "Method & MAE (pp) & RMSE (pp) & ESS ratio [95\\% CI] & $\\tau$-b & $\\rho$ & Top-decile acc."
    return wrap("lrrrrrr", hdr, "".join(rows))


CONTRASTS = [("C1_SADE_vs_SRS", "vs SRS mean"), ("C2_SADE_vs_SRCMEAN", "vs mean of sources"),
             ("C2r_SADE_vs_SRSCAL", "vs SRS + calibration"), ("C3a_SADE_vs_TINYGP", "vs tinyBenchmarks"),
             ("C3b_SADE_vs_AP", "vs Anchor Points"), ("C4a_SADE_vs_SELMEAN", "vs selection only"),
             ("C4b_SADE_vs_SRSDIFF", "vs SRS + difference est.")]


def t2b(res, a):
    d = cell(load(res, "contrasts", a.pilot), level="group", **HEADLINE)
    rows = []
    for g in [g for g in GROUPS if g in set(d["benchmark_or_group"])]:
        dg = d[d["benchmark_or_group"] == g]
        rows.append(f"\\multicolumn{{5}}{{l}}{{\\emph{{{GROUPS[g]}}} ({int(dg['n_families'].iloc[0])} families)}}\\\\\n")
        for c, name in CONTRASTS:
            def get(metric):
                r = cell(dg, contrast=c, metric=metric)
                return r.iloc[0] if len(r) else None
            m, t = get("MAE"), get("TAU")
            fm = ("--", "--") if m is None else (ci(m["diff"], m["ci_lo"], m["ci_hi"], 2, 100), num(m["p_holm"], 3))
            ft = ("--", "--") if t is None else (ci(t["diff"], t["ci_lo"], t["ci_hi"], 3), num(t["p_holm"], 3))
            rows.append(" & ".join([name, fm[0], fm[1], ft[0], ft[1]]) + "\\\\\n")
    hdr = "SADE (primary) & $\\Delta$MAE (pp) [95\\% CI] & $p$ (Holm) & $\\Delta\\tau$-b [95\\% CI] & $p$ (Holm)"
    return wrap("lrrrr", hdr, "".join(rows))


def t2b_main(res, a):
    """Compact contrasts: one row per contrast, three groups as column blocks; the delta-MAE block above the
    delta-tau block (a cell with both would be 6 intervals wide). Dagger: Holm p >= 0.05."""
    d = cell(load(res, "contrasts", a.pilot), level="group", **HEADLINE)
    groups = [g for g in GROUPS if g in set(d["benchmark_or_group"])]
    mae = [c for c in CONTRASTS if c[0] != "C2r_SADE_vs_SRSCAL"]
    tau = [c for c in CONTRASTS if c[0] != "C2_SADE_vs_SRCMEAN"]
    tau = [c for c in tau if c[0] == "C2r_SADE_vs_SRSCAL"] + [c for c in tau if c[0] != "C2r_SADE_vs_SRSCAL"]
    rows = []
    for metric, title, scale, dec, cs in [("MAE", "$\\Delta$MAE (pp), SADE minus comparator", 100, 2, mae),
                                         ("TAU", "$\\Delta\\tau$-b, SADE minus comparator", 1.0, 3, tau)]:
        rows.append(f"\\multicolumn{{{1 + len(groups)}}}{{l}}{{\\emph{{{title}}}}}\\\\\n")
        for c, name in cs:
            cells = []
            for g in groups:
                r = cell(d, benchmark_or_group=g, contrast=c, metric=metric)
                if r.empty:
                    cells.append("--")
                    continue
                r = r.iloc[0]
                dag = "\\textdagger{}" if r["p_holm"] >= 0.05 else ""
                cells.append(ci(r["diff"], r["ci_lo"], r["ci_hi"], dec, scale) + dag)
            rows.append(" & ".join([name] + cells) + "\\\\\n")
        if metric == "MAE":
            rows.append("\\midrule\n")
    hdr = "Comparator & " + " & ".join(GROUPS[g].replace(" (not pooled)", "") for g in groups)
    return wrap("l" + "c" * len(groups), hdr, "".join(rows))


def t4(res, a):
    d = cell(load(res, "cells", a.pilot), level="group", k=50)
    regimes = [("interp", "all", "Interpolation, all sources"), ("interp", "100", "Interpolation, $S{=}100$"),
               ("interp", "30", "Interpolation, $S{=}30$"), ("interp", "10", "Interpolation, $S{=}10$"),
               ("extrap", "all", "Extrapolation, all sources")]
    rows = []
    for g in [g for g in GROUPS if g in set(d["group"])]:
        rows.append(f"\\multicolumn{{7}}{{l}}{{\\emph{{{GROUPS[g]}}}}}\\\\\n")
        for sp, S, name in regimes:
            dd = cell(d, group=g, split=sp, S=S)
            if dd.empty:
                continue
            def v(m, metric):
                r = cell(dd, method=m, metric=metric)
                return r.iloc[0] if len(r) else None
            e, ec = v("SADE", "ESS_RATIO"), v("SRS_CAL_ISO", "ESS_RATIO")
            ma, ms, mc = v("SADE", "MAE"), v("SRS", "MAE"), v("SRS_CAL_ISO", "MAE")
            rows.append(" & ".join([name, str(int(e["n_families"])),
                                    ci(e["value"], e["ci_lo"], e["ci_hi"]), ci(ec["value"], ec["ci_lo"], ec["ci_hi"]),
                                    num(ma["value"], 2, 100), num(mc["value"], 2, 100), num(ms["value"], 2, 100)]) + "\\\\\n")
    hdr = ("& & \\multicolumn{2}{c}{ESS ratio [95\\% CI]} & \\multicolumn{3}{c}{MAE (pp)}\\\\\n"
           "\\cmidrule(lr){3-4}\\cmidrule(lr){5-7}\nRegime & Fam. & SADE & SRS + calib. & SADE & SRS + calib. & SRS")
    return wrap("lrrrrrr", hdr, "".join(rows))


def t4x(res, a):
    """Appendix: ESS ratio of every method on the extrapolation split (S = all, k = 50), per group, so that the
    maximum over methods quoted in the text can be read off. HELM's extrapolation partition has few targets."""
    d = cell(load(res, "cells", a.pilot), level="group", k=50, split="extrap", S="all", metric="ESS_RATIO")
    groups = [g for g in GROUPS if g in set(d["group"])]
    order = ["SADE", "SRS_CAL_ISO", "SRS_CAL_LIN", "SRS_DIFF", "BESTK", "KNN_ADJ", "KNN_PLAIN", "AP", "TINY_GP",
             "TINY_PIRT", "TINY_TUNED", "SRS_IRT", "SADE_SEL_MEAN", "SADE_W0", "SADE_W1", "ORACLE_IRT_D1"]
    order = [m for m in order if m in set(d["method"])]
    rows = ["Families & " + " & ".join(str(int(cell(d, group=g).iloc[0]["n_families"])) for g in groups) + "\\\\\n",
            "Targets (distinct, all partitions) & " + " & ".join(str(int(cell(d, group=g).iloc[0]["n_targets_distinct"])) for g in groups) + "\\\\\n",
            "\\midrule\n"]
    for m in order:
        cs = []
        for g in groups:
            r = cell(d, group=g, method=m)
            cs.append(ci(r.iloc[0]["value"], r.iloc[0]["ci_lo"], r.iloc[0]["ci_hi"]) if len(r) else "--")
        rows.append(" & ".join([label(m)] + cs) + "\\\\\n")
    hdr = "ESS ratio [95\\% CI] & " + " & ".join(GROUPS[g].replace(" (not pooled)", "") for g in groups)
    return wrap("l" + "r" * len(groups), hdr, "".join(rows))


def t5(res, a):
    """Appendix: ADAPT (post hoc, exploratory) at k = 50, both variants as delivered. ADAPT-4 chooses among SRS,
    SRS + difference estimator, SADE and Best-k (adapt4_*.csv), ADAPT-3 among the last three (adapt_*.csv); the ESS ratios
    are those of the ADAPT-4 files, the regret ratio is ADAPT / best fixed rule of the variant's own menu. Under each group:
    the smallest regret over S = all, 30, 10 and the no-harm failures of each variant (the verdict files)."""
    d4 = cell(load(res, "adapt4_summary", a.pilot), level="group", k=50)
    d3 = cell(load(res, "adapt_summary", a.pilot), level="group", k=50)
    v4 = load(res, "adapt4_verdict", a.pilot).set_index("group")
    v3 = load(res, "adapt_verdict", a.pilot).set_index("group")
    regimes = [("interp", "all", "Interpolation, all sources"), ("interp", "100", "Interpolation, $S{=}100$"),
               ("interp", "30", "Interpolation, $S{=}30$"), ("interp", "10", "Interpolation, $S{=}10$"),
               ("extrap", "all", "Extrapolation, all sources")]
    def fails(v, g):
        t = v.loc[g]["noharm_fail_list"]
        return re.sub(r"S=(\d+),k=(\d+):", r"$S{=}\1$, $k{=}\2$: ", str(t)) if isinstance(t, str) else "none"
    rows = []
    for g in [g for g in GROUPS if g in set(v4.index)]:
        rows.append(f"\\multicolumn{{8}}{{l}}{{\\emph{{{GROUPS[g]}}}}}\\\\\n")
        for sp, S, name in regimes:
            r = cell(d4, benchmark_or_group=g, split=sp, S=S)
            if r.empty:
                continue
            r = r.iloc[0]
            r3 = cell(d3, benchmark_or_group=g, split=sp, S=S).iloc[0]
            rows.append(" & ".join([name, ci(r["ess_ADAPT"], r["ess_ADAPT_lo"], r["ess_ADAPT_hi"]), num(r["ess_SRS"]),
                                    num(r["ess_SRS_DIFF"]), num(r["ess_SADE"]), num(r["ess_BESTK"]),
                                    num(r["regret_ADAPT"]), num(r3["regret_ADAPT"])]) + "\\\\\n")
        for tag, v, k in [("ADAPT-4", v4, "adapt4"), ("ADAPT-3", v3, "adapt")]:
            vg = v.loc[g]
            rows.append(f"\\multicolumn{{8}}{{@{{\\hspace{{1em}}}}p{{4.9in}}}}{{{tag}: smallest regret over $S{{=}}$all, 30, 10: "
                        f"{num(vg['regret_min_ADAPT'], 3)}; no-harm failures (cell: ESS ratio): {fails(v, g)}}}\\\\\n")
    hdr = ("& \\multicolumn{5}{c}{ESS ratio} & \\multicolumn{2}{c}{Regret} \\\\\n\\cmidrule(lr){2-6}\\cmidrule(lr){7-8}\n"
           "Regime & ADAPT-4 [95\\% CI] & SRS & SRS + diff. & SADE & Best-$k$\\textdagger{} & ADAPT-4 & ADAPT-3")
    return wrap("lrrrrrrr", hdr, "".join(rows))


def t6(res, a):
    """Appendix: F1, the matching-free H-regime regression (hregime_regression.csv; Open-LLM main, interpolation):
    within-benchmark OLS of log ESS ratio on log S and log k, as delivered, with and without the S = 10 cells."""
    d = load(res, "hregime_regression", a.pilot)
    order = [m for m in ["SADE", "SRS_DIFF", "BESTK"] if m in set(d["method"])]
    rows = []
    for m in order:
        for sens, name in [("all_S", "All $S$"), ("without_S10", "No $S{=}10$")]:
            x = {p: cell(d, method=m, sensitivity=sens, param=p).iloc[0] for p in ["beta_S", "beta_k", "theta"]}
            rows.append(" & ".join([label(m).replace("difference est.", "diff. est.") if sens == "all_S" else "", name]
                                   + [ci(x[p]["estimate"], x[p]["ci_lo"], x[p]["ci_hi"], 3) for p in ["beta_S", "beta_k", "theta"]]
                                   + [re.sub(r"\bS\b", "$S$", re.sub(r"\bk\b", "$k$", str(x["theta"]["verdict"])))]) + "\\\\\n")
        rows.append("\\addlinespace[2pt]\n" if m != order[-1] else "")
    hdr = "Method & Sample & Slope, $\\log S$ & Slope, $\\log k$ & Sum of slopes & Verdict"
    return wrap("llcccl", hdr, "".join(rows))


E_ROWS = [("E1_SADE_vs_TINYTUNED", "tinyBenchmarks, tuned"), ("E2_SADE_vs_METABENCH", "metabench-style"),
          ("E3_SADE_vs_SRS", "SRS"), ("E4_SADE_vs_SRSCALLIN", "SRS + linear calibration"),
          ("E5_SADE_vs_SRSCALISO", "SRS + isotonic calibration")]
E_TIE = {"E1_SADE_vs_TINYTUNED": "TINY_TUNED", "E2_SADE_vs_METABENCH": "METABENCH", "E3_SADE_vs_SRS": "SRS",
         "E4_SADE_vs_SRSCALLIN": "SRS_CAL_LIN", "E5_SADE_vs_SRSCALISO": "SRS_CAL_ISO"}


def _t7(res, a, split, contrasts, ties):
    """Paired SADE-minus-comparator contrasts of extra_contrasts.csv at k = 50, S = all, group level, as delivered:
    MAE (pp), the ESS factor exp(LOGESS), tau-b; optionally the share of tied target pairs (extra_tie.csv)."""
    d = cell(load(res, "extra_contrasts", a.pilot), level="group", split=split, S="all", k=50)
    t = cell(load(res, "extra_tie", a.pilot), split=split, k=50).set_index(["group", "method"]) if ties else None
    ncol = 6 if ties else 5
    rows = []
    for g in [g for g in GROUPS if g in set(d["group"])]:
        rows.append(f"\\multicolumn{{{ncol}}}{{l}}{{\\emph{{{GROUPS[g]}}}}}\\\\\n")
        for c, name in E_ROWS:
            if c not in contrasts:
                continue
            x = cell(d, group=g, contrast=c)
            g_ = {m: cell(x, metric=m) for m in ("MAE", "LOGESS", "TAU")}
            if g_["MAE"].empty:
                continue
            mae, ess = g_["MAE"].iloc[0], g_["LOGESS"].iloc[0]
            cells_ = [name, str(int(mae["n_benchmarks"])), ci(mae["diff"], mae["ci_lo"], mae["ci_hi"], 2, 100)]
            import math
            cells_.append(ci(math.exp(ess["diff"]), math.exp(ess["ci_lo"]), math.exp(ess["ci_hi"])))
            if g_["TAU"].empty:
                cells_.append("--")
            else:
                tau = g_["TAU"].iloc[0]
                cells_.append(ci(tau["diff"], tau["ci_lo"], tau["ci_hi"], 3))
            if ties:
                cells_.append(f"{num(t.loc[(g, E_TIE[c]), 'tie_share_mean'])} / {num(t.loc[(g, 'SADE'), 'tie_share_mean'])}")
            rows.append(" & ".join(cells_) + "\\\\\n")
    hdr = ("Comparator & Bench. & $\\Delta$MAE (pp) & ESS factor & $\\Delta\\tau$-b"
           + (" & Ties (comp. / SADE)" if ties else ""))
    return wrap("lrccc" + ("c" if ties else ""), hdr, "".join(rows))


def t7a(res, a):
    return _t7(res, a, "interp", {"E1_SADE_vs_TINYTUNED", "E2_SADE_vs_METABENCH"}, False)


def t7b(res, a):
    return _t7(res, a, "extrap", {"E3_SADE_vs_SRS", "E4_SADE_vs_SRSCALLIN", "E5_SADE_vs_SRSCALISO"}, True)


def t3(res, a):
    """Appendix: the headline contrasts per benchmark, as delivered (Holm within group per contrast x metric)."""
    d = cell(load(res, "contrasts", a.pilot), level="benchmark", **HEADLINE)
    cols = [("C1_SADE_vs_SRS", "MAE"), ("C2_SADE_vs_SRCMEAN", "MAE"), ("C2r_SADE_vs_SRSCAL", "TAU")]
    rows = []
    for g in [g for g in GROUPS if g in set(d["group"])]:
        rows.append(f"\\multicolumn{{7}}{{l}}{{\\emph{{{GROUPS[g]}}}}}\\\\\n")
        for b in sorted(set(d[d["group"] == g]["benchmark_or_group"])):
            cells_ = [esc(b)]
            for c, m in cols:
                r = cell(d, benchmark_or_group=b, contrast=c, metric=m)
                if not len(r):
                    cells_ += ["--", "--"]; continue
                r = r.iloc[0]
                cells_ += [ci(r["diff"], r["ci_lo"], r["ci_hi"], 2, 100) if m == "MAE" else ci(r["diff"], r["ci_lo"], r["ci_hi"], 3),
                           num(r["p_holm"], 3)]
            rows.append(" & ".join(cells_) + "\\\\\n")
    hdr = ("& \\multicolumn{2}{c}{$\\Delta$MAE (pp) vs SRS} & \\multicolumn{2}{c}{$\\Delta$MAE (pp) vs mean of sources} & "
           "\\multicolumn{2}{c}{$\\Delta\\tau$-b vs SRS + calib.}\\\\\n"
           "\\cmidrule(lr){2-3}\\cmidrule(lr){4-5}\\cmidrule(lr){6-7}\nBenchmark & [95\\% CI] & $p$ (Holm) & [95\\% CI] & $p$ (Holm) & [95\\% CI] & $p$ (Holm)")
    return wrap("lrrrrrr", hdr, "".join(rows))


BP_LABEL = {"BP_aipw": "AIPW", "BP_anchor_points_predictor": "Anchor points (predictor)",
            "BP_anchor_points_weighted": "Anchor points (weighted)", "BP_gpirt": "GP-IRT", "BP_lasso": "Lasso",
            "BP_metabench": "metabench", "BP_pca": "PCA", "BP_pirt": "pIRT", "BP_random_sampling": "Random sampling",
            "BP_random_sampling_and_learn": "Random sampling and learn"}


def t8(res, a):
    """Appendix: the released implementations (benchpred) at the headline cell, from results/tidy_bp (exploratory).
    ESS ratio of each method with its CI and the paired log-ESS differences of SADE and of SRS + isotonic
    calibration over it (positive: the released method is behind). Each row is on the benchmarks the method covers."""
    bp = os.path.join(os.path.dirname(os.path.abspath(res)), "tidy_bp")
    s = load(bp, "benchpred_summary", a.pilot)
    c = load(bp, "benchpred_contrasts", a.pilot)
    rows = []
    for g in GROUPS:
        sg = s[(s["group"] == g) & (s["metric"] == "ESS_RATIO")]
        allb = set(" ".join(sg["benchmarks"]).split())
        full = max(sg["n_benchmarks"])
        covered = {m: sg[(sg["bp_method"] == m) & (sg["method"] == m)].iloc[0] for m in BP_LABEL}
        part = {m: set(r["benchmarks"].split()) for m, r in covered.items() if r["n_benchmarks"] < full}
        sub = sorted(set().union(*part.values())) if part else []
        head = f"{GROUPS[g]} ({full} benchmarks"
        if part:
            common_b = set.intersection(*part.values())
            head += "; \\textdagger{} only " + ", ".join(f"\\texttt{{{esc(b)}}}" for b in sorted(common_b))
        rows.append(f"\\multicolumn{{4}}{{l}}{{\\emph{{{head})}}}}\\\\\n")
        for m, lab in BP_LABEL.items():
            r = covered[m]
            cs = c[(c["group"] == g) & (c["metric"] == "LOGESS")].set_index("contrast")
            d1, d2 = cs.loc[f"SADE_vs_{m}"], cs.loc[f"SRS_CAL_ISO_vs_{m}"]
            dag = "\\textdagger{}" if m in part else ""
            rows.append(f"\\quad {lab}{dag} & {ci(r['value'], r['ci_lo'], r['ci_hi'])} & "
                        f"{ci(d1['diff'], d1['ci_lo'], d1['ci_hi'])} & {ci(d2['diff'], d2['ci_lo'], d2['ci_hi'])}\\\\\n")
        if g != list(GROUPS)[-1]:
            rows.append("\\midrule\n")
    return wrap("lccc", "Method & ESS ratio [95\\% CI] & SADE vs method & SRS+cal.\\ vs method", "".join(rows))


def t8b(res, a):
    """Appendix: the benchpred check at S = all, 30 and 10 for the three methods run at fewer sources (interpolation, k = 50 requested) from results/tidy_bp
    (exploratory): ESS ratio of each released method, the paired log-ESS differences of SADE and of SRS + isotonic
    calibration over it, and the number of items the method returned (benchpred_coreset_sizes.csv: partition-weighted mean
    over the group's benchmarks, and the smallest returned)."""
    import pandas as pd
    bp = os.path.join(os.path.dirname(os.path.abspath(res)), "tidy_bp")
    cs = pd.read_csv(os.path.join(bp, "benchpred_coreset_sizes.csv"))
    size_name = {"BP_lasso": "lasso", "BP_metabench": "metabench", "BP_random_sampling_and_learn": "random_sampling_and_learn"}
    rows = []
    for S in ["all", "30", "10"]:
        sfx = "" if S == "all" else f"_S{S}"
        s = load(bp, f"benchpred_summary{sfx}", a.pilot)
        c = load(bp, f"benchpred_contrasts{sfx}", a.pilot)
        lab = "$S{=}$ all" if S == "all" else f"$S{{=}}{S}$"
        rows.append(f"\\multicolumn{{5}}{{l}}{{\\textbf{{{lab} sources}}}}\\\\\n")
        for g in GROUPS:
            sg = s[(s["group"] == g) & (s["metric"] == "ESS_RATIO")]
            n_b = max(sg["n_benchmarks"])
            rows.append(f"\\multicolumn{{5}}{{l}}{{\\emph{{{GROUPS[g]}, {n_b} benchmarks}}}}\\\\\n")
            cg = c[(c["group"] == g) & (c["metric"] == "LOGESS")].set_index("contrast")
            for m in size_name:
                r = sg[(sg["bp_method"] == m) & (sg["method"] == m)].iloc[0]
                z = cs[(cs["cell"] == f"interp_S{S}") & (cs["method"] == size_name[m]) & cs["benchmark"].isin(r["benchmarks"].split())]
                items = f"{(z['mean'] * z['n_partitions']).sum() / z['n_partitions'].sum():.0f} ({z['min'].min():.0f})"
                d1, d2 = cg.loc[f"SADE_vs_{m}"], cg.loc[f"SRS_CAL_ISO_vs_{m}"]
                rows.append(f"\\quad {BP_LABEL[m].replace('Random sampling and learn', 'RSL')} & {ci(r['value'], r['ci_lo'], r['ci_hi'])} & "
                            f"{ci(d1['diff'], d1['ci_lo'], d1['ci_hi'])} & {ci(d2['diff'], d2['ci_lo'], d2['ci_hi'])} & {items}\\\\\n")
        if S != "10":
            rows.append("\\midrule\n")
    return wrap("lcccc", "Method & ESS ratio [95\\% CI] & SADE vs method & SRS+cal.\\ vs method & Items (min)", "".join(rows))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("results"); p.add_argument("out"); p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for name, fn in [("T1", t1), ("T2a_main", t2a), ("T2a_full", lambda r, a: t2a(r, a, full=True)), ("T2b_main", t2b_main), ("T2b", t2b), ("T3", t3), ("T4", t4), ("T4x", t4x), ("T5", t5), ("T6", t6), ("T7a", t7a), ("T7b", t7b), ("T8", t8), ("T8b", t8b)]:
        txt = fn(a.results, a)
        if a.pilot:
            txt = "% PILOT - not results\n" + txt
        open(f"{a.out}/{name}.tex", "w").write(txt)


if __name__ == "__main__":
    main()
