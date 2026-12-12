#!/usr/bin/env python3
"""Render the paper's displays from the experiment owner's result bundle."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import NullLocator, PercentFormatter
import numpy as np
import pandas as pd

from plot_style import RULE_LABELS, RULE_ORDER, TEXT_WIDTH_IN, publication_style, rule_style, save_pdf

HERE = Path(__file__).resolve().parent
BOARDS = {"helm": "HELM MMLU", "oll": "Open LLM"}
MAIN_CAPS = (10, 60)
COMPOSITION_CAP = 40
PAIRS = (("mean", "median"), ("mean", "borda"), ("median", "borda"))
ABSOLUTE_COFIRST = "cap_mode == 'absolute' and tie == 'cofirst'"
PUBLISHED = "variant == 'published' and " + ABSOLUTE_COFIRST
PRIMARY = PUBLISHED + " and omitted_task == ''"
MARKERS = {"mean": "o", "median": "^", "borda": "s"}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def one(df):
    need(len(df) == 1, f"Expected one result, found {len(df)}")
    return df.iloc[0]


def style_legend(fig, *, markers=False):
    def handle(rule):
        if markers:
            return Line2D([], [], marker=MARKERS[rule], markersize=5,
                          linestyle="none", label=RULE_LABELS[rule], color=rule_style(rule)["color"])
        return Line2D([], [], **rule_style(rule))
    fig.legend(handles=[handle(r) for r in RULE_ORDER], loc="upper center",
               bbox_to_anchor=(0.5, 0.995), ncol=3)


class Data:
    def __init__(self, root):
        self.root = root
        self.reach = pd.read_parquet(root / "reach.parquet")
        self.primary = self.reach.query(PRIMARY)
        self.paired = pd.read_parquet(root / "paired.parquet")
        self.control = pd.read_parquet(root / "control.parquet")
        self.meta = {b: json.loads((root / f"{b}_metadata.json").read_text()) for b in BOARDS}
        self.summary = json.loads((root / "summary.json").read_text())
        configs = ("board", "variant", "cap_mode", "tie", "cap", "omitted_task", "rule", "cohort", "budget")
        need(not self.reach.duplicated(list(configs)).any(), "Duplicate reach estimates")
        c = self.control
        need(not c.duplicated(["board", "cap", "rule", "cohort", "budget"]).any(), "Duplicate controls")
        need(not self.paired.duplicated(["board", "cap", "cohort", "a", "b"]).any(), "Duplicate pairs")
        need((self.primary.already_first == 0).all(), "Primary challengers include a baseline leader")
        r = self.reach
        need((r.new_success + r.already_first == r.success).all(), "Reach count decomposition disagrees")
        np.testing.assert_allclose(r.success_rate, r.success / r.targets, atol=1e-12, rtol=0)
        need((r.success + r.unreachable <= r.targets).all(), "Reach count exceeds cohort size")
        for b, md in self.meta.items():
            cfg = md["published"]
            prim = self.primary.query("board == @b")
            need(set(prim.cap) == set(md["design"]["caps"]), f"{b}: missing/unexpected cap")
            need(set(prim.m) == {cfg["m"]} and set(prim.n) == {cfg["n"]}, f"{b}: field size mismatch")
            entries = set().union(*(cfg["leaders"][rule] for rule in RULE_ORDER))
            need(set(prim.query("cohort == 'all'").targets) == {cfg["n"] - len(entries)},
                 f"{b}: common challenger count mismatch")
        join = ["board", "cap", "rule", "cohort", "budget", "m", "targets"]
        matched = self.primary.merge(c, on=join, validate="one_to_one")
        need(len(matched) == len(self.primary) == len(c), "Missing matched optimal/uniform cases")
        np.testing.assert_allclose(matched.success_rate, matched.optimal, atol=1e-12, rtol=0)
        np.testing.assert_allclose(c.optimal - c.uniform, c.premium, atol=1e-12, rtol=0)
        np.testing.assert_allclose(c.query("budget == m").premium, 0, atol=1e-12, rtol=0)
        for board, method in [("helm", "permutation_mc"), ("oll", "exact_uniform_subsets")]:
            need(set(c.query("board == @board").estimator) == {method}, f"{board}: unexpected estimator")

    def tasks(self, board):
        return int(self.meta[board]["published"]["m"])

    def caps(self, board):
        return self.meta[board]["design"]["caps"]

    def budget(self, board):
        return self.tasks(board) // 3

    def at_budget(self, board, frame, **filters):
        budget = self.budget(board)
        out = frame.query("board == @board and budget == @budget")
        for key, value in filters.items():
            out = out.loc[out[key] == value]
        return out


def breadth_curve(ax, g, rule, m):
    ax.step(g.budget, g.success_rate, where="post", clip_on=False, **rule_style(rule))
    # Mark the actual endpoint so a step reached only at k=m is visible.
    ax.plot(m, g.success_rate.iloc[-1], marker="o", markersize=2.7, linestyle="none",
            color=rule_style(rule)["color"], clip_on=False)


def reach_plot(d, out, cohort, filename):
    fig, axes = plt.subplots(2, 2, figsize=(TEXT_WIDTH_IN, 4.25), sharey=True, sharex="col")
    fig.subplots_adjust(left=0.157, right=0.975, top=0.864, bottom=0.131, hspace=0.38, wspace=0.19)
    style_legend(fig)
    for col, (board, label) in enumerate(BOARDS.items()):
        m, focal = d.tasks(board), d.budget(board)
        for row, cap in enumerate(MAIN_CAPS):
            ax = axes[row, col]
            v = d.primary.query("board == @board and cap == @cap and cohort == @cohort")
            need(v.targets.nunique() == 1, "Cohort varies across rule or budget")
            title = f"{label}, {cap}-point cap" if row == 0 else f"{cap}-point cap"
            ax.set_title(title, loc="left", pad=5)
            ax.axvline(focal, linewidth=0.75, color="#929292", zorder=1)
            zoom = None
            if board == "oll" and row == 0 and cohort == "all":
                # Keep the outer axes comparable; expose the low OLL rates in the inset.
                zoom = ax.inset_axes([0.25, 0.31, 0.68, 0.57])
                ymax = max(0.02, 0.02 * np.ceil(v.success_rate.max() / 0.02))
                zoom.set_xlim(0, m)
                zoom.set_ylim(0, ymax * 1.10)
                zoom.set_xticks([0, focal, m])
                zoom.set_yticks([0, ymax / 2, ymax])
                zoom.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
                zoom.set_title("Zoom", loc="left", fontsize=9.25, pad=1, fontweight="normal",
                               bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})
                zoom.grid(axis="y")
                zoom.axvline(focal, linewidth=0.65, color="#929292", zorder=1)
            for rule in RULE_ORDER:
                g = v.query("rule == @rule").sort_values("budget")
                np.testing.assert_array_equal(g.budget, range(m + 1))
                need(g.success.is_monotonic_increasing, "Non-monotone breadth frontier")
                breadth_curve(ax, g, rule, m)
                if zoom is not None:
                    breadth_curve(zoom, g, rule, m)
            ax.set_xlim(0, m)
            ax.set_ylim(0, 1.04)
            ax.set_yticks([0, 0.25, 0.50, 0.75, 1])
            ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
            ax.set_xticks([0, focal, 2 * focal, m] if board == "helm" else list(range(m + 1)))
            ax.grid(axis="y")
    fig.supylabel("Common challengers reaching co-first (%)", x=0.025, fontsize=9.25)
    fig.supxlabel("Task budget", y=0.024, fontsize=9.25)
    save_pdf(fig, out / filename, title=f"Optimal reachability: {cohort} common challengers")
    plt.close(fig)


def targeting_plot(d, out):
    fig, axes = plt.subplots(1, 2, figsize=(TEXT_WIDTH_IN, 2.62), sharey=True)
    fig.subplots_adjust(left=0.168, right=0.966, top=0.755, bottom=0.206, wspace=0.19)
    style_legend(fig)
    for ax, (board, label) in zip(axes, BOARDS.items(), strict=True):
        focal = d.budget(board)
        v = d.at_budget(board, d.control, cohort="all")
        for rule in RULE_ORDER:
            g = v.query("rule == @rule").sort_values("cap")
            np.testing.assert_array_equal(g.cap, d.caps(board))
            opts = rule_style(rule)
            if board == "helm":
                ax.fill_between(g.cap, 100 * g.premium_low, 100 * g.premium_high,
                                color=opts["color"], alpha=0.24, linewidth=0)
            ax.plot(g.cap, 100 * g.premium, marker=MARKERS[rule], markersize=3, **opts)
        ax.set_title(f"{label}: {focal} tasks", loc="left", pad=5)
        ax.set_xscale("log")
        ticks = [1, 2, 5, 10, 20, 40, 100]
        ax.set_xticks(ticks, labels=list(map(str, ticks)))
        ax.xaxis.set_minor_locator(NullLocator())
        ax.set_xlim(0.85, 117)
        ax.set_ylim(-1, 50)
        ax.set_yticks([0, 10, 20, 30, 40, 50])
        ax.grid(axis="y")
    fig.supylabel("Optimal − uniform\n(percentage points)", x=0.023, fontsize=9.25)
    fig.supxlabel("Cap (published-score points; log scale)", y=0.025, fontsize=9.25)
    save_pdf(fig, out / "targeting.pdf", title="Matched-budget targeting premium")
    plt.close(fig)


def omission_rows(d, board, cap):
    v = d.at_budget(board, d.reach.query(PUBLISHED), cohort="all", cap=cap)
    md = d.meta[board]["published"]
    need(set(v.omitted_task) == {"", *md["tasks"]}, f"{board}: incomplete leave-one-out grid")
    need(len(v) == (md["m"] + 1) * len(RULE_ORDER), f"{board}: incomplete omission/rule support")
    need(v.targets.nunique() == 1, "Leave-one-out changed the retained entry count")
    need(set(v[v.omitted_task != ""].m) == {md["m"] - 1}, "Omission perturbs wrong task count")
    return v


def composition_plot(d, out):
    fig, (left, right) = plt.subplots(1, 2, figsize=(TEXT_WIDTH_IN, 2.87),
                                     gridspec_kw={"width_ratios": [1, 1.08]})
    fig.subplots_adjust(left=0.145, right=0.973, top=0.787, bottom=0.186, wspace=0.76)
    style_legend(fig, markers=True)
    for ax, (board, label) in zip((left, right), BOARDS.items(), strict=True):
        budget = d.budget(board)
        v = omission_rows(d, board, COMPOSITION_CAP)
        tasks = d.meta[board]["published"]["tasks"]
        pct = v.assign(percent=100 * v.new_success / v.targets).pivot(index="omitted_task", columns="rule", values="percent")
        ax.set_title(f"{label}: {budget} tasks", loc="left", pad=5)
        ax.set_axisbelow(True)
        ax.grid(axis="x")
        ax.spines.left.set_visible(False)
        ax.tick_params(axis="y", length=0)
        if board == "helm":
            for y, rule in enumerate(RULE_ORDER):
                opts = rule_style(rule)
                g = pct.loc[tasks, rule]
                ax.plot([g.min(), g.max()], [y, y], color=opts["color"], linewidth=3.1, alpha=0.67)
                ax.plot(pct.loc["", rule], y, color=opts["color"], marker=MARKERS[rule], markersize=5)
            ax.set_yticks(range(len(RULE_ORDER)), [RULE_LABELS[r] for r in RULE_ORDER])
            ax.set_ylim(2.55, -0.55)
            ax.set_xlim(0, 60)
            ax.set_xticks([0, 20, 40, 60])
        else:
            keys = ["", *tasks]
            ax.axhspan(-0.46, 0.46, color="#eeeeee", zorder=0)
            for idx, rule in enumerate(RULE_ORDER):
                ax.plot(pct.loc[keys, rule], np.arange(len(keys)) + (idx - 1) * 0.16,
                        color=rule_style(rule)["color"], marker=MARKERS[rule], markersize=4.3, linestyle="none")
            ax.set_yticks(range(len(keys)), ["Full board", *tasks])
            ax.set_ylim(len(keys) - 0.49, -0.55)
            ax.set_xlim(0, 30)
            ax.set_xticks([0, 10, 20, 30])
    fig.supxlabel("Primary challengers newly reaching co-first (%)", y=0.024, fontsize=9.25)
    save_pdf(fig, out / "composition.pdf", title="Sensitivity to task deletion at a matched budget")
    plt.close(fig)


ESCAPES = {"_": r"\_", "%": r"\%", "&": r"\&", "#": r"\#", "$": r"\$", "{": r"\{", "}": r"\}",
           "~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "\\": r"\textbackslash{}"}


def tex_text(s):
    return "".join(ESCAPES.get(c, c) for c in s)


def count(n):
    return f"{int(n):,}"


def row(*cells):
    return " & ".join(map(str, cells)) + r" \\"


def section(label, size):
    return rf"\multicolumn{{{size}}}{{@{{}}l}}{{\textbf{{{tex_text(label)}}}}} \\"


def table(path, columns, lines, *, padding=4):
    beginning = ["% Generated by figures/generate.py; do not edit.", r"\begingroup",
                 # Allow for the manuscript's Microtype adjustment at final placement.
                 r"\fontsize{9.25}{11.2}\selectfont", rf"\setlength{{\tabcolsep}}{{{padding}pt}}",
                 rf"\begin{{tabular}}{{@{{}}{columns}@{{}}}}", r"\toprule"]
    ending = [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
    path.write_text("\n".join([*beginning, *lines, *ending]) + "\n", encoding="utf-8")


def paired_table(d, out):
    lines = [row("Cap", "Rule pair (A / B)", "Fewer tasks", "Only feasible", "Equal finite", "Neither"), r"\midrule"]
    for board, label in BOARDS.items():
        p = d.paired.query("board == @board and cohort == 'all'")
        lines.append(section(f"{label} ({int(p.targets.iloc[0]):,} challengers)", 6))
        for cap in MAIN_CAPS:
            for i, (a, b) in enumerate(PAIRS):
                x = one(p.query("cap == @cap and a == @a and b == @b"))
                af, bf = int(x.a_cheaper_both_finite), int(x.b_cheaper_both_finite)
                a_only, b_only = int(x.a_cheaper) - af, int(x.b_cheaper) - bf
                neither = int(x.a_unreachable) - b_only
                equal = int(x.tie) - neither
                cells = [af, bf, a_only, b_only, equal, neither]
                need(min(cells) >= 0 and sum(cells) == x.targets and int(x.b_unreachable) == a_only + neither,
                     "Invalid paired partition")
                lines.append(row(cap if i == 0 else "", f"{RULE_LABELS[a]} / {RULE_LABELS[b]}",
                                 f"{count(af)} / {count(bf)}", f"{count(a_only)} / {count(b_only)}",
                                 count(equal), count(neither)))
        if board == "helm":
            lines.append(r"\midrule")
    table(out / "paired_cost.tex", "rlllrr", lines, padding=5.5)


def reach_table(d, out):
    lines = [row("Cap", *RULE_LABELS.values(), *RULE_LABELS.values()), r"\midrule"]
    for board, label in BOARDS.items():
        m, budget = d.tasks(board), d.budget(board)
        p = d.primary.query("board == @board")
        n_all = int(p.query("cohort == 'all'").targets.iloc[0])
        n_top = int(p.query("cohort == 'top_quarter'").targets.iloc[0])
        lines.append(section(f"{label}: budget {budget} / {m} tasks; {n_all:,} all, {n_top:,} top-quarter challengers", 7))
        for cap in d.caps(board):
            cells = []
            for cohort in ["all", "top_quarter"]:
                for rule in RULE_ORDER:
                    g = p.query("cap == @cap and cohort == @cohort and rule == @rule").set_index("budget")
                    cells.append(f"{count(g.at[budget, 'success'])} / {count(g.at[m, 'success'])}")
            lines.append(row(cap, *cells))
        if board == "helm":
            lines.append(r"\midrule")
    lines[:1] = [row("", r"\multicolumn{3}{c}{All common challengers}",
                      r"\multicolumn{3}{c}{Top-quarter challengers}"),
                r"\cmidrule(lr){2-4}\cmidrule(l){5-7}", lines[0]]
    table(out / "reach_grid.tex", "rrrrrrr", lines, padding=4)


def accounting_table(d, out):
    lines = [row("Cap", "Rule", "Already first", "By budget", "Above budget", "Infeasible"), r"\midrule"]
    for board, label in BOARDS.items():
        budget = d.budget(board)
        md = d.meta[board]["published"]
        lines.append(section(f"{label}: {md['n']:,} entries, budget {budget} of {md['m']} tasks", 6))
        # Aggregate on the full field, not the common-challenger denominator.
        cases = pd.read_parquet(d.root / f"{board}_cases.parquet", columns=[
            "variant", "cap_mode", "tie", "omitted_task", "entry", "rule", "cap", "k"]).query(PRIMARY)
        for cap in MAIN_CAPS:
            for i, rule in enumerate(RULE_ORDER):
                k = cases.query("cap == @cap and rule == @rule")
                need(len(k) == md["n"] and k.entry.nunique() == md["n"], "Incorrect full-field size")
                first = (k.k == 0).sum()
                need(first == len(md["leaders"][rule]), "Full-field baseline leaders disagree")
                cells = [first, k.k.between(1, budget).sum(), (k.k > budget).sum(), (k.k == -1).sum()]
                need(sum(cells) == md["n"], "Incorrect full-field partition")
                lines.append(row(cap if i == 0 else "", RULE_LABELS[rule], *map(count, cells)))
        if board == "helm":
            lines.append(r"\midrule")
    table(out / "first_place_accounting.tex", "rlrrrr", lines, padding=6)


def sensitivity_table(d, out):
    caps = (10, 20, 60)
    modes = [("Published", "published", "absolute", "cofirst"),
             ("Strict first", "published", "absolute", "strict"),
             ("Headroom cap", "published", "headroom", "cofirst"),
             ("Raw scores", "raw", "absolute", "cofirst")]
    lines = [row("Design", "Targets", "Already first", *[f"Cap {cap}" for cap in caps]), r"\midrule"]

    def add_row(name, g):
        need(g.targets.nunique() == 1, "Sensitivity variant changed cohort over caps or rules")
        first = [one(g.loc[g.rule == r].drop_duplicates("already_first")).already_first
                 for r in RULE_ORDER]
        vals = [" / ".join(count(one(g.loc[(g.cap == c) & (g.rule == r)]).new_success)
                           for r in RULE_ORDER) for c in caps]
        lines.append(row(name, count(g.targets.iloc[0]), " / ".join(map(count, first)), *vals))

    for board, label in BOARDS.items():
        v = d.at_budget(board, d.reach, cohort="all", omitted_task="")
        lines.append(section(f"{label}: budget {d.budget(board)} tasks", 6))
        for name, var, mode, tie in (modes[:3] if board == "helm" else modes):
            add_row(name, v.query("variant == @var and cap_mode == @mode and tie == @tie"))
        if board == "helm":
            lines.append(r"\midrule")
    f = pd.read_parquet(d.root / "field_matched.parquet")
    v = d.at_budget("oll", f.query(ABSOLUTE_COFIRST), cohort="all", omitted_task="")
    lines.append(section("Open LLM: matched targets within each eligibility screen", 6))
    for name, comparison in [("Latest eval.", "dedup"), ("Hub available", "available")]:
        g = v.loc[v.comparison == comparison]
        old = g.loc[g.view == "original_field_matched_cohort"]
        new = g.loc[g.view == "altered_field_matched_cohort"]
        need(set(old.targets) == set(new.targets), "Matched comparison changed target count")
        add_row(f"{name}: all rivals", old)
        add_row(f"{name}: filtered", new)
    table(out / "sensitivity.tex", "lrrrrr", lines, padding=4.5)


def composition_table(d, out):
    lines = [row("Cap", *RULE_LABELS.values()), r"\midrule"]
    for board, label in BOARDS.items():
        caps = d.meta[board]["design"]["loo_caps"]
        for i, cap in enumerate(caps):
            v = omission_rows(d, board, cap)
            if i == 0:
                n = count(v.targets.iloc[0])
                lines.append(section(f"{label}: {n} challengers, budget {d.budget(board)} tasks", 4))
            cells = []
            for r in RULE_ORDER:
                g = v.loc[v.rule == r]
                full = one(g.loc[g.omitted_task == ""]).new_success
                omitted = g.loc[g.omitted_task != "", "new_success"]
                lo, hi = count(omitted.min()), count(omitted.max())
                cells.append(f"{count(full)} / {lo}--{hi}")
            lines.append(row(cap, *cells))
        if board == "helm":
            lines.append(r"\midrule")
    table(out / "composition_counts.tex", "rrrr", lines, padding=6)


def switch_table(d, out):
    lines = [row("Cap", "Rule", "Tasks", "One minimum-breadth task set"), r"\midrule"]
    for board, label in BOARDS.items():
        audit = d.summary[board]["median_mean_crossover"]
        example = audit["example"]
        need(example is not None and audit["finite_crossover_count"] > 0, "No finite reversal example")
        # Names are only long in OLL; keep the version, with exact ID in summary.json.
        entry = example["entry"] if board == "helm" else example["entry"].split("_", 1)[1].rsplit("_", 1)[0]
        lines.append(section(f"{label}: {entry} (mean rank {example['reference_rank']})", 4))
        for item in example["cases"]:
            need(item["k"] == len(item["tasks"]), "Witness breadth not equal to task count")
            lines.append(row(item["cap"], RULE_LABELS[item["rule"]], item["k"],
                             tex_text(", ".join(item["tasks"]))))
        if board == "helm":
            lines.append(r"\midrule")
    table(out / "switch_examples.tex", r"rlrp{0.60\linewidth}", lines, padding=6)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=HERE.parent / "experiment" / "results")
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--set", choices=["all", "main", "appendix"], default="all", dest="group")
    args = parser.parse_args()
    data = Data(args.results)
    args.out.mkdir(parents=True, exist_ok=True)
    with publication_style():
        if args.group in ("main", "all"):
            reach_plot(data, args.out, "all", "reach.pdf")
            targeting_plot(data, args.out)
            composition_plot(data, args.out)
            paired_table(data, args.out)
        if args.group in ("appendix", "all"):
            reach_plot(data, args.out, "top_quarter", "reach_rank.pdf")
            reach_table(data, args.out)
            accounting_table(data, args.out)
            sensitivity_table(data, args.out)
            composition_table(data, args.out)
            switch_table(data, args.out)


if __name__ == "__main__":
    main()
