"""Render evidence supplied by the experiment analysis, at native ICLR width.

Run as `python -m presentation.render` in this working repository (see the
figure inventory in the delivery for its path). No demo or fallback data exist.
"""

import argparse
from contextlib import contextmanager
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt

from .evidence import Evidence, FIELDS, required_number, rows, unique
from .panels import draw_clock_panel, draw_trajectory_pair
from .plot_primitives import VERMILION, display_style, draw_contrasts, save_vector_pdf

WIDTH = 5.5  # inches; ICLR 2027 full-width placement
FONT = 9.0  # PDF points at native size (9.03 TeX pt)
SCALE = 1_000  # optimizer updates per displayed unit


@contextmanager
def figure(height: float):
    with display_style(FONT):
        f = plt.figure(figsize=(WIDTH, height), layout="constrained")
        try:
            yield f
        finally:
            plt.close(f)


def clock_scale(ax, horizon):
    # Resolve fast early events and still include the analysis horizon. Zero
    # remains a checkpoint; the positive-time tail above 100 uses log scaling.
    h = horizon / SCALE
    ax.set_xscale("symlog", linthresh=0.1, linscale=0.45)
    ticks = [0, *(v for v in (0.1, 1, 10, 100) if v < .65 * h), h]
    ax.set_xticks(ticks, [f"{t:g}" for t in ticks])
    ax.set_xlabel("Updates (thousands; symlog)")


def panel_title(ax, panel, title):
    ax.set_title(f"{panel}   {title}", loc="left", fontweight="bold")


def primary_p1(e: Evidence, dest: Path, horizon: int):
    comparison = e.comparison("P1_ordinary", horizon)
    wlo, whi = (e.arm_metadata("primary", comparison.summary[side])["core"] for side in ("left", "right"))
    widths = sorted((a["core"], a["id"]) for a in e.regimes["primary"]["arms"]
                    if a.get("core") and not a.get("extra") and not a.get("permute"))
    margins = (e.plan["delta_fit"], None, e.plan["delta_separation"])
    with figure(4.6) as fig:
        grid = fig.add_gridspec(2, 2, height_ratios=(2.2, 1.0))
        for j, (metric, title, panel) in enumerate((("fit", "Training fit", "A"),
                                                    ("held", "Held-out crossing", "B"))):
            ax = fig.add_subplot(grid[0, j])
            draw_clock_panel(ax, [e.curve("primary", k, horizon, metric, str(w)) for w, k in widths],
                             horizon=horizon)
            clock_scale(ax, horizon)
            panel_title(ax, panel, title)
            if j == 1:
                ax.set_ylabel("")
            ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.30), ncols=2,
                      handlelength=1.7, columnspacing=1.2, handletextpad=0.5,
                      title="Width (crossings/runs at cap)", title_fontsize=FONT)
        ax = fig.add_subplot(grid[1, :])
        draw_contrasts(ax, comparison.display_rows(scale=SCALE, margins=margins))
        panel_title(ax, "C", f"Paired advances: width {whi} vs. {wlo}")
        both = sum(row["left_held_censored"] == row["right_held_censored"] == "True" for row in comparison.blocks)
        ax.text(0.01, 0.98, f"{len(comparison.blocks)} pairs; {both} with neither held-out crossing",
                transform=ax.transAxes, va="top", fontsize=FONT)
        ax.set_ylim(2.5, -0.95)
        ax.set_xlabel("Advance (thousands of updates)")
        save_vector_pdf(fig, dest)


def primary_p2(e: Evidence, dest: Path, horizon: int):
    comparison = e.comparison("P2_frozen", horizon)
    lever = e.comparison("P2_permuted", horizon)
    left, right = (lever.summary[side] for side in ("left", "right"))
    l, r = (e.arm_metadata("primary", arm) for arm in (left, right))
    if l["core"] != r["core"] or not all(a.get("freeze") and a.get("permute") for a in (l, r)):
        raise ValueError("not the locked frozen hybrid permutation contrast")
    margins = (e.plan["delta_fit"], None, e.plan["delta_separation"])
    with figure(4.2) as fig:
        grid = fig.add_gridspec(2, 2, height_ratios=(1.7, 1.0))
        ax = fig.add_subplot(grid[0, 0])
        draw_clock_panel(ax, [e.curve("primary", a, horizon, "fit", str(m["extra"]))
                             for a, m in ((left, l), (right, r))], horizon=horizon)
        clock_scale(ax, horizon)
        panel_title(ax, "A", "Fit to permuted labels")
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.35), ncols=2,
                  handlelength=1.7, columnspacing=1.2, handletextpad=0.5,
                  title="Extra width (crossings/runs)", title_fontsize=FONT)
        ax = fig.add_subplot(grid[0, 1])
        draw_contrasts(ax, [lever.single_fit(scale=SCALE, margin=e.plan["delta_fit"])], color=VERMILION)
        panel_title(ax, "B", "Permuted fit advance")
        ax.set_xlabel("Advance (thousands of updates)")
        ax.set_ylim(0.6, -0.5)
        ax.get_xaxis().get_major_locator().set_params(nbins=4)
        ax = fig.add_subplot(grid[1, :])
        draw_contrasts(ax, comparison.display_rows(scale=SCALE, margins=margins))
        panel_title(ax, "C", f"Clean advances: {r['extra']} vs. {l['extra']} frozen extras (core {l['core']})")
        ax.set_xlabel("Advance (thousands of updates)")
        s = comparison.summary
        n = int(s['n_paired'])
        fit_lo, fit_hi, held_lo, held_hi = (n - int(s[f"{arm}_{clock}_censored"])
                                           for clock in ("fit", "held") for arm in ("left", "right"))
        ax.text(0.01, 0.98, f"{n} pairs; events low/high: fit {fit_lo}/{fit_hi}, held {held_lo}/{held_hi}",
                transform=ax.transAxes, va="top", fontsize=FONT)
        ax.set_ylim(2.5, -0.95)
        save_vector_pdf(fig, dest)


def individual_blocks(e: Evidence, dest: Path, horizon: int):
    with figure(3.5) as fig:
        axs = fig.subplots(2, 1)
        for ax, name, panel, title in zip(axs, ("P1_ordinary", "P2_frozen"), ("A", "B"),
                                          ("Ordinary width", "Frozen extra width")):
            comparison = e.comparison(name, horizon)
            margins = (e.plan["delta_fit"], None, e.plan["delta_separation"])
            draw_contrasts(ax, comparison.display_rows(scale=SCALE, margins=margins, include_blocks=True))
            panel_title(ax, panel, title)
            ax.set_xlabel("Advance (thousands of updates)")
        save_vector_pdf(fig, dest)


def trajectories(runs, dest: Path, arms: list[tuple[str, str]]):
    with figure(1.55 * len(arms) + 0.35) as fig:
        axs = fig.subplots(len(arms), 2, squeeze=False)
        for (arm, label), (acc, loss) in zip(arms, axs):
            draw_trajectory_pair(acc, loss, runs[arm], title=label)
        axs[0, 1].legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncols=2,
                         handlelength=1.7, columnspacing=1, borderaxespad=0.0)
        save_vector_pdf(fig, dest)


def write_tex(dest: Path, alignment, header, body):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w", encoding="utf-8") as f:
        f.write(r"{\small\setlength{\tabcolsep}{4pt}" + "\n")
        f.write(r"\begin{tabular}{@{}" + alignment + "@{}}\n")
        for i, row in enumerate([header, *body]):
            if len(row) != len(alignment):
                raise ValueError(f"invalid column count: {dest}")
            f.write(" & ".join(row) + r" \\" + "\n")
            if i == 0:
                f.write(r"\hline" + "\n")
        f.write(r"\end{tabular}}" + "\n")


def interval_cell(row, field):
    """Print an estimate and interval in updates, with integer rounding."""
    return paired_cell(row[field], row[field + "_lo"], row[field + "_hi"])


def paired_cell(value, lower, upper, *, scale=1, places=0):
    if value == "":
        return "---"
    def numeric(x):
        y = (Decimal(str(x)) * Decimal(str(scale))).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
        if y.is_zero():
            y = abs(y)  # no negative zero after display rounding
        return f"{y:.{places}f}"
    est = numeric(value)
    if lower == "" or upper == "":
        return rf"\shortstack{{\({est}\)\\---}}"
    lo, hi = numeric(lower), numeric(upper)
    return rf"\shortstack{{\({est}\)\\\([{lo}, {hi}]\)}}"


def scope_table(e: Evidence, path: Path, horizon: int):
    body = []
    for regime in ("primary", "prime31", "density60"):
        spec = e.regimes[regime]
        names = (("P1_ordinary", "P2_frozen") if regime == "primary"
                 else (f"{regime}_ordinary", f"{regime}_frozen"))
        for j, (name, label) in enumerate(zip(names, ("Ordinary", "Frozen extra"))):
            s = e.comparison(name, horizon).summary
            setting = rf"\(p={spec['p']}\), {spec['pct']}\%" if j == 0 else ""
            n = f"{s['n_paired']}/{s['n_planned']}"
            n_valid = int(s['n_paired'])
            obs = [(n_valid - int(s[f"{side}_held_censored"])) for side in ("left", "right")]
            body.append([setting, label, n, f"{obs[0]}/{obs[1]}",
                         *(interval_cell(s, field) for field in FIELDS)])
    write_tex(path, "llrcccc", ["Setting", "Contrast", "Pairs", r"\shortstack{Held events\\low/high}",
                                 "Fit advance", "Held advance", "Difference"], body)


def incidence_table(e: Evidence, path: Path, horizon: int):
    incidence = unique(rows(e.tables / "incidence_contrasts.csv"),
                       "contrast", "horizon", "threshold_pct", "persistence", "event")
    body = []
    for name, label in (("P1_ordinary", "Ordinary"), ("P2_frozen", "Frozen extra")):
        comp = e.comparison(name, horizon)
        n = len(comp.blocks)
        for j, (event, desc) in enumerate((("fit", "Training fit"), ("held", "Held-out"), ("delayed", "Delayed"))):
            s = incidence[name, *e.endpoint(horizon), event]
            counts = [int(s[k]) for k in ("neither", "left_only", "right_only", "both")]
            if sum(counts) != n or int(s["n_paired"]) != n:
                raise ValueError(f"bad incidence totals for {name}/{event}")
            if event != "delayed":
                for k, only in (("left", counts[1]), ("right", counts[2])):
                    if n - only - counts[3] != int(comp.summary[f"{k}_{event}_censored"]):
                        raise ValueError(f"incidence and censor totals disagree for {name}/{event}")
            if n and abs(float(s["rate_right_minus_left"]) - (counts[2] - counts[1]) / n) > 1e-12:
                raise ValueError(f"event rate difference and counts disagree for {name}/{event}")
            body.append([label if j == 0 else "", desc, *(str(x) for x in counts),
                         paired_cell(s["rate_right_minus_left"], s["lo95"], s["hi95"], scale=100, places=1)])
    write_tex(path, "llrrrrc", ["Contrast", "Event", "Neither", "Low only", "High only", "Both", "Diff. (pp)"], body)


def outcomes_table(e: Evidence, path: Path, horizon: int):
    """Keep failures distinct and report outcome categories even if counts are zero."""
    body = []
    def key(a):
        order = ("ordinary", "freeze", "adapt", "permute", "frozenonly")
        family = next(i for i, p in enumerate(order) if a["id"].startswith(p))
        return family, a.get("extra", a.get("core", 0))
    for a in sorted(e.regimes["primary"]["arms"], key=key):
        g, _ = e.arm_group("primary", a["id"], horizon)
        label = describe_arm(a)
        body.append([label, f"{g['complete']}/{g['planned']}", *(g[c] for c in
                      ("no_fit", "held_only", "fit_only", "held_first", "both_prompt", "both_delayed")),
                     f"{g['lost_fit']}/{g['lost_held']}"])
    header = ["Model", "Complete", r"\shortstack{Neither\\crosses}", r"\shortstack{Held\\only}",
              r"\shortstack{Fit\\only}", r"\shortstack{Held\\first}",
              r"\shortstack{Both\\prompt}", r"\shortstack{Both\\delayed}",
              r"\shortstack{Later drop\\fit/held}"]
    write_tex(path, "lrrrrrrrr", header, body)


def permutation_table(e: Evidence, path: Path, horizon: int, primary_only=False):
    body = []
    selections = [("primary", "P2_permuted")]
    if not primary_only:
        selections.extend((("prime31", "prime31_permuted"), ("density60", "density60_permuted")))
    for regime, name in selections:
        spec = e.regimes[regime]
        s = e.comparison(name, horizon).summary
        n = int(s["n_paired"])
        fit = [n - int(s[f"{side}_fit_censored"]) for side in ("left", "right")]
        gate = {"validated": "Validated", "not_validated": "Not validated", "incomplete": "Incomplete"}[s["verdict"]]
        body.append([rf"\(p={spec['p']}\), {spec['pct']}\%", f"{n}/{s['n_planned']}",
                     f"{fit[0]}/{fit[1]}", interval_cell(s, "A_fit"), gate])
    write_tex(path, "lcccc", ["Setting", "Pairs", r"\shortstack{Fit events\\low/high}",
                               "Fit advance", "Gate"], body)


def hybrid_tables(e: Evidence, output: Path, horizon: int):
    per_run = unique(rows(e.tables / "init_and_reference.csv"), "regime", "arm", "block")
    controls, init, reference, toggles = [], [], [], []
    def percentage(value):
        return f"{100 * float(value):.2f}" if value else "---"

    for a in e.regimes["primary"]["arms"]:
        if not a.get("extra"):
            continue
        group, kept = e.arm_group("primary", a["id"], horizon)
        if not kept:
            continue
        counts = {tuple(int(row[k]) for k in ("params_total", "params_trainable")) for row in kept}
        ((total, trainable),) = counts
        controls.append([describe_arm(a), f"{len(kept)}", f"{total:,}", f"{trainable:,}",
                         percentage(group["mean_end_accuracy_train"]), percentage(group["mean_end_accuracy_held"])])
        run_rows = [per_run[("primary", a["id"], row["block"])] for row in kept]
        if a.get("core") and not a.get("permute"):
            means = []
            for metric in ("feature_rms", "logit_rms"):
                means.extend(f"{mean(required_number(r, f'{bank}_{metric}') for r in run_rows):.3f}"
                             for bank in ("core", "extra"))
            init.append([describe_arm(a), f"{len(kept)}", *means])
        elif a.get("reference"):
            ranks = [int(r["feature_rank"]) for r in run_rows]
            rank = f"{ranks[0]}" if min(ranks) == max(ranks) else f"{min(ranks)}--{max(ranks)}"
            krr = [f"{mean(100 * int(r[f'{k}_correct_{s}']) / int(r[f'n_{s}']) for r in run_rows):.1f}"
                   for k in ("ridge", "kernel") for s in ("train", "held")]
            reference.append([describe_arm(a), f"{len(kept)}", rank, *krr])
    write_tex(output / "hybrid-controls.tex", "lrrrrr",
              ["Model", "Runs", "Total params.", "Trainable", r"\shortstack{Train\\acc. (\%)}",
               r"\shortstack{Held-out\\acc. (\%)}"], controls)
    write_tex(output / "bank-init.tex", "lrrrrr",
              ["Model", "Runs", r"\shortstack{Core\\feature RMS}", r"\shortstack{Extra\\feature RMS}",
               r"\shortstack{Core\\logit RMS}", r"\shortstack{Extra\\logit RMS}"], init)
    write_tex(output / "frozen-reference.tex", "lrrrrrr",
              ["Model", "Runs", "Rank", r"\shortstack{Finite KRR\\train (\%)}", r"\shortstack{Finite KRR\\held (\%)}",
               r"\shortstack{Infinite KRR\\train (\%)}", r"\shortstack{Infinite KRR\\held (\%)}"], reference)
    for name in ("toggle32", "toggle512"):
        s = e.comparison(name, horizon).summary
        width = e.arm_metadata("primary", s["left"])["extra"]
        n = int(s["n_paired"])
        held = [n - int(s[f"{side}_held_censored"]) for side in ("left", "right")]
        toggles.append([str(width), f"{n}/{s['n_planned']}", f"{held[0]}/{held[1]}",
                        *(interval_cell(s, field) for field in FIELDS)])
    write_tex(output / "freeze-toggle.tex", "rrcccc",
              ["Extra width", "Pairs", r"\shortstack{Held events\\frozen/adaptive}",
               "Fit advance", "Held advance", "Difference"], toggles)


def delayed_by_width(e: Evidence, path: Path, h: int):
    body = []
    arms = sorted((r for r in e.regimes["primary"]["arms"] if r["id"].startswith("ordinary")),
                  key=lambda a: a["core"])
    for a in arms:
        g, _ = e.arm_group("primary", a["id"], h)
        body.append([str(a["core"]), g["complete"], g["both_delayed"],
                     paired_cell(g["delayed_rate"], g["delayed_rate_lo"], g["delayed_rate_hi"],
                                 scale=100, places=1)])
    write_tex(path, "rrrr", ["Width", "Complete", "Delayed", r"Observed rate (\%)"], body)


def describe_arm(a):
    c, x = a.get("core", 0), a.get("extra", 0)
    if not x:
        return f"Ordinary {c}"
    if not c:
        return f"Frozen-only {x}"
    kind = "Permuted, frozen" if a.get("permute") else ("Frozen extra" if a.get("freeze") else "Adaptive extra")
    return f"{kind} {x}"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--analysis", type=Path, required=True, help="folder containing analyze.py's CSV outputs")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--raw", type=Path, help="use raw run folders instead of checkpoints.csv.gz for trajectories")
    p.add_argument("--primary-only", action="store_true", help="omit the cross-regime scope tables")
    args = p.parse_args()
    e = Evidence(args.analysis, args.config)
    h = e.regimes["primary"]["horizon"]
    primary_p1(e, args.output / "ordinary-clocks.pdf", h)
    primary_p2(e, args.output / "hybrid-clocks.pdf", h)
    individual_blocks(e, args.output / "paired-blocks.pdf", h)
    if not args.primary_only:
        scope_table(e, args.output / "scope.tex", h)
    permutation_table(e, args.output / "permutation-gates.tex", h, args.primary_only)
    incidence_table(e, args.output / "incidence.tex", h)
    delayed_by_width(e, args.output / "delayed-by-width.tex", h)
    outcomes_table(e, args.output / "outcomes-primary.tex", h)
    hybrid_tables(e, args.output, h)
    trigger = json.loads((e.tables / "extension_trigger.json").read_text())
    if any(t["regime"] == "primary" for t in trigger):
        ext = e.regimes["primary"]["extension_horizon"]
        primary_p1(e, args.output / f"ordinary-clocks-H{ext}.pdf", ext)
        primary_p2(e, args.output / f"hybrid-clocks-H{ext}.pdf", ext)
        outcomes_table(e, args.output / f"outcomes-H{ext}.tex", ext)
        incidence_table(e, args.output / f"incidence-H{ext}.tex", ext)
    trace_groups = {"ordinary": ("ordinary64", "ordinary512"), "frozen": ("freeze32", "freeze512"),
                    "permute": ("permute32", "permute512")}
    arms = [a for ids in trace_groups.values() for a in ids]
    trace_runs = ({arm: e.trace_runs(args.raw, "primary", arm, h) for arm in arms} if args.raw
                  else e.tidy_traces("primary", arms, h))
    for name, ids in trace_groups.items():
        display = [(a, describe_arm(e.arm_metadata("primary", a))) for a in ids]
        trajectories(trace_runs, args.output / f"traces-{name}.pdf", display)


if __name__ == "__main__":
    main()
