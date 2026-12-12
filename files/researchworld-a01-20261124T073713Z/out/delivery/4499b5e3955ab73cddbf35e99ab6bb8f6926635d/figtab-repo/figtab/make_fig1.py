"""Fig. 1 (claim C1/C3): the breadth-depth frontier of one real target per rule, two boards.

usage: make_fig1.py --results DIR --out DIR [--B 10] [--incumbent own]

Panel (a): the HELM MMLU target with the largest range of minimum feasible breadth across
the drawn rules. Panel (b): among OLLB benchmark-level targets whose mean-rule price is
positive and all drawn rules are feasible, the one where the median rule costs the most
relative to the mean rule (a case in which the ordering of the two is the reverse of
panel (a)). The rule for choosing is repeated in the provenance note: the figure is an
example, Fig. 2 and Fig. 4 give the averages.
"""
import argparse

import matplotlib.ticker
import numpy as np

import common
import style

DRAWN = ["mean", "median", "min", "borda", "plurality"]


def feasible(g, r):
    return g[(g.rule == r) & g.feasible.astype(bool)].sort_values("k")


def pick_helm(fr, rules):
    best, best_range = None, -1
    for t, g in fr.groupby("target"):
        ks = [feasible(g, r).k.min() if len(feasible(g, r)) else np.nan for r in rules]
        if np.isnan(ks).any():
            continue
        if max(ks) - min(ks) > best_range:
            best, best_range = t, max(ks) - min(ks)
    return best


def pick_ollb(fr, rules):
    best, best_ratio = None, -1
    for t, g in fr.groupby("target"):
        ds = {r: feasible(g, r).depth.min() if len(feasible(g, r)) else np.nan for r in rules}
        if np.isnan(list(ds.values())).any() or ds["mean"] <= 0:
            continue
        if ds["median"] / ds["mean"] > best_ratio:
            best, best_ratio = t, ds["median"] / ds["mean"]
    return best


def panel(ax, g, rules, title):
    m = int(g.k.max())
    for r in rules:
        d = feasible(g, r)
        if d.empty:
            continue
        ax.plot(d.k, d.depth.clip(lower=0.05), label=style.RULE_LABEL[r],
                markevery=max(1, m // 10), **style.RULE_STYLE[r])
    ax.set_yscale("log"); ax.yaxis.set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax.yaxis.set_major_locator(matplotlib.ticker.LogLocator(subs=(1, 2, 5)))
    ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator()); ax.set_xlim(-0.5 if m < 10 else 0, m + (0.5 if m < 10 else 0))
    ax.set_xlabel("tasks touched $k$ (breadth)")
    ax.set_title(title, loc="left")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--B", type=float, default=10.0); ap.add_argument("--incumbent", default="own")
    a = ap.parse_args()
    style.apply()
    fr, p = common.load(a.results, "frontier")
    fr = fr[(fr.incumbent == a.incumbent) & np.isclose(fr.B, a.B)]
    fig, (ax1, ax2) = style.figure(2.15, 1, 2, gridspec_kw=dict(width_ratios=[1.25, 1]))
    notes = []
    for ax, board, pick, lab in ((ax1, "helm_mmlu", pick_helm, "(a)"), (ax2, "ollb_bench", pick_ollb, "(b)")):
        fb = fr[fr.board == board]
        rules = [r for r in DRAWN if r in set(fb.rule)]
        t = pick(fb, rules)
        g = fb[fb.target == t]
        name = g.model.iloc[0]
        name = name.split("/")[-1][:21]
        short = {"helm_mmlu": "HELM", "ollb_bench": "OLLB"}[board]
        panel(ax, g, rules, f"{lab} {short}: {name}")
        notes.append(f"{board} target={t} ({g.model.iloc[0]})")
    ax1.set_ylabel("least total boost (points, log)")
    h, l = ax1.get_legend_handles_labels()
    fig.legend(h, l, loc="outside lower center", ncol=5, columnspacing=1.0, handlelength=1.8)
    common.save_fig(fig, a.out, "fig1_teaser", [p],
                    note=f"incumbent={a.incumbent}, per-task cap B={a.B:g} points; {'; '.join(notes)}; "
                         "(a) target with the largest range of minimum feasible breadth across the five rules; "
                         "(b) OLLB target with the largest median/mean depth ratio among targets with mean depth > 0; "
                         "lines start at the least breadth that is feasible under the cap; depth clipped at 0.05 for the log axis")


if __name__ == "__main__":
    main()
