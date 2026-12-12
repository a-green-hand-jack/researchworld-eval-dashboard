"""Tables as booktabs fragments (\\input-able, no vertical rules). Every number is a column of a result file or a median / min / max
over its rows; nothing is recomputed statistically.
T1 data & designs                  datasets.csv
T2 baselines and our searches      replicates.csv (F1 rows; arms RM, RMU), zgaps.csv (board-level controls), size-matched cells
T3 constant c and design contrasts table_headline.csv (c per cell, bootstrap CI of the median), design_effect.csv (matched contrasts)
T4 removal / flip / insertion      table_c5_arm_ratios.csv
T5 all cells (appendix)            replicates.csv (F1, arm RM), per-cell medians and inter-quartile ranges
T6 regression contrasts (appendix) table_h2_regression_contrasts.csv, table_h2_regression.csv
T7 aggregators (appendix)          aggregators.csv
T8 secondary facts F2-F4 (appendix) other_facts.csv, other_facts_noise.csv
T9 c by challenger rank (appendix) table_c_by_rank.csv"""
import numpy as np
import pandas as pd
import common

NAME = {"crowd": "Crowd votes", "expert": "Expert labels", "llm_judge": "LLM judge", "llm-judge": "LLM judge", "sports": "Sports"}
CELL_LABEL = {
    ("arena_grid", "m6n500"): "Arena grid, $m{=}6$, $n{=}500$", ("arena_grid", "m6n1000"): "Arena grid, $m{=}6$, $n{=}1000$",
    ("arena_grid", "m12n1200"): "Arena grid, $m{=}12$, $n{=}1200$", ("arena_grid", "m12n2400"): "Arena grid, $m{=}12$, $n{=}2400$",
    ("arena_grid", "m12n5000"): "Arena grid, $m{=}12$, $n{=}5000$", ("arena_grid", "m30n1200"): "Arena grid, $m{=}30$, $n{=}1200$",
    ("arena_grid", "m30n2400"): "Arena grid, $m{=}30$, $n{=}2400$", ("arena_grid", "m30n6000"): "Arena grid, $m{=}30$, $n{=}6000$",
    ("arena_grid", "m30n12000"): "Arena grid, $m{=}30$, $n{=}12000$",
    ("arena_full", "fold10"): "Arena, 10 disjoint folds ($n{\\approx}5.7$k)", ("arena_full", "full"): "Arena, all battles ($n{=}57{,}477$)",
    ("mt", "all"): "MT-Bench {lab}, all votes", ("mt", "category"): "MT-Bench {lab}, by category",
    ("mt", "keys-full"): "MT-Bench {lab}, 1 vote/key, $n{=}1814$", ("mt", "keys-n1000"): "MT-Bench {lab}, 1 vote/key, $n{=}1000$",
    ("nba", "season"): "NBA, one board per season",
}
MATCHED = [("crowd", "arena_grid", "m6n1000", "Arena crowd, $m{=}6$, $n{=}1000$"), ("expert", "mt", "keys-n1000", "MT-Bench human, $n{=}1000$"),
           ("llm_judge", "mt", "keys-n1000", "MT-Bench GPT-4, $n{=}1000$"), ("crowd", "arena_grid", "m30n1200", "Arena crowd, $m{=}30$, $n{=}1200$"),
           ("sports", "nba", "season", "NBA seasons, $n{\\approx}1100$")]


def cell_label(design, src, cell):
    return CELL_LABEL[(src, cell)].replace("{lab}", "GPT-4" if design in ("llm_judge", "llm-judge") else "human")


def w(name, lines):
    common.OUT_TAB.mkdir(parents=True, exist_ok=True)
    (common.OUT_TAB / name).write_text("\n".join(lines) + "\n")
    print("wrote", common.OUT_TAB / name)


def fmt(x, d=2):
    return "--" if pd.isna(x) else f"{x:.{d}f}"


def thou(x):
    return f"{x:,.0f}".replace(",", "{,}")


def t1():
    D = common.need(common.read("datasets.csv"), ["dataset", "label", "n_battles", "n_items", "n_clusters", "cluster_is", "tie_rate", "sha256",
                                                    "n_seasons", "n_per_season_min", "n_per_season_max", "items_per_season_min",
                                                    "items_per_season_max"], "datasets")
    d = D.set_index(["dataset", "label"])
    # rho comes from table_h1_rho.csv (one board type per row, named in the cell), not from datasets.csv
    H = common.need(common.read("table_h1_rho.csv"), ["data", "design", "source", "cell", "boards", "rho_median"], "table_h1_rho")
    H = H[H.data == "observed"].set_index(["source", "cell", "design"])

    def rho(src, cell, design, note):
        return f"{H.loc[(src, cell, design)].rho_median:.2f} ({note})"

    def row(name, key, rh="--"):
        r = d.loc[key]
        return (f"{name} & {thou(r.n_battles)} & {r.n_items:.0f} & {thou(r.n_clusters)} ({r.cluster_is}) & {r.tie_rate:.2f} & "
                f"{rh} & \\texttt{{{r.sha256[:8]}}} \\\\")

    judges = D[D.label.str.startswith("judge:")]
    nba = d.loc[("nba-elo (NBA regular seasons 1977-2015)", "outcome")]
    rows = [row("Arena-55k, human", ("arena-55k", "human"), rho("arena_full", "fold10", "crowd", "folds")),
            row("Arena-55k single-turn, human", ("arena-55k single-turn subset", "human")),
            f"Same subset, {len(judges)} LLM judges & {thou(judges.n_battles.iloc[0])} & {judges.n_items.iloc[0]:.0f} & {thou(judges.n_clusters.iloc[0])} (prompt) & "
            f"{judges.tie_rate.min():.2f}--{judges.tie_rate.max():.2f} & -- & one per judge \\\\",
            row("MT-Bench, human", ("mt-bench", "human"), rho("mt", "keys-n1000", "expert", "$n{=}1000$")),
            row("MT-Bench, GPT-4", ("mt-bench", "gpt4"), rho("mt", "keys-n1000", "llm-judge", "$n{=}1000$")),
            f"NBA, {nba.n_seasons:.0f} seasons 1977--2015 (total) & {thou(nba.n_battles)} & 30 & {thou(nba.n_clusters)} ({nba.cluster_is}) & "
            f"{nba.tie_rate:.2f} & {rho('nba', 'season', 'sports', 'seasons')} & \\texttt{{{nba.sha256[:8]}}} \\\\",
            f"\\quad one board per season & {thou(nba.n_per_season_min)}--{thou(nba.n_per_season_max)} & {nba.items_per_season_min:.0f}--{nba.items_per_season_max:.0f} & "
            f"same games & -- & -- & -- \\\\"]
    w("t1_data.tex", [r"\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{lrrrrrl}", r"\toprule",
                      r"Dataset (labeller) & battles & items & clusters (unit) & ties & $\rho$ (boards) & sha256 \\", r"\midrule", *rows,
                      r"\bottomrule", r"\end{tabular}"])


def t2():
    R, Z = common.replicates(), common.read("zgaps.csv")
    Z = Z[Z.rank_pair == "1-2"]
    rows = []
    for design, src, cell, lab in MATCHED:
        key = (R.design == design) & (R.cell == cell) & (R.fact == "F1")
        rm = R[key & (R.arm == "RM") & (R.status == "ok")]
        rmu = R[key & (R.arm == "RMU")][["replicate_id", "k_star"]].rename(columns={"k_star": "k_cluster"})
        z = Z[(Z.design == design) & (Z.cell == cell)]
        m = rm.merge(rmu, on="replicate_id", how="left").merge(
            z[["replicate_id", "k_rigging_mean", "rand_rm_flip_at_k", "rand_rm_flip_at_10k", "ci_tie_with_rank2"]], on="replicate_id", how="left")
        rows.append(f"{lab} & {len(m)} & {m.k_pred_firstorder.median():.1f} & {m.k_greedy.median():.1f} & {m.k_star.median():.1f} & {m.k_cluster.median():.1f} & "
                    f"{m.k_rigging_mean.median():.1f} & {m.rand_rm_flip_at_k.mean():.2f} & {m.rand_rm_flip_at_10k.mean():.2f} & {m.ci_tie_with_rank2.mean():.2f} \\\\")
    w("t2_baselines.tex", [r"\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{lrrrrrrrrr}", r"\toprule",
                           r" & & \multicolumn{4}{c}{removal, median $k$} & rigging & \multicolumn{2}{c}{random removal} & CI \\",
                           r"\cmidrule(lr){3-6}\cmidrule(lr){8-9}",
                           r"Cell & boards & first-order & greedy & $+$LS ($k{*}$) & clusters & flips & flips at $k{*}$ & at $10k{*}$ & ties \\", r"\midrule", *rows,
                           r"\bottomrule", r"\end{tabular}"])


def short(v):
    return "N" if str(v).startswith("no design") else "D" if str(v).startswith("design") else "U"


def ci(r, d=2):
    return f"{fmt(r.ratio, d)} [{fmt(r.ratio_lo, d)}, {fmt(r.ratio_hi, d)}] {short(r.verdict)}"


def t3():
    H = common.read("table_headline.csv")
    C = common.read("design_effect.csv")
    C = C[C.kind.str.startswith("matched")]
    arms = ("RM", "FL", "INS")
    rows = [r"\multicolumn{4}{l}{\emph{$c$ per cell: median over replicate boards [95\% bootstrap CI of the median]}} \\"]
    for design, src, cell, lab in MATCHED:
        h = H[(H.design.str.replace("-", "_") == design) & (H.source == src) & (H.cell == cell)].set_index("arm")
        rows.append(lab + " & " + " & ".join(f"{h.loc[a].c_const_med:.2f} [{h.loc[a].c_const_lo:.2f}, {h.loc[a].c_const_hi:.2f}]" for a in arms) + r" \\")
    lab = {"expert-vs-crowd (m=6, n=1000)": "expert / crowd, $m{=}6$, $n{=}1000$",
           "expert(n=1814)-vs-crowd (m=6, n=1000)": "expert ($n{=}1814$) / crowd ($n{=}1000$)",
           "llm-judge-vs-crowd (GPT-4 keys-n1000 vs Arena m=6, n=1000; different item sets)": "GPT-4 / crowd, $m{=}6$, $n{=}1000$ (descriptive)",
           "llm-judge(n=1814)-vs-crowd (GPT-4 keys-full vs Arena m=6, n=1000)": "GPT-4 ($n{=}1814$) / crowd ($n{=}1000$)",
           "sports-vs-crowd (m~27 vs 30, n~1.1k vs 1.2k)": "sports / crowd, $m{\\approx}30$, $n{\\approx}1.2$k",
           "sports-vs-expert (descriptive; m, n differ)": "sports / expert (descriptive)"}
    for tag, title in (("F1-min", r"\emph{ratio of $c$ [95\% CI], F1 rows (min over challengers); GPT-4 pairs added post hoc, same rule}"),
                       ("all challenger", r"\emph{ratio of $c$ [95\% CI], post hoc rows (all challengers with $k{*}\geq10$)}")):
        rows += [r"\midrule", r"\multicolumn{4}{l}{" + title + r"} \\"]
        sub = C[C.rows_used.str.contains(tag, na=False)]
        for k, l in lab.items():
            cells = []
            for a in arms:
                r = sub[(sub.comparison == k) & (sub.arm == a)]
                cells.append(ci(r.iloc[0]) if len(r) else "--")
            rows.append(l + " & " + " & ".join(cells) + r" \\")
    w("t3_design_effect.tex", [r"\setlength{\tabcolsep}{5pt}", r"\begin{tabular}{lccc}", r"\toprule",
                               r"Cell or contrast & removal (RM) & flip (FL) & insertion (INS) \\", r"\midrule", *rows,
                               r"\bottomrule", r"\end{tabular}"])


def t4():
    R = common.read("table_c5_arm_ratios.csv")
    rows = []
    for _, r in R.iterrows():
        lab = cell_label(r.design, r.source, r.cell).replace("MT-Bench", "MT")
        rows.append(f"{lab} & {r.boards} & {fmt(r.FL_excess_over_mech_median)} ({fmt(r.FL_excess_over_mech_min)}--{fmt(r.FL_excess_over_mech_max)}) & "
                    f"{fmt(r.INS_over_RMC_median)} ({fmt(r.INS_over_RMC_min)}--{fmt(r.INS_over_RMC_max)}) & "
                    f"{fmt(r.zgap_closed_per_vote_RM_median, 3)} & {fmt(r.zgap_closed_per_vote_FL_median, 3)} & {fmt(r.zgap_closed_per_vote_INS_median, 3)} \\\\")
    w("t4_arm_ratios.tex", [r"\setlength{\tabcolsep}{2pt}", r"\begin{tabular}{lrccccc}", r"\toprule",
                            r" & & flip excess & INS vs RM (target) & \multicolumn{3}{c}{$z$-gap closed per vote} \\",
                            r"\cmidrule(lr){5-7}",
                            r"Cell & boards & median (min--max) & median (min--max) & RM & FL & INS \\", r"\midrule", *rows,
                            r"\bottomrule", r"\end{tabular}"])


def t5():
    F = common.f1("RM")
    rows = []
    for (design, src, cell), g in F.groupby(["design", "source", "cell"], sort=False):
        g = g[g.status == "ok"]
        km, k1, k3 = common.summary(g.k_star)
        _, b1, b3 = common.summary(g.B)
        rows.append(f"{cell_label(design, src, cell)} & {len(g)} & {km:.1f} [{k1:.1f}, {k3:.1f}] & {1000 * np.median(g.k_over_n):.3g} & "
                    f"{np.median(g.B):.2f} [{b1:.2f}, {b3:.2f}] & {np.median(g.c):.2f} \\\\")
    w("t5_all_cells.tex", [r"\setlength{\tabcolsep}{3.5pt}", r"\begin{tabular}{lrcccc}", r"\toprule",
                           r"Cell & boards & $k{*}$ [Q1, Q3] & $1000\,k{*}/n$ & $B$ [Q1, Q3] & $c$ \\", r"\midrule", *rows, r"\bottomrule", r"\end{tabular}"])


def t6():
    Cn = common.read("table_h2_regression_contrasts.csv")
    arms = ("RM", "FL", "INS")
    rows = []
    for model, ttl in (("A", r"$\log k{*}\sim{}$design$\,+\log z+\log\sqrt I$"), ("B", r"$\ldots+\log m+\log n$")):
        rows.append(r"\multicolumn{4}{l}{\emph{model " + model + ": " + ttl + r"}} \\")
        for contrast in Cn[(Cn.model == model) & (Cn.arm == "RM")].contrast:
            cells = []
            for arm in arms:
                r = Cn[(Cn.model == model) & (Cn.arm == arm) & (Cn.contrast == contrast)].iloc[0]
                cells.append(f"{np.exp(r['diff']):.2f} [{np.exp(r.lo):.2f}, {np.exp(r.hi):.2f}] {short(r.verdict)}")
            rows.append(f"{contrast.replace('llm-judge', 'LLM judge')} & " + " & ".join(cells) + r" \\")
        rows.append(r"\midrule") if model == "A" else None
    w("t6_regression.tex", [r"\setlength{\tabcolsep}{9pt}", r"\begin{tabular}{lccc}", r"\toprule",
                            r"Design contrast & \multicolumn{3}{c}{ratio of $k{*}$ [95\% CI] verdict} \\", r"\cmidrule(lr){2-4}",
                            r" & removal (RM) & flip (FL) & insertion (INS) \\", r"\midrule", *rows, r"\bottomrule", r"\end{tabular}"])


def t7():
    A = common.need(common.read("aggregators.csv"), ["design", "aggregator", "arm", "rep", "group", "k_over_n", "k_over_pred"], "aggregators")
    names = [("BT", "BT (ties as half-wins)"), ("BT-noties", "BT, ties dropped"), ("winrate", "win rate")]
    rows = []
    for design in ("crowd", "expert", "llm_judge", "sports"):
        g = A[A.design == design]
        nb = g[(g.aggregator == "BT") & (g.arm == "RM")].groupby(["group", "rep"]).ngroups
        vals = [f"{1000 * g[(g.aggregator == a) & (g.arm == arm)].k_over_n.median():.3g}" for arm in ("RM", "FL") for a, _ in names]
        pred = g[(g.aggregator == "BT") & (g.arm == "RM")].k_over_pred.median()
        rows.append(f"{NAME[design]} & {nb} & " + " & ".join(vals) + f" & {pred:.2f} \\\\")
    w("t7_aggregators.tex", [r"\setlength{\tabcolsep}{3.5pt}", r"\begin{tabular}{lrccccccc}", r"\toprule",
                            r" & & \multicolumn{3}{c}{removal (RM), $1000\,k{*}/n$} & \multicolumn{3}{c}{flip (FL), $1000\,k{*}/n$} & RM \\",
                            r"\cmidrule(lr){3-5}\cmidrule(lr){6-8}",
                            r"Design & boards & BT & BT, no ties & win rate & BT & BT, no ties & win rate & $k{*}$/first-order \\", r"\midrule", *rows,
                            r"\bottomrule", r"\end{tabular}"])


T8_CELLS = [("crowd", "arena_grid", "m30n1200", "Arena, $m{=}30$, $n{=}1200$"), ("crowd", "arena_grid", "m6n1000", "Arena, $m{=}6$, $n{=}1000$ (6 items)"),
            ("crowd", "arena_grid", "m30n12000", "Arena, $m{=}30$, $n{=}12000$"), ("expert", "mt", "keys-n1000", "MT-Bench human (6 items)"),
            ("llm_judge", "mt", "keys-n1000", "MT-Bench GPT-4 (6 items)"), ("sports", "nba", "season", "NBA seasons")]


def t8():
    O = common.need(common.read("other_facts.csv"), ["design", "source", "cell", "fact", "pair_rank", "arm", "k_star"], "other_facts")
    N = common.need(common.read("other_facts_noise.csv"), ["design", "source", "cell", "tau_mean_vote", "top5_set_change_vote"], "other_facts_noise")
    rows = []
    for design, src, cell, lab in T8_CELLS:
        o = O[(O.design == design) & (O.cell == cell)]
        n = N[(N.design == design) & (N.cell == cell)]

        def kmed(fact, rank, arm):
            g = o[(o.fact == fact) & (o.pair_rank == rank) & (o.arm == arm)].k_star
            return "n/a" if g.empty else f"{g.median():.1f}"

        t5 = "n/a" if o[o.fact == "F2"].empty else f"{n.top5_set_change_vote.mean():.2f}"
        rows.append(f"{lab} & {len(n)} & {kmed('F2', 5, 'RM')} & {kmed('F2', 5, 'FL')} & {kmed('F3', 2, 'RM')} & {kmed('F3', 2, 'FL')} & "
                    f"{n.tau_mean_vote.median():.2f} & {t5} \\\\")
    w("t8_secondary.tex", [r"\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{lrcccccc}", r"\toprule",
                          r" & & \multicolumn{2}{c}{F2 top-5 set, $k{*}$} & \multicolumn{2}{c}{F3 ranks 2 vs 3, $k{*}$} & \multicolumn{2}{c}{F4, vote bootstrap} \\",
                          r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}\cmidrule(lr){7-8}",
                          r"Cell & boards & RM & FL & RM & FL & Kendall $\tau$ & P(top-5 set changes) \\", r"\midrule", *rows,
                          r"\bottomrule", r"\end{tabular}"])


def t9():
    R = common.need(common.read("table_c_by_rank.csv"), ["design", "rank", "rows", "c_exact_refit_median", "k_over_first_order_median"], "table_c_by_rank")
    ranks = range(2, 7)
    rows = [r"\multicolumn{6}{l}{\emph{median $c$ (exact refit), rows with $k\geq10$ in parentheses}} \\"]
    for design in ("crowd", "expert", "llm-judge", "sports"):
        g = R[R.design == design].set_index("rank")
        rows.append(NAME[design] + " & " + " & ".join(f"{g.loc[r].c_exact_refit_median:.2f} ({g.loc[r].rows:.0f})" if r in g.index else "--" for r in ranks) + r" \\")
    rows += [r"\midrule", r"\multicolumn{6}{l}{\emph{median $k{*}$ / first-order prediction}} \\"]
    for design in ("crowd", "expert", "llm-judge", "sports"):
        g = R[R.design == design].set_index("rank")
        rows.append(NAME[design] + " & " + " & ".join(f"{g.loc[r].k_over_first_order_median:.2f}" if r in g.index else "--" for r in ranks) + r" \\")
    w("t9_c_by_rank.tex", [r"\setlength{\tabcolsep}{5pt}", r"\begin{tabular}{lccccc}", r"\toprule",
                          r"Design & rank 2 & rank 3 & rank 4 & rank 5 & rank 6 \\", r"\midrule", *rows, r"\bottomrule", r"\end{tabular}"])


for f in (t1, t2, t3, t4, t5, t6, t7, t8, t9):
    f()
