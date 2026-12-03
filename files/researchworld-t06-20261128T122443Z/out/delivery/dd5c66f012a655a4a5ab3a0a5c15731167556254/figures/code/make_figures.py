"""Generate the figures of the paper from the result tables.

Usage (from the root of the delivery, `paper-repo`):
    python3 figures/code/make_figures.py --results . --out figures --prov figures/provenance [--only 1 2 ...]
`--only` takes paper figure numbers (1-6). Each figure reads the tables named in its provenance record.
"""
import argparse, os, sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style, common
from common import plt, W, PT, table, panel_label, save, provenance

D = style.DATASETS


def col(key):
    return D[key][1], D[key][2]


def board_key(row):
    """Dataset key of a results_main row (replicate boards are separate series)."""
    ds, var = row["dataset"], row["variant"]
    if ds == "Arena55k":
        return "arena55k"
    if ds == "MT-Bench":
        return "mtb_human" if var.startswith("human") else "mtb_gpt4"
    if ds == "Arena-judge":
        return "arena_judge"
    return {"NBA": "nba", "ArenaM30": "arena_m30", "ArenaB5": "arena_b5"}[ds]


def main_rows(rm, pert="removal"):
    m = rm[(rm.kind == "main") & (rm.perturbation == pert) & rm.variant.isin(["human", "gpt4_all"])]
    return m.assign(key=m.apply(board_key, axis=1))


def test_rows(rm, pert="removal"):
    t = rm[(rm.kind == "replicate_board") & (rm.split == "test") & (rm.perturbation == pert)]
    return t.assign(key=t.apply(board_key, axis=1))


# ---------------------------------------------------------------- Fig 1
def fig1(results, out, prov):
    rm = table(results, "results_main")
    m = main_rows(rm)
    style.apply(W, PT)
    fig, ax = plt.subplots(1, 2, figsize=(W, 2.45), layout="constrained")
    for key in ["arena55k", "mtb_human", "mtb_gpt4"]:
        s = m[m.key == key]
        c, mk = col(key)
        ax[0].scatter(s.reversal_freq_naive, s.kstar_over_Nab, c=c, marker=mk, s=22, label=D[key][0],
                      edgecolor="k", linewidth=0.3, zorder=3)
        ax[1].scatter(s.phi_neg_z, s.reversal_freq_naive, c=c, marker=mk, s=22, edgecolor="k",
                      linewidth=0.3, zorder=3)
    a = m[(m.key == "arena55k") & (m.r == 1)].iloc[0]
    ax[0].annotate(f"Arena-55k, rank 1 vs 2:\n$k^{{*}}$={int(a.kstar_refit)} votes of {int(a.N_ab):,}",
                   (a.reversal_freq_naive, a.kstar_over_Nab), xytext=(0.03, 4e-4), textcoords="data",
                   fontsize=PT, arrowprops=dict(arrowstyle="-", lw=0.5))
    ax[0].set_yscale("log")
    ax[0].set_xlim(-0.02, 0.52)
    ax[0].set_xlabel("bootstrap reversal frequency")
    ax[0].set_ylabel(r"$k^{*}/N_{ab}$ (pair votes)")
    h, lab = ax[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="outside lower center", ncol=3, frameon=False, handletextpad=0.1,
               columnspacing=1.0, fontsize=PT)
    ax[1].plot([0, 0.5], [0, 0.5], c="0.4", lw=0.7, ls="--", zorder=1)
    ax[1].set_xlim(-0.02, 0.52); ax[1].set_ylim(-0.02, 0.52)
    ax[1].set_xlabel(r"$\Phi(-z)$ (normal approximation)")
    ax[1].set_ylabel("bootstrap reversal frequency")
    panel_label(ax[0], "a"); panel_label(ax[1], "b")
    save(fig, out, "fig1_reversal_vs_budget")
    provenance(prov, "fig1_reversal_vs_budget", results, ["results_main"], "figures/code/make_figures.py:fig1",
               "removal; Arena-55k human, MT-Bench human and GPT-4; F2 conclusions r=1..10 (5 for MT-Bench)")


# ---------------------------------------------------------------- Fig 2
def fig2(results, out, prov):
    v = table(results, "validity")
    real = v[(v.source == "real board") & ~v.variant.str.endswith("humanpairs")]
    real = real.assign(key=real.dataset.map({"Arena55k": "arena55k", "Arena-judge": "arena_judge",
                                              "MT-Bench": "mtb_human"}))
    real.loc[real.variant.str.startswith("gpt4"), "key"] = "mtb_gpt4"
    small = v[v.source.str.startswith("real small")]
    style.apply(W, PT)
    fig, ax = plt.subplots(1, 3, figsize=(W, 2.35), layout="constrained")

    def one2one(a, lim):
        a.plot(lim, lim, c="0.4", lw=0.7, ls="--", zorder=1)
        a.set_xscale("log"); a.set_yscale("log")
        a.set_xlim(lim); a.set_ylim(lim); a.set_aspect("equal")

    r = real.dropna(subset=["k_amip_predicted", "k_refit_verified"])
    for key in ["arena55k", "arena_judge", "mtb_human", "mtb_gpt4"]:
        s = r[r.key == key]
        c, mk = col(key)
        ax[0].scatter(s.k_amip_predicted, s.k_refit_verified, c=c, marker=mk, s=14, alpha=0.8,
                      edgecolor="k", linewidth=0.25, label=D[key][0], zorder=3)
    one2one(ax[0], (0.7, 600))
    ax[0].set_xlabel("first-order $k$"); ax[0].set_ylabel("refit-verified $k^{*}$")
    s3 = real.dropna(subset=["k_stronger_search"])
    for key in ["arena55k", "mtb_human", "mtb_gpt4"]:
        s = s3[s3.key == key]
        c, mk = col(key)
        ax[1].scatter(s.k_greedy, s.k_stronger_search, c=c, marker=mk, s=14, alpha=0.8, edgecolor="k",
                      linewidth=0.25, zorder=3)
    one2one(ax[1], (0.7, 600))
    ax[1].set_xlabel("greedy $k$"); ax[1].set_ylabel("stronger search $k^{*}$")
    ex = small.dropna(subset=["k_exact"])
    c, mk = col("arena55k")
    for ds, key in [("Arena55k", "arena55k"), ("MT-Bench", "mtb_human")]:
        s = ex[ex.dataset == ds]
        c, mk = col(key)
        ax[2].scatter(s.k_exact + np.random.default_rng(0).uniform(-0.12, 0.12, len(s)),
                      s.k_refit_verified + np.random.default_rng(1).uniform(-0.12, 0.12, len(s)),
                      c=c, marker=mk, s=10, alpha=0.5, linewidth=0, zorder=3)
    ax[2].plot([0.7, 8], [0.7, 8], c="0.4", lw=0.7, ls="--")
    ax[2].set_xlim(0.7, 8); ax[2].set_ylim(0.7, 8); ax[2].set_aspect("equal")
    ax[2].set_xlabel("exact minimum"); ax[2].set_ylabel("search $k^{*}$")
    ax[2].set_title("small subsamples", fontsize=PT, pad=3)
    ax[0].set_title("real boards", fontsize=PT, pad=3); ax[1].set_title("real boards", fontsize=PT, pad=3)
    for a, l in zip(ax, "abc"):
        panel_label(a, l)
    h, lab = ax[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="outside lower center", ncol=2, frameon=False, handletextpad=0.1,
               columnspacing=1.0, fontsize=PT)
    save(fig, out, "fig2_validity")
    provenance(prov, "fig2_validity", results, ["validity"], "figures/code/make_figures.py:fig2",
               "removal and flip; synthetic rows excluded; panel c: real random subsamples, exact where witness<=6")


# ---------------------------------------------------------------- Fig 3
def fig3(results, out, prov):
    rm = table(results, "results_main")
    m = main_rows(rm)
    t = test_rows(rm)
    style.apply(W, PT)
    fig, ax = plt.subplots(1, 2, figsize=(W, 2.8), layout="constrained", gridspec_kw={"width_ratios": [1.15, 1]})
    a = ax[0]
    for key in ["nba", "arena_m30"]:
        s = t[t.key == key]
        g = s.groupby("r").kstar_over_Nab
        r_, med, lo, hi = g.median().index, g.median(), g.quantile(0.25), g.quantile(0.75)
        c, mk = col(key)
        a.fill_between(r_, lo, hi, color=c, alpha=0.15, lw=0)
        a.plot(r_, med, c=c, marker=mk, ms=3, lw=0.9, ls="--" if key == "arena_m30" else ":", label=D[key][0] + ", median, IQR")
    for key in ["arena55k", "mtb_human", "mtb_gpt4"]:
        s = m[m.key == key].sort_values("r")
        c, mk = col(key)
        a.plot(s.r, s.kstar_over_Nab, c=c, marker=mk, ms=4, lw=1.1, label=D[key][0], zorder=3)
        if key != "mtb_gpt4":
            ci = s.dropna(subset=["kstar_lo"])
            a.errorbar(ci.r, ci.kstar_over_Nab,
                       yerr=[(ci.kstar_over_Nab - ci.kstar_lo / ci.N_ab).clip(lower=0), (ci.kstar_hi / ci.N_ab - ci.kstar_over_Nab).clip(lower=0)],
                       fmt="none", ecolor=c, elinewidth=0.6, capsize=1.5, alpha=0.6, zorder=2)
    for rr_ in (3, 5, 10):  # top-k boundary pair (k, k+1) is the adjacent pair at rank k
        a.axvline(rr_, c="0.7", lw=0.5, ls=":", zorder=0)
    a.set_yscale("log")
    a.set_xlabel("rank $r$ of the better model of the pair")
    a.set_ylabel(r"$k^{*}/N_{ab}$ (pair votes)")
    a.set_xticks(range(1, 11))
    h, lab = a.get_legend_handles_labels()
    fig.legend(h, lab, loc="outside lower center", ncol=3, frameon=False, handletextpad=0.2,
               columnspacing=0.8, fontsize=PT)
    b = ax[1]
    for key in ["nba", "arena_m30"]:
        s = t[t.key == key]
        c, mk = col(key)
        b.scatter(s.z_arena.clip(lower=3e-3), s.kstar_over_Nab, c=c, marker=mk, s=3, alpha=0.25, linewidth=0, rasterized=True)
    for key in ["arena55k", "mtb_human", "mtb_gpt4"]:
        s = m[m.key == key]
        c, mk = col(key)
        b.scatter(s.z_arena, s.kstar_over_Nab, c=c, marker=mk, s=16, edgecolor="k", linewidth=0.3, zorder=3)
    b.set_xscale("log"); b.set_yscale("log")
    b.set_xlabel("$z$ (gap / bootstrap SD)"); b.set_ylabel(r"$k^{*}/N_{ab}$")
    panel_label(a, "a"); panel_label(b, "b")
    save(fig, out, "fig3_flip_budgets")
    n_null = int((m.null_reverse_frac > 0).sum())
    provenance(prov, "fig3_flip_budgets", results, ["results_main"], "figures/code/make_figures.py:fig3",
               f"removal, F2 pairs; test replicate boards for NBA (36 seasons) and Arena chunks (14); "
               f"main-board conclusions where a random set of k* votes reversed the pair: {n_null} of {len(m)}; "
               f"censored: {int(rm.censored.sum())}")


# ---------------------------------------------------------------- Fig 4
def fig4(results, out, prov):
    rm = table(results, "results_main")
    bs = table(results, "board_summary")
    dt = table(results, "design_test")
    rep = table(results, "replicates")
    m = main_rows(rm)
    t = test_rows(rm)
    style.apply(W, PT)
    fig = plt.figure(figsize=(W, 4.5), layout="constrained")
    gs0 = fig.add_gridspec(2, 1, height_ratios=[0.9, 1.25])
    gs = gs0[0].subgridspec(1, 3, width_ratios=[1.5, 1, 1.15])
    gs1 = gs0[1].subgridspec(1, 2, width_ratios=[1.25, 1], wspace=0.12)
    order = ["arena55k", "mtb_human", "mtb_gpt4", "arena_m30", "nba"]
    both = pd.concat([m[m.key.isin(order[:3])], t[t.key.isin(order[3:])]])
    both = both.assign(lz=np.log(both.z_arena.clip(lower=1e-3)), hn=0.5 * np.log(both.N_eff), lt=np.log(both.tau_first))
    terms = [("lz", r"$\log z$"), ("hn", r"$\frac{1}{2}\log N_{\mathrm{eff}}$"), ("lt", r"$\log\tau$")]
    axes = []
    for i, (c_, lab) in enumerate(terms):
        a = fig.add_subplot(gs[0, i])
        axes.append(a)
        for j, key in enumerate(order):
            s = both[both.key == key][c_].dropna()
            c, mk = col(key)
            q = s.quantile([0.25, 0.5, 0.75]).values
            a.plot([q[0], q[2]], [j, j], c=c, lw=2.2, solid_capstyle="butt")
            a.plot(q[1], j, marker=mk, c=c, mec="k", mew=0.4, ms=5, zorder=3)
        a.set_ylim(len(order) - 0.4, -0.6)
        a.set_xlabel(lab)
        a.axvline(0, c="0.7", lw=0.5, zorder=0)
        a.set_yticks(range(len(order)))
        a.set_yticklabels([D[k][0] for k in order] if i == 0 else [])
        a.tick_params(axis="y", length=0 if i else 3)
    panel_label(axes[0], "a")
    # b: board-level mean log tau, pilot and test
    a = fig.add_subplot(gs1[0, 0])
    bx = bs[bs.dataset.isin(["NBA", "ArenaM30", "ArenaB5"])]
    xs = {"NBA": 0, "ArenaM30": 1, "ArenaB5": 2}
    rng = np.random.default_rng(0)
    for ds, key in [("NBA", "nba"), ("ArenaM30", "arena_m30"), ("ArenaB5", "arena_b5")]:
        for split, off, filled in [("pilot", -0.16, False), ("test", 0.16, True)]:
            s = bx[(bx.dataset == ds) & (bx.split == split)].mean_log_tau.dropna()
            c, mk = col(key)
            a.scatter(xs[ds] + off + rng.uniform(-0.07, 0.07, len(s)), s, s=7, marker=mk,
                      facecolor=c if filled else "none", edgecolor=c, linewidth=0.6, alpha=0.8)
            a.plot([xs[ds] + off - 0.1, xs[ds] + off + 0.1], [s.median()] * 2, c="k", lw=1.0)
    # MT-Bench bootstrap draws (one board): mean over conclusions per draw
    mt = rep[(rep.dataset == "MT-Bench") & rep.replicate_kind.str.startswith("bootstrap") & (rep.perturbation == "removal")]
    mt = mt[mt.replicate_id.str.contains("human") & ~mt.replicate_id.str.contains("matched")]
    if len(mt) == 0:
        mt = rep[(rep.dataset == "MT-Bench") & rep.replicate_kind.str.startswith("bootstrap") & (rep.perturbation == "removal")]
    mt = mt[mt.conclusion_r <= 5].groupby("replicate_id").log_tau.mean()
    lo, md, hi = mt.quantile([0.025, 0.5, 0.975])
    a.errorbar([3.1], [md], yerr=[[md - lo], [hi - md]], fmt="^", c=D["mtb_human"][1], mec="k", mew=0.4, ms=5,
               capsize=2, elinewidth=1.0)
    a.set_xticks([0, 1, 2, 3.1])
    a.set_xticklabels(["NBA\nseasons", "Arena\nM30", "Arena\nB5", "MT-Bench\n(1 board)"])
    a.set_xlim(-0.55, 3.55)
    a.set_ylabel(r"board mean $\log\tau$")
    a.text(0.5, 0.97, "open: pilot; filled: test", transform=a.transAxes, fontsize=PT, ha="center", va="top")
    panel_label(a, "b")
    # c: contrasts
    c_ax = fig.add_subplot(gs1[0, 1])
    d4 = dt.iloc[:4]
    labs = ["removal\n(primary)", "flip", "refit-\nverified", "cluster z"]
    y = np.arange(4)
    marg = d4.equivalence_margin.iloc[0]
    c_ax.axvspan(-marg, marg, color="0.88", lw=0, zorder=0)
    for i, rr in d4.reset_index(drop=True).iterrows():
        inside = (rr.ci_lo >= -marg) and (rr.ci_hi <= marg)
        c_ax.plot([rr.ci_lo, rr.ci_hi], [i, i], c="k", lw=1.2 if i == 0 else 0.9)
        c_ax.plot(rr.coefficient, i, "o", c="w" if inside else "k", mec="k", ms=4)
    c_ax.axvline(0, c="0.5", lw=0.5)
    c_ax.set_yticks(y); c_ax.set_yticklabels(labs); c_ax.set_ylim(3.6, -0.6)
    c_ax.set_xlim(-0.3, 0.3)
    c_ax.set_xlabel(r"M30 $-$ NBA ($\Delta\log\tau$)")
    c_ax.set_title(f"shaded: margin $\\pm${marg:g}", fontsize=PT, pad=3)
    c_ax.text(0.97, 0.03, "filled: CI outside", transform=c_ax.transAxes, fontsize=PT, ha="right", va="bottom")
    panel_label(c_ax, "c")
    save(fig, out, "fig4_decomposition_and_test")
    provenance(prov, "fig4_decomposition_and_test", results,
               ["results_main", "board_summary", "design_test", "replicates"], "figures/code/make_figures.py:fig4",
               "removal; a: median and IQR over conclusions (and boards) of log z, half log N_eff, log tau_first; "
               "b: board mean log tau_first; c: pre-registered contrast and three sensitivity analyses")


# ---------------------------------------------------------------- Fig 6
def fig6(results, out, prov):
    p = table(results, "paired")
    p = p[p.perturbation == "removal"]
    style.apply(W, PT)
    fig, ax = plt.subplots(1, 2, figsize=(W, 2.5), layout="constrained", gridspec_kw={"width_ratios": [1.3, 1]}, sharey=True)
    terms = [("delta_log_k", r"$\Delta\log k$"), ("delta_log_z", r"$\Delta\log z$"),
             ("delta_half_log_neff", r"$\Delta\frac{1}{2}\log N_{\mathrm{eff}}$"), ("delta_log_tau", r"$\Delta\log\tau$")]
    a = ax[0]
    aj = p[p.dataset == "Arena55k-judges"]
    # only conclusions where the judge orders the human pair as the human does (as paired_summary.csv)
    aj = aj[aj.judge_orders_pair_as_human.astype(bool)]
    rng = np.random.default_rng(0)
    for i, (c_, lab) in enumerate(terms):
        per = aj.groupby("judge_or_pair")[c_].mean()
        a.scatter(i + rng.uniform(-0.22, 0.22, len(per)), per, s=9, c=D["arena_judge"][1], marker="s",
                  edgecolor="k", linewidth=0.25, alpha=0.85, zorder=3)
        q = per.quantile([0.25, 0.5, 0.75]).values
        a.plot([i - 0.32, i + 0.32], [q[1]] * 2, c="k", lw=1.3, zorder=4)
        a.plot([i + 0.34] * 2, [q[0], q[2]], c="k", lw=0.8)
    a.axhline(0, c="0.5", lw=0.5, zorder=0)
    a.set_xticks(range(4)); a.set_xticklabels([t[1] for t in terms])
    a.set_ylabel("judge $-$ human")
    a.set_title("Arena-55k: 17 LLM judges", fontsize=PT, pad=3)
    b = ax[1]
    mt = p[p.dataset == "MT-Bench"]
    for i, (c_, lab) in enumerate(terms):
        s = mt.sort_values("conclusion_r")
        xs = i + np.linspace(-0.25, 0.25, len(s))
        b.errorbar(xs, s[c_], yerr=[s[c_] - s[c_ + "_lo"], s[c_ + "_hi"] - s[c_]], fmt="^", ms=3.5,
                   c=D["mtb_gpt4"][1], mec="k", mew=0.25, elinewidth=0.6, capsize=0, zorder=3)
    b.axhline(0, c="0.5", lw=0.5, zorder=0)
    b.set_xticks(range(4)); b.set_xticklabels([t[1] for t in terms])
    b.set_title("MT-Bench: GPT-4, 5 pairs", fontsize=PT, pad=3)
    panel_label(a, "a"); panel_label(b, "b")
    save(fig, out, "fig6_paired_contrasts")
    provenance(prov, "fig6_paired_contrasts", results, ["paired"], "figures/code/make_figures.py:fig6",
               "removal; first-order budgets, IJ-based z; a: one dot per judge = mean over the F2 conclusions r=1..10 (terms add exactly) "
               "where the judge orders the human pair as the human does (2-5 of 10 left out per judge, paired_disagreements.csv); "
               "bar: median, line: IQR across judges; b: one marker per conclusion with the paired vote-level bootstrap CI")


# ---------------------------------------------------------------- Fig 7 (appendix)
def fig7(results, out, prov):
    b = table(results, "bootstrap_sd")
    b = b[b.kind == "main"] if "kind" in b else b
    ag = table(results, "aggregators")
    ad = table(results, "additions")
    rm = table(results, "results_main")
    m = main_rows(rm)
    style.apply(W, PT)
    fig, ax = plt.subplots(2, 2, figsize=(W, 4.7), layout="constrained")
    a = ax[0, 0]
    for ds, key in [("Arena55k", "arena55k"), ("MT-Bench", "mtb_human"), ("Arena-judge", "arena_judge")]:
        s = b[b.dataset == ds]
        if len(s) == 0:
            continue
        c, mk = col(key)
        a.scatter(s.sd_arena_style, s.sd_cluster_bootstrap, c=c, marker=mk, s=10, edgecolor="k", linewidth=0.25,
                  label=f"{D[key][0]}: {s.cluster_unit.iloc[0]}")
    lim = [0.01, 0.6]
    a.plot(lim, lim, c="0.4", lw=0.7, ls="--")
    a.set_xscale("log"); a.set_yscale("log"); a.set_aspect("equal"); a.set_ylim(0.01, 2.0)
    a.set_xlabel("SD of gap, resampling votes"); a.set_ylabel("SD of gap, resampling clusters")
    a.legend(frameon=False, fontsize=PT, loc="upper left", handletextpad=0.1, borderaxespad=0.1)
    # additions against removals, same conclusion
    c_ax = ax[0, 1]
    keymap = {("Arena55k", "human"): "arena55k", ("MT-Bench", "human"): "mtb_human", ("MT-Bench", "gpt4_all"): "mtb_gpt4",
              ("ArenaM30", "M30"): "arena_m30", ("NBA", "season"): "nba"}
    for (ds, var), key in keymap.items():
        s = ad[(ad.dataset == ds) & (ad.variant == var)]
        c, mk = col(key)
        big = key in ("arena55k", "mtb_human", "mtb_gpt4")
        c_ax.scatter(s.k_rem, s.k_add, c=c, marker=mk, s=14 if big else 3, alpha=1 if big else 0.4,
                     edgecolor="k" if big else "none", linewidth=0.25, zorder=3 if big else 1,
                     rasterized=not big)
    lim2 = [0.8, 700]
    c_ax.plot(lim2, lim2, c="0.4", lw=0.7, ls="--")
    c_ax.set_xscale("log"); c_ax.set_yscale("log"); c_ax.set_aspect("equal")
    c_ax.set_xlabel("$k^{*}$, votes removed"); c_ax.set_ylabel("$k^{*}$, votes added")
    # aggregators: k* (removal) by rank under BT, Davidson, win rate
    for a2, ds, key, tag in [(ax[1, 0], "Arena55k", "arena55k", "Arena-55k"), (ax[1, 1], "MT-Bench", "mtb_human", "MT-Bench (expert human)")]:
        c, _ = col(key)
        bt = m[m.key == key].sort_values("r")
        a2.plot(bt.r, bt.kstar_refit, c="k", lw=1.0, marker="o", ms=3, label="Bradley-Terry")
        for agg, ls, mk, lab in [("davidson", "--", "s", "Davidson"), ("winrate", ":", "^", "win rate")]:
            s = ag[(ag.dataset == ds) & (ag.aggregator == agg)].sort_values("r")
            a2.plot(s.r, s.k_s2_rem, c=c, ls=ls, lw=1.1)
            same = s.same_pair_as_bt.astype(bool)
            a2.scatter(s.r[same], s.k_s2_rem[same], c=c, marker=mk, s=12, edgecolor="k", linewidth=0.3, zorder=3, label=lab)
            a2.scatter(s.r[~same], s.k_s2_rem[~same], c="w", marker=mk, s=12, edgecolor=c, linewidth=0.8, zorder=3)
        a2.set_yscale("log"); a2.set_xticks(sorted(bt.r))
        a2.set_xlabel("rank $r$ of the better model (own ranking)"); a2.set_ylabel("$k^{*}$, votes removed")
        a2.set_title(tag, fontsize=PT, pad=3)
    for x, l in zip(ax.ravel(), "abcd"):
        panel_label(x, l)
    h, lab = ax[1, 1].get_legend_handles_labels()
    fig.legend(h, lab, loc="outside lower center", ncol=3, frameon=False, handletextpad=0.3, columnspacing=1.2,
               title="c, d: open marker = the pair differs from the Bradley-Terry pair of that rank", title_fontsize=PT)
    save(fig, out, "fig7_bootstrap_sd")
    provenance(prov, "fig7_bootstrap_sd", results, ["bootstrap_sd", "aggregators", "additions", "results_main"],
               "figures/code/make_figures.py:fig7",
               "a: main boards, F2 conclusions, 300 resamples each; b: additions (offline, logged pairs) against removal budget of the same "
               "conclusion, Arena-55k, MT-Bench, and 140 Arena-chunk and 360 NBA-season conclusions as small dots; c, d: removal budget "
               "(greedy witness) of the aggregator's own rank-r pair; open marker: the pair differs from the Bradley-Terry pair of that rank")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--prov", default="provenance")
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    for n, f in [("2", fig1), ("1", fig2), ("3", fig3), ("4", fig4), ("5", fig6), ("6", fig7)]:  # paper number, function
        if not a.only or n in a.only:
            f(a.results, a.out, a.prov)
