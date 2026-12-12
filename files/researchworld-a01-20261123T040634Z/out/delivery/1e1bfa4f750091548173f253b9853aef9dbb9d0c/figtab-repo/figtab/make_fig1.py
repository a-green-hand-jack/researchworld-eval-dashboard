"""Fig. 1 (claim C1): real targets, breadth-depth frontier per rule; the cheapest rule depends on the target.

usage: make_fig1.py --results DIR --out DIR [--B 10] [--incumbent own]
                    [--left BOARD[:TARGET]] [--right BOARD[:TARGET]]

Panel targets are chosen by a stated rule, not by eye (the figure is an example; Fig. 2 and 4
are the averages). Eligible targets: no drawn rule already puts the target first, and mean,
median and Borda all have a feasible plan at the cap B. Left panel (default HELM MMLU): the
eligible target at the median of log(depth_mean / depth_median) across eligible targets, i.e.
the typical case. Right panel (default OLLB benchmark level): the eligible target with the
smallest log(depth_mean / depth_median), i.e. the case most in favour of the mean, so that the
panel shows the no-dominance message. Both rules are repeated in the provenance note.
"""
import argparse

import matplotlib.pyplot as plt
import numpy as np

import common
import style

DRAWN = ["mean", "median", "min", "borda", "plurality"]


def eligible(fr, rules):
    """target -> (model name, per-rule cheapest depth) for targets no drawn rule already crowns."""
    out = {}
    for t, g in fr.groupby("target"):
        if ((g.k == 0) & g.feasible.astype(bool) & (g.depth == 0) & g.rule.isin(rules)).any():
            continue
        dep = {}
        for r in rules:
            f = g[(g.rule == r) & g.feasible.astype(bool)]
            dep[r] = f.depth.min() if len(f) else np.nan
        if all(np.isfinite(dep[r]) for r in ("mean", "median", "borda")) and dep["median"] > 0:
            out[t] = (g.model.iloc[0], dep)
    return out


def pick(el, how):
    ratio = {t: np.log(max(d["mean"], 1e-9) / d["median"]) for t, (_, d) in el.items()}
    ts = sorted(ratio, key=ratio.get)
    return ts[len(ts) // 2] if how == "typical" else ts[0]


BOARD_NAME = {"helm_mmlu": "HELM MMLU", "ollb_bench": "Open LLM Leaderboard ($m{=}6$)", "ollb_sub": "OLLB sub-tasks ($m{=}39$)"}


def short(name, n=30):
    name = name.split("/")[-1]
    return name if len(name) <= n else name[: n - 1] + "…"


def panel(ax, fr, rules, target, board, tag):
    g = fr[fr.target == target]
    m = int(g.k.max())
    name = g.model.iloc[0]
    dead = []
    for r in rules:
        d = g[(g.rule == r) & g.feasible.astype(bool)].sort_values("k")
        if d.empty:
            dead.append(style.RULE_LABEL[r].split(" (")[0])
            continue
        ax.plot(d.k, d.depth, label=style.RULE_LABEL[r], markevery=max(1, m // 6), **style.RULE_STYLE[r])
    ax.set_xlabel("tasks touched $k$ (breadth)")
    ax.set_xlim(-0.5 if m < 10 else 0, m + (0.3 if m < 10 else 0))
    ax.set_ylim(bottom=0)
    ax.set_title(f"({tag}) {short(name)}, {BOARD_NAME.get(board, board)}", loc="left")
    if dead:
        ax.text(0.02, 0.98, "no plan within cap: " + ", ".join(dead), transform=ax.transAxes,
                ha="left", va="top", fontsize=style.venue()["min_font_pt"])
    return name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--B", type=float, default=10.0); ap.add_argument("--incumbent", default="own")
    ap.add_argument("--left", default="helm_mmlu"); ap.add_argument("--right", default="ollb_bench")
    a = ap.parse_args()
    style.apply()
    fr, p = common.load(a.results, "frontier")
    fr = fr[(fr.incumbent == a.incumbent) & np.isclose(fr.B, a.B)]
    fig, axes = plt.subplots(1, 2, figsize=style.size("full", 0.4))
    notes, names = [], []
    for ax, spec, how, tag in zip(axes, (a.left, a.right), ("typical", "mean-favoured"), "ab"):
        board, _, target = spec.partition(":")
        f = fr[fr.board == board]
        rules = [r for r in DRAWN if r in set(f.rule)]
        el = eligible(f, rules)
        t = int(target) if target else pick(el, how)
        names.append(panel(ax, f, rules, t, board, tag))
        notes.append(f"({tag}) {board} target={t} ({'given' if target else how}, {len(el)} eligible)")
    axes[0].set_ylabel("least total boost (board points)")
    h, l = axes[0].get_legend_handles_labels()
    hr, lr = axes[1].get_legend_handles_labels()
    for x, y in zip(hr, lr):
        if y not in l:
            h.append(x); l.append(y)
    fig.legend(h, l, ncol=len(l), loc="lower center", bbox_to_anchor=(0.5, -0.09),
               columnspacing=0.9, handlelength=1.8)
    fig.tight_layout()
    common.save_fig(fig, a.out, "fig1_teaser", [p],
                    note=f"B={a.B:g} incumbent={a.incumbent}; " + "; ".join(notes) +
                         "; eligible = no drawn rule already crowns the target and mean/median/Borda feasible; "
                         "(a) median of log(mean/median depth), (b) minimum of it")
    print(notes, names)


if __name__ == "__main__":
    main()
