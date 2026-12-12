"""Figures, tables and summary numbers of the paper from results/*.csv.

python scripts/analyze.py [--results ../results] [--paper ../paper] [sections: e1 e3 e4 e5 e6]
Writes paper/figs/*.pdf, paper/tables/*.tex and results/summary.json (every number quoted in the text).
"""
import argparse, json, os, sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import spearmanr

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

RULES = ["mean", "zmean", "median", "min", "borda", "plurality", "copeland"]
NAME = {"mean": "Mean", "zmean": "z-mean", "median": "Median", "min": "Min", "borda": "Borda", "plurality": "Plurality", "copeland": "Copeland"}
COL = {"mean": "#0072B2", "zmean": "#56B4E9", "median": "#009E73", "min": "#D55E00", "borda": "#E69F00", "plurality": "#CC79A7", "copeland": "#000000"}
MRK = {"mean": "o", "zmean": "s", "median": "^", "min": "v", "borda": "D", "plurality": "P", "copeland": "X"}
BOARDS = {"helm": "HELM-MMLU (n=57)", "oll39": "OLL-39 (n=39)", "oll6": "OLL-6 (n=6)"}
SUM = {}


def write_tab(paper, name, spec, head, body):
    """Write a complete tabular (header + body) so that LaTeX can \\input it outside a tabular."""
    body = [l for l in body if l]
    open(os.path.join(paper, "tables", name), "w").write(
        "\\begin{tabular}{" + spec + "}\n\\toprule\n" + head + "\n\\midrule\n" + "\n".join(body) + "\n\\bottomrule\n\\end{tabular}\n")

plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
                     "axes.grid": True, "grid.linewidth": 0.3, "grid.color": "#d0d0d0", "legend.frameon": False,
                     "pdf.fonttype": 42, "figure.dpi": 150})
rng = np.random.default_rng(0)


def rd(res, name):
    p = os.path.join(res, name)
    return pd.read_csv(p) if os.path.exists(p) else None


def boot_ci(x, stat=np.median, B=2000):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    if len(x) == 0:
        return (np.nan, np.nan)
    bs = [stat(rng.choice(x, len(x))) for _ in range(B)]
    return tuple(np.percentile(bs, [2.5, 97.5]))


def fmt(v, d=1):
    return "--" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v:.{d}f}"


def savefig(fig, paper, name):
    fig.savefig(os.path.join(paper, "figs", name), bbox_inches="tight")
    plt.close(fig)


def legend_rules(fig, ax, ncol=7):
    h = [plt.Line2D([], [], color=COL[r], marker=MRK[r], ms=4, lw=1, label=NAME[r]) for r in RULES]
    fig.legend(handles=h, loc="lower center", ncol=ncol, bbox_to_anchor=(0.5, -0.06), columnspacing=1.0, handletextpad=0.3)


def e1_frame(res, board, delta=1, suffix=""):
    d = rd(res, f"e1_{board}{suffix}_d{delta}.csv")
    if d is None:
        return None
    d["Kf"] = d["K"] / d["n"]
    d["deficit"] = np.nan
    return d


# ------------------------------------------------------------------------------------------ E1 / E2
def sec_e1(res, paper):
    frames = {b: e1_frame(res, b) for b in BOARDS}
    frames = {b: d for b, d in frames.items() if d is not None}
    # --- Table: requirement per rule, near-leaders (rank 2-10) and all targets, CI over targets
    lines = []
    for b, d in frames.items():
        n = int(d["n"].iloc[0]); nt = d["ref_rank"].nunique()
        lines.append(r"\midrule" if lines else "")
        lines.append(rf"\multicolumn{{8}}{{l}}{{\textit{{{BOARDS[b]}, {nt} targets (ranks 2--{nt + 1})}}}}\\")
        for r in RULES:
            x = d[d.rule == r]
            near = x[x.ref_rank <= 10]
            cn = boot_ci(near.Kf, B=1000); ca = boot_ci(x.Kf, B=1000)
            lines.append(" & ".join([NAME[r],
                                     fmt(near.K.median(), 0), f"{100 * near.Kf.median():.0f} [{100 * cn[0]:.0f}, {100 * cn[1]:.0f}]", fmt(near.V.median(), 1),
                                     fmt(x.K.median(), 0), f"{100 * x.Kf.median():.0f} [{100 * ca[0]:.0f}, {100 * ca[1]:.0f}]", fmt(x.V.median(), 0),
                                     f"{int(x.breadth_feasible.sum())}/{len(x)}"]) + r" \\")
            SUM.setdefault("e1", {}).setdefault(b, {})[r] = dict(
                near_K=float(near.K.median()), near_Kf=float(near.Kf.median()), near_Kf_ci=[float(cn[0]), float(cn[1])], near_V=float(near.V.median()),
                all_K=float(x.K.median()), all_Kf=float(x.Kf.median()), all_Kf_ci=[float(ca[0]), float(ca[1])], all_V=float(x.V.median()),
                all_K_mean=float(x.K.mean()), all_V_mean=float(x.V.mean()), feasible=int(x.breadth_feasible.sum()), n_targets=int(len(x)))
    write_tab(paper, "e1.tex", "l ccc ccc c", r"""& \multicolumn{3}{c}{near-leaders (9 targets)} & \multicolumn{3}{c}{all targets} & \\
\cmidrule(lr){2-4}\cmidrule(lr){5-7}
rule & $\Kstar$ & $\Kstar/n$ (\%) & $\Vstar$ & $\Kstar$ & $\Kstar/n$ (\%) & $\Vstar$ & reachable\\""", lines)

    # --- exactness checks of the closed forms against the solver output
    chk = {}
    for b, d in frames.items():
        m = d[d.rule == "mean"]
        dev = (m.V - m.n * (m.threshold - m.own).clip(lower=0)).abs().max()
        pl = d[d.rule == "plurality"]
        lb = np.ceil((pl.threshold - pl.own).clip(lower=0) / 2 - 1e-9)
        med = d[d.rule == "median"]
        chk[b] = dict(mean_volume_identity_max_abs_dev=float(dev),
                      plurality_lb_violations=int((pl.K < lb - 1e-9).sum()),
                      plurality_lb_tight=int((pl.K == lb).sum()), plurality_n=int(len(pl)),
                      median_K_le_bound=int((med.K <= med.n - (med.n + 1) // 2 + 1).all()),
                      median_frac_at_least_half=float((med.K >= med.n / 2).mean()),
                      frac_median_cheaper_than_mean_breadth=float((med.K.values < m.K.values).mean()),
                      frac_mean_cheapest_breadth=float((m.K.values <= d.pivot_table(index="target", columns="rule", values="K").loc[m.target].min(axis=1).values).mean()))
    # closed form for the mean's breadth (Prop. 1(i)): smallest k whose k largest headrooms cover the deficit n*(threshold-own)
    from lbinvest.common import get_board
    from lbinvest.solve import ceilings as ceil_
    for b, d in frames.items():
        bd = get_board(b)
        idx = {m: i for i, m in enumerate(bd.models)}
        m = d[d.rule == "mean"]
        bad = 0
        for _, row in m.iterrows():
            i = idx[row.target]
            h = np.sort(np.maximum(ceil_(bd.S, i, float(row.delta)) - bd.S[i], 0))[::-1]
            D = row.n * max(row.threshold - row.own, 0.0)
            k = 0 if D <= 1e-9 else int(np.searchsorted(np.cumsum(h), D - 1e-9) + 1)
            bad += int(k != row.K)
        chk[b]["mean_K_closed_form_mismatch"] = bad
    SUM["checks"] = chk

    # --- cheapest rule counts (breadth, volume) per board
    ch = {}
    for b, d in frames.items():
        for obj in ("K", "V"):
            pv = d.pivot_table(index=["target"], columns="rule", values=obj)[RULES]
            win = pv.idxmin(axis=1)
            near = d[d.ref_rank <= 10].target.unique()
            ch.setdefault(b, {})[obj] = dict(all=win.value_counts().to_dict(), near=win.loc[near].value_counts().to_dict(),
                                             rank_corr_with_mean=float(spearmanr(pv["mean"], pv["median"])[0]))
    SUM["cheapest"] = ch

    # --- does the breadth ordering of rules agree with the volume ordering? (near-leaders, medians)
    from scipy.stats import kendalltau
    od = {}
    for b, d in frames.items():
        near = d[d.ref_rank <= 10]
        kb = near.groupby("rule").Kf.median()[RULES]
        vv = (near.assign(Vn=near.V / near.n).groupby("rule").Vn.median())[RULES]
        pairs = [(a, c) for i, a in enumerate(RULES) for c in RULES[i + 1:] if (kb[a] - kb[c]) * (vv[a] - vv[c]) < 0]
        od[b] = dict(tau=float(kendalltau(kb.values, vv.values)[0]), breadth_order=list(kb.sort_values().index), volume_order=list(vv.sort_values().index),
                     reversed_pairs=[f"{a}/{c}" for a, c in pairs], n_pairs=21)
    SUM["order"] = od
    ol = []
    for b, o in od.items():
        ol.append(rf"{BOARDS[b]} & breadth & " + r" $<$ ".join(NAME[r] for r in o["breadth_order"]) + r" \\")
        ol.append(r" & volume & " + r" $<$ ".join(NAME[r] for r in o["volume_order"]) + rf" \\ \multicolumn{{3}}{{r}}{{\small Kendall $\tau={o['tau']:.2f}$; reversed pairs: {', '.join(x.replace('/', ' / ') for x in o['reversed_pairs'])}}}\\")
    write_tab(paper, "order.tex", "llp{9.3cm}", r"""board & measure & order (cheapest first)\\""", ol)

    # --- Fig 2 / E2: requirement versus reference rank
    bins = [(2, 2), (3, 3), (4, 5), (6, 10), (11, 20), (21, 50), (51, 10**9)]
    fig, axs = plt.subplots(2, len(frames), figsize=(6.6, 3.9), sharey="row", squeeze=False)
    for j, (b, d) in enumerate(frames.items()):
        for r in RULES:
            x = d[d.rule == r]
            xs, ky, vy = [], [], []
            for i, (lo, hi) in enumerate(bins):
                s = x[(x.ref_rank >= lo) & (x.ref_rank <= hi)]
                if len(s):
                    xs.append(i); ky.append(100 * s.Kf.median()); vy.append(s.V.median() / s.n.iloc[0])
            axs[0, j].plot(xs, ky, color=COL[r], marker=MRK[r], ms=3.2, lw=1)
            axs[1, j].plot(xs, np.maximum(vy, 1e-3), color=COL[r], marker=MRK[r], ms=3.2, lw=1)
        axs[0, j].set_title(BOARDS[b], fontsize=8)
        axs[1, j].set_yscale("log")
        for row in range(2):
            axs[row, j].set_xticks(range(len(bins)))
            axs[row, j].set_xticklabels(["2", "3", "4-5", "6-10", "11-20", "21-50", "51+"] if row == 1 else [], fontsize=6.5)
        axs[1, j].set_xlabel("target's rank under the mean")
    axs[0, 0].set_ylabel("breadth $K^*/n$ (%)")
    axs[1, 0].set_ylabel("volume $V^*/n$ (points per task)")
    legend_rules(fig, axs[1, 0])
    fig.tight_layout()
    savefig(fig, paper, "fig_e2_rank.pdf")

    # --- targets' profile (specialist vs generalist) controlling for the deficit (partial Spearman)
    from lbinvest.common import get_board, target_order
    prof = {}
    for b, d in frames.items():
        bd = get_board(b)
        pr = (np.argsort(np.argsort(-bd.S, axis=0), axis=0) + 1) / bd.M  # per-task rank percentile (low = good)
        sp = pr.std(axis=1)
        idx = {m: i for i, m in enumerate(bd.models)}
        for r in RULES:
            x = d[d.rule == r].copy()
            x["profile"] = [sp[idx[t]] for t in x.target]
            x["gap"] = x.threshold - x.own if r in ("mean", "zmean", "median", "min") else np.nan
            ref = pd.Series(bd.S.mean(axis=1))
            lead = ref.max()
            x["deficit"] = [lead - bd.S[idx[t]].mean() for t in x.target]
            ok = x.dropna(subset=["Kf", "deficit", "profile"])
            if len(ok) < 8:
                continue
            ra = lambda v: pd.Series(v).rank().values
            def resid(y, z):
                A = np.c_[np.ones(len(z)), z]
                return y - A @ np.linalg.lstsq(A, y, rcond=None)[0]
            rk, rp, rdf = ra(ok.Kf), ra(ok.profile), ra(ok.deficit)
            pc = np.corrcoef(resid(rk, rdf), resid(rp, rdf))[0, 1]
            prof.setdefault(b, {})[r] = dict(spearman_K_deficit=float(spearmanr(ok.Kf, ok.deficit)[0]), partial_K_profile_given_deficit=float(pc), n=int(len(ok)))
    SUM["profile"] = prof
    pl = []
    for r in RULES:
        pl.append(" & ".join([NAME[r]] + [f"{prof[b][r]['partial_K_profile_given_deficit']:+.2f} ({prof[b][r]['spearman_K_deficit']:.2f})" for b in frames if r in prof.get(b, {})]) + r" \\")
    write_tab(paper, "profile.tex", "lccc", r"""rule & HELM-MMLU & OLL-39 & OLL-6\\""", pl)


# ------------------------------------------------------------------------------------------ E3 (scaling, task bootstrap) and Fig 1
def e3_frame(res, b):
    d = rd(res, f"e3_{b}.csv")
    if d is not None:
        d["Kf"] = d.K / d.n
        d["Vn"] = d.V / d.n
    return d


def sec_e3(res, paper):
    boards = [b for b in BOARDS if rd(res, f"e3_{b}.csv") is not None]
    # --- Fig 1: headline, near-leaders (ranks 2-10): point = full board, whiskers = 95% task-bootstrap percentile interval
    fig, axs = plt.subplots(2, len(boards), figsize=(6.6, 3.8), squeeze=False)
    for j, b in enumerate(boards):
        e1 = e1_frame(res, b)
        e3 = e3_frame(res, b)
        bt = e3[e3.kind == "boot"]
        for i, r in enumerate(RULES):
            near = e1[(e1.rule == r) & (e1.ref_rank <= 10)]
            per = bt[bt.rule == r].groupby("draw").agg(Kf=("Kf", "median"), Vn=("Vn", "median"))
            lo, hi = np.percentile(per.Kf, [2.5, 97.5]) * 100, None
            for row, (val, col) in enumerate([(100 * near.Kf.median(), "Kf"), (max(near.V.median() / near.n.iloc[0], 1e-3), "Vn")]):
                q = per[col] * (100 if col == "Kf" else 1)
                l, h = np.percentile(q, [2.5, 97.5])
                axs[row, j].errorbar([i], [val], yerr=[[max(val - l, 0)], [max(h - val, 0)]], color=COL[r], marker=MRK[r], ms=4.5, lw=1, capsize=2)
                SUM.setdefault("fig1", {}).setdefault(b, {}).setdefault(r, {})[col] = dict(point=float(val), lo=float(l), hi=float(h))
        axs[0, j].set_title(BOARDS[b], fontsize=8)
        axs[1, j].set_yscale("log")
        for row in range(2):
            axs[row, j].set_xticks(range(len(RULES)))
            axs[row, j].set_xticklabels([NAME[r] for r in RULES] if row == 1 else [], rotation=60, ha="right", fontsize=6.5)
            axs[row, j].set_xlim(-0.6, len(RULES) - 0.4)
    axs[0, 0].set_ylabel("breadth $K^*/n$ (%)")
    axs[1, 0].set_ylabel("volume $V^*/n$ (points/task)")
    fig.tight_layout()
    savefig(fig, paper, "fig_headline.pdf")

    # --- Fig 3: scaling with the number of tasks
    fig, axs = plt.subplots(2, len(boards), figsize=(6.6, 3.8), sharex="col", squeeze=False)
    sc = {}
    for j, b in enumerate(boards):
        d = e3_frame(res, b)
        d = d[d.kind == "sub"]
        per = d.groupby(["rule", "n", "draw"]).agg(Kf=("Kf", "median"), Vn=("Vn", "median"), K=("K", "median")).reset_index()
        for r in RULES:
            g = per[per.rule == r].groupby("n").agg(Kf=("Kf", "mean"), Kfs=("Kf", "std"), Vn=("Vn", "mean"), Vns=("Vn", "std"), K=("K", "mean")).reset_index()
            axs[0, j].errorbar(g.n, 100 * g.Kf, yerr=100 * g.Kfs.fillna(0), color=COL[r], marker=MRK[r], ms=3.2, lw=1, capsize=1.5, elinewidth=0.6)
            axs[1, j].plot(g.n, np.maximum(g.Vn, 1e-3), color=COL[r], marker=MRK[r], ms=3.2, lw=1)
            sc.setdefault(b, {})[r] = {int(n): dict(Kf=float(k), K=float(kk), Vn=float(v)) for n, k, kk, v in zip(g.n, g.Kf, g.K, g.Vn)}
        axs[0, j].set_title(BOARDS[b].split(" (")[0], fontsize=8)
        axs[1, j].set_yscale("log"); axs[1, j].set_xlabel("number of tasks $n$ (random subsets)")
    axs[0, 0].set_ylabel("breadth $K^*/n$ (%)")
    axs[1, 0].set_ylabel("volume $V^*/n$ (points/task)")
    legend_rules(fig, axs[1, 0])
    fig.tight_layout()
    savefig(fig, paper, "fig_e3_scaling.pdf")
    SUM["e3_scaling"] = sc


# ------------------------------------------------------------------------------------------ E4 (cost curves)
def sec_e4(res, paper):
    boards = [b for b in BOARDS if rd(res, f"e4_{b}.csv") is not None]
    fig, axs = plt.subplots(2, len(boards), figsize=(6.6, 3.8), squeeze=False)
    out = {}
    for j, b in enumerate(boards):
        d = rd(res, f"e4_{b}.csv")
        base = d[d.rule == "mean"].set_index(["target", "p", "lam"]).cost
        d = d.join(base.rename("cost_mean"), on=["target", "p", "lam"])
        d["ratio"] = d.cost / d.cost_mean
        med = d.groupby(["rule", "p", "lam"]).agg(cost=("cost", "median"), ratio=("ratio", "median"), K=("K", "median"), V=("V", "median")).reset_index()
        cheapest = {}
        for (p, lam), g in med.groupby(["p", "lam"]):
            gg = g.sort_values("cost")
            cheapest[f"p={p:g},lam={lam:g}"] = dict(rule=gg.rule.iloc[0], cost=float(gg.cost.iloc[0]), runner_up=gg.rule.iloc[1], runner_cost=float(gg.cost.iloc[1]),
                                                     mean_cost=float(g[g.rule == "mean"].cost.iloc[0]))
        out[b] = cheapest
        for r in RULES:
            if r == "mean":
                continue
            g1 = med[(med.rule == r) & (med.lam == 0)].sort_values("p")
            g2 = med[(med.rule == r) & (med.p == 1)].sort_values("lam")
            axs[0, j].plot(g1.p, g1.ratio, color=COL[r], marker=MRK[r], ms=3.2, lw=1)
            axs[1, j].plot(g2.lam, g2.ratio, color=COL[r], marker=MRK[r], ms=3.2, lw=1)
        for row in range(2):
            axs[row, j].axhline(1.0, color=COL["mean"], lw=1.2, ls="--")
            axs[row, j].set_yscale("log")
        axs[0, j].set_title(BOARDS[b].split(" (")[0], fontsize=8)
        axs[0, j].set_xlabel("cost exponent $p$ ($\\lambda=0$)")
        axs[1, j].set_xlabel("set-up cost $\\lambda$ per task ($p=1$)")
    axs[0, 0].set_ylabel("cost / cost under the mean")
    axs[1, 0].set_ylabel("cost / cost under the mean")
    legend_rules(fig, axs[1, 0])
    fig.tight_layout()
    savefig(fig, paper, "fig_e4_cost.pdf")
    SUM["e4"] = out


# ------------------------------------------------------------------------------------------ E5 (robustness: ceilings, normalisation, competitors, noise)
VARIANTS = {
    "helm": [("delta=0", "e1_helm_d0.csv"), ("delta=1 (default)", "e1_helm_d1.csv"), ("delta=5", "e1_helm_d5.csv"), ("no rival-based ceiling (100)", "e1_helm_d100.csv")],
    "oll6": [("normalised, delta=1 (default)", "e1_oll6_d1.csv"), ("raw accuracy", "e1_oll6_raw_d1.csv"), ("delta=100", "e1_oll6_d100.csv"),
             ("top-20 models", "e1_oll6_top20_d1.csv"), ("top-50 models", "e1_oll6_top50_d1.csv"), ("top-1000 models", "e1_oll6_top1000_d1.csv")],
}


def sec_e5(res, paper):
    from scipy.stats import kendalltau
    lines, rob = [], {}
    for b, vs in VARIANTS.items():
        dflt = rd(res, [f for lab, f in vs if "default" in lab][0])
        dflt = dflt[dflt.ref_rank <= 10]
        base = dflt.assign(Kf=dflt.K / dflt.n).groupby("rule").Kf.median()[RULES] * 100
        lines.append(r"\midrule" if lines else "")
        lines.append(rf"\multicolumn{{9}}{{l}}{{\textit{{{BOARDS[b]}}}}}\\")
        for lab, f in vs:
            d = rd(res, f)
            if d is None:
                continue
            d = d[d.ref_rank <= 10]
            d["Kf"] = d.K / d.n
            med = d.groupby("rule").Kf.median()[RULES] * 100
            tau = kendalltau(base.values, med.values)[0]
            lines.append(" & ".join([lab] + [f"{v:.0f}" for v in med.values] + [f"{tau:.2f}"]) + r" \\")
            rob.setdefault(b, {})[lab] = dict(Kf_pct={r: float(med[r]) for r in RULES}, tau_vs_default=float(tau),
                                             V_med={r: float(d[d.rule == r].V.median()) for r in RULES})
    write_tab(paper, "e5_robust.tex", "l ccccccc c", "variant & Mean & z-mean & Median & Min & Borda & Plur. & Copeland & $\\tau$\\\\", lines)
    SUM["e5_robust"] = rob

    # --- score noise
    from lbinvest.common import get_board, target_order
    nz, tl = {}, []
    for b in BOARDS:
        d = rd(res, f"e5_noise_{b}.csv")
        if d is None:
            continue
        d["Kf"] = d.K / d.n
        bd = get_board(b)
        p = np.clip(bd.S / 100.0, 0, 1)
        se = 100.0 * np.sqrt(p * (1 - p) / bd.n_items[None, :])
        order = target_order(bd.S)
        lead = order[0]
        zs = []
        for r in range(1, 10):
            m = order[r]
            diff = bd.S[lead].mean() - bd.S[m].mean()
            sd = np.sqrt((se[lead] ** 2 + se[m] ** 2).sum()) / bd.n
            zs.append(diff / sd)
        nz[b] = dict(z_mean_gap_rank2_10=[float(z) for z in zs], n_indist=int(sum(z < 2 for z in zs)))
        base0 = d[d.draw == 0].groupby("rule").Kf.median()
        per = d[d.draw > 0].groupby(["rule", "draw"]).agg(Kf=("Kf", "median"), V=("V", "median")).reset_index()
        first = d[d.draw > 0].assign(f=lambda x: x.K == 0).groupby("rule").f.mean()
        row = {}
        for r in RULES:
            q = per[per.rule == r].Kf * 100
            l, h = np.percentile(q, [5, 95])
            row[r] = dict(base=float(100 * base0[r]), noisy_med=float(q.median()), lo=float(l), hi=float(h), already_first=float(first[r]),
                          V_noisy_med=float(per[per.rule == r].V.median()))
        nz[b]["rules"] = row
        # does the rule ordering survive the noise? Kendall tau between per-draw medians and unperturbed medians
        taus = []
        for dd in sorted(per.draw.unique()):
            x = per[per.draw == dd].set_index("rule").Kf[RULES].values
            taus.append(kendalltau(base0[RULES].values, x)[0])
        nz[b]["tau_median"] = float(np.nanmedian(taus)); nz[b]["tau_min"] = float(np.nanmin(taus))
        tl.append(" & ".join([BOARDS[b].split(" (")[0]] + [f"{row[r]['base']:.0f} / {row[r]['noisy_med']:.0f} [{row[r]['lo']:.0f}, {row[r]['hi']:.0f}]" for r in RULES]) + r" \\")
    write_tab(paper, "e5_noise.tex", "l ccccccc", "board & Mean & z-mean & Median & Min & Borda & Plur. & Copeland\\\\", tl)
    SUM["e5_noise"] = nz


# ------------------------------------------------------------------------------------------ E6 (heuristics)
def sec_e6(res, paper):
    out, lines = {}, []
    for b in BOARDS:
        h = rd(res, f"e6_{b}_d1.csv")
        e = e1_frame(res, b)
        if h is None or e is None:
            continue
        m = h.merge(e[["target", "rule", "K", "V"]], on=["target", "rule"], suffixes=("", "_opt"))
        m = m[m.ref_rank <= 10]
        m["rv"] = m.V / m.V_opt.clip(lower=1e-3)
        m["rk"] = m.K / m.K_opt.clip(lower=1)
        out[b] = {}
        lines.append(r"\midrule" if lines else "")
        lines.append(rf"\multicolumn{{7}}{{l}}{{\textit{{{BOARDS[b]}}}}}\\")
        for r in RULES:
            x = m[m.rule == r]
            cells = [NAME[r]]
            for hn in ("equal", "greedy", "random"):
                y = x[x.heur == hn]
                cells += [f"{y.rk.median():.1f}", f"{y.rv.median():.1f}"]
                out[b].setdefault(r, {})[hn] = dict(K_ratio=float(y.rk.median()), V_ratio=float(y.rv.median()), K_med=float(y.K.median()), V_med=float(y.V.median()), feasible=float(y.feasible.mean()))
            lines.append(" & ".join(cells) + r" \\")
    write_tab(paper, "e6.tex", "l cc cc cc", r"""& \multicolumn{2}{c}{equal} & \multicolumn{2}{c}{greedy} & \multicolumn{2}{c}{random}\\
\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}
rule & $K$ & $V$ & $K$ & $V$ & $K$ & $V$\\""", lines)
    SUM["e6"] = out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sections", nargs="*", default=["e1"])
    ap.add_argument("--results", default=os.path.join(os.path.dirname(__file__), "..", "..", "results"))
    ap.add_argument("--paper", default=os.path.join(os.path.dirname(__file__), "..", "..", "paper"))
    a = ap.parse_args()
    os.makedirs(os.path.join(a.paper, "figs"), exist_ok=True); os.makedirs(os.path.join(a.paper, "tables"), exist_ok=True)
    sp = os.path.join(a.results, "summary.json")
    if os.path.exists(sp):
        SUM.update(json.load(open(sp)))
    for s in a.sections:
        globals()["sec_" + s](a.results, a.paper)
    json.dump(SUM, open(sp, "w"), indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
