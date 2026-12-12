"""Render appendix diagnostics and robustness from published analysis tables."""

import argparse
from pathlib import Path

import numpy as np

from .evidence import Evidence, FIELDS, required_number, rows, unique
from .panels import SERIES
from .plot_primitives import save_vector_pdf
from .render import FONT, clock_scale, figure, interval_cell, paired_cell, panel_title, write_tex


def mechanism_figure(e: Evidence, path: Path, h: int) -> None:
    """Use common complete primary hybrid blocks, at measured readout snapshots."""
    c = e.comparison("P2_frozen", h)
    by = unique(rows(e.tables / "diagnostics.csv"), "regime", "arm", "step", "block")
    intervals = e.tables / "diagnostic_arm_summaries.csv"
    band = (unique(rows(intervals), "regime", "arm", "step", "metric") if intervals.exists() else None)
    blocks = [r["block"] for r in c.blocks]
    arms = [c.summary[side] for side in ("left", "right")]
    emitted = (0, 100, 250, 500, 1000, 2000, 4000, 6000, 8000, 12000, 24000)
    times = [t for t in emitted if t <= h]
    x = np.asarray(times) / 1_000
    bands_drawn = 0

    def series(ax, arm, metric, color, style, label):
        nonlocal bands_drawn
        block_values = np.asarray([[required_number(by["primary", arm, str(t), b], metric) for t in times]
                                   for b in blocks])
        means = block_values.mean(0)
        if band is not None:
            observed = [band["primary", arm, str(t), metric] for t in times]
            # Apply the released intervals only to the same cohort. When a
            # partial run enters the arm summary but not the whole-horizon
            # paired plot, do not transplant that band's uncertainty.
            if (all(int(r["n_complete"]) == len(blocks) for r in observed)
                    and np.allclose(means, [float(r["mean"]) for r in observed], rtol=0, atol=1e-12)):
                lo, hi = ([100 * required_number(r, k) for r in observed]
                          for k in ("lo_pointwise", "hi_pointwise"))
                ax.fill_between(x, lo, hi, color=color, alpha=0.22, linewidth=0)
                bands_drawn += 1
        ax.plot(x, 100 * means, marker="o", markersize=2.1, linewidth=1.25,
                color=color, linestyle=style, label=label)

    with figure(3.75) as f:
        grid = f.add_gridspec(2, 2, height_ratios=(1.35, 1.0))
        widths = []
        for j, arm in enumerate(arms):
            w = e.arm_metadata("primary", arm)["extra"]
            widths.append(w)
            ax = f.add_subplot(grid[0, j])
            for metric, desc, (color, style) in zip(("full_held", "core_held", "probe_held"),
                                                    ("Full logits", "Core logits", "Core refit"), SERIES):
                series(ax, arm, metric, color, style, desc)
            ax.set(xlim=(0, h / 1_000), ylim=(0, 102), yticks=[0, 25, 50, 75, 100])
            if j == 0:
                ax.set_ylabel("Held-out accuracy (%)")
            clock_scale(ax, h)
            ax.set_xticks([0, .1, .5, 1, 2, h / 1_000], ["0", "0.1", "0.5", "1", "2", f"{h / 1_000:g}"])
            panel_title(ax, "AB"[j], f"{w} frozen extras")
            if j == 1:
                ax.legend(loc="upper center", ncols=2, bbox_to_anchor=(.50, -.30),
                          handlelength=1.6, columnspacing=0.9)
        ax = f.add_subplot(grid[1, :])
        for arm, w, (color, style) in zip(arms, widths, SERIES):
            series(ax, arm, "structure_fraction", color, style, f"{w} extras")
        ax.set(xlim=(0, h / 1_000), ylabel="Aligned energy (%)")
        clock_scale(ax, h)
        panel_title(ax, "C", f"Adaptive core sum structure ({len(blocks)} paired blocks)")
        ax.legend(loc="upper left", ncols=2, handlelength=1.6, fontsize=FONT)
        if bands_drawn:
            f.supxlabel("Shading: pointwise 95% bootstrap intervals", fontsize=FONT)
        save_vector_pdf(f, path)


def early_mechanism(e: Evidence, path: Path, h: int) -> None:
    c = e.comparison("P2_frozen", h).summary
    left, right = c["left"], c["right"]
    ix = unique(rows(e.tables / "diagnostic_contrasts.csv"), "regime", "left", "right", "step", "metric")
    body = []
    for metric, label, scale, digits in (
        ("objective", "Training cross-entropy (nats/example)", 1, 4),
        ("residual", "Training residual (RMS vector norm)", 1, 4),
        ("core_feature_gradient", "Core feature gradient (norm)", 1, 6),
        ("core_feature_update", "Core feature update (norm)", 1, 6),
        ("core_head_gradient", "Core readout gradient (norm)", 1, 6),
        ("core_head_update", "Core readout update (norm)", 1, 6),
        ("probe_held", "Core refit held-out accuracy (pp)", 100, 1),
        ("full_held", "Full-logit held-out accuracy (pp)", 100, 1),
        ("core_held", "Core-logit held-out accuracy (pp)", 100, 1),
        ("structure_fraction", "Aligned energy fraction (pp)", 100, 1),
    ):
        r = ix.get(("primary", left, right, "early", metric))
        if r is None:
            continue
        diff = paired_cell(r["mean_high_minus_low"], r["lo_pointwise"], r["hi_pointwise"],
                           scale=scale, places=digits)
        body.append([label, r["n"], diff])
    write_tex(path, "lrc", ["Diagnostic", "Pairs", "Change: high minus low"], body)


def readout_comparison(e: Evidence, path: Path, h: int) -> None:
    """Same-run accuracy gaps at the three interpreted checkpoints."""
    c = e.comparison("P2_frozen", h).summary
    arm = c["right"]
    ix = unique(rows(e.tables / "diagnostic_arm_summaries.csv"), "regime", "arm", "step", "metric")
    body = []
    for step in (500, 1000, 2000):
        a, b = (ix["primary", arm, str(step), m] for m in ("core_minus_full", "probe_minus_full"))
        if a["n_complete"] != b["n_complete"]:
            raise ValueError(f"readout gap rows use unequal block counts at step {step}")
        body.append([f"{step:,}", a["n_complete"],
                     *(paired_cell(r["mean"], r["lo_pointwise"], r["hi_pointwise"], scale=100, places=1)
                       for r in (a, b))])
    write_tex(path, "rrcc", ["Update", "Blocks", "Core logits minus full (pp)", "Core refit minus full (pp)"], body)


def endpoint_sensitivity(e: Evidence, path: Path, h: int) -> None:
    body = []
    for threshold, persistence in ((90, 3), (95, 1), (95, 5), (99, 3)):
        for j, (name, label) in enumerate((("P1_ordinary", "Ordinary"), ("P2_frozen", "Frozen extra"))):
            s = e.comparison(name, h, threshold, persistence).summary
            setting = rf"{threshold}\% / {persistence}" if j == 0 else ""
            n = int(s["n_paired"])
            observed = [n - int(s[f"{side}_held_censored"]) for side in ("left", "right")]
            body.append([setting, label, f"{n}/{s['n_planned']}", f"{observed[0]}/{observed[1]}",
                         *(interval_cell(s, m) for m in FIELDS)])
    write_tex(path, "llrcccc", ["Endpoint", "Contrast", "Pairs", r"\shortstack{Held events\\low/high}",
                                "Fit advance", "Held advance", "Difference"], body)


def modifiers(e: Evidence, path: Path, h: int) -> None:
    ix = unique(rows(e.tables / "modifier_contrasts.csv"), "modifier", "horizon", "metric")
    body = []
    for name, label in (("gain_ordinary", r"Gain \(\times 4\)"), ("nodecay_ordinary", "Zero decay")):
        for j, (metric, mlabel) in enumerate(zip(FIELDS, ("Fit advance", "Held advance", "Difference"))):
            r = ix[name, str(h), metric]
            delta = paired_cell(r["modifier_minus_baseline"], r["lo"], r["hi"])
            body.append([label if j == 0 else "", mlabel, r["n_paired"],
                         f"{float(r['matched_baseline_mean']):.0f}", f"{float(r['modifier_mean']):.0f}", delta])
    write_tex(path, "llrrrr", ["Modifier", "Quantity", "Pairs", "Standard", "Modified", "Change"], body)


def transpose_accuracy(e: Evidence, path: Path, h: int) -> None:
    body = []
    a_names = {"ordinary64": "Ordinary 64", "ordinary512": "Ordinary 512",
               "freeze32": "Frozen extra 32", "freeze512": "Frozen extra 512"}
    for arm, label in a_names.items():
        g, kept = e.arm_group("primary", arm, h)
        vals = []
        for subgroup in ("held_transpose_seen", "held_transpose_unseen"):
            src = g[f"mean_end_accuracy_{subgroup}"]
            n = sum(int(r[f"n_{subgroup}"]) > 0 for r in kept)
            vals += [f"{100 * float(src):.1f}" if src else "---", str(n)]
        body.append([label, *vals])
    write_tex(path, "lrrrr", ["Model", r"\shortstack{Transpose seen\\acc. (\%)}", "Blocks",
                              r"\shortstack{Transpose unseen\\acc. (\%)}", "Blocks"], body)


def scope_changes(e: Evidence, path: Path, h: int) -> None:
    ix = unique(rows(e.tables / "scope_changes.csv"), "main", "scope", "horizon", "metric")
    body = []
    for regime in ("prime31", "density60"):
        scope = e.regimes[regime]
        label = rf"\(p={scope['p']}\), {scope['pct']}\%"
        for j, (name, ref, contrast) in enumerate((
                ("ordinary", "P1_ordinary", "Ordinary"), ("frozen", "P2_frozen", "Frozen extra"))):
            vals = [ix.get((ref, f"{regime}_{name}", str(h), k)) for k in FIELDS]
            if not all(vals):
                continue
            v = vals[0]
            body.append([label if j == 0 else "", contrast,
                         f"{v['n_scope_paired']}/{v['n_main_paired']}",
                         *(paired_cell(a["scope_minus_main"], a["lo"], a["hi"]) for a in vals)])
    if body:
        write_tex(path, "llrccc", ["Scope setting", "Contrast", r"\shortstack{Pairs\\scope/main}",
                                   "Fit advance", "Held advance", "Difference"], body)


def hybrid_interaction(e: Evidence, path: Path, h: int) -> None:
    """The optional post-lock, four-arm decomposition of the width response."""
    by = unique(rows(e.tables / "hybrid_interaction.csv"), "clock")
    paired = rows(e.tables / "hybrid_interaction_pairs.csv")
    unique(paired, "block")
    body = []
    for clock, label in (("fit", "Training fit"), ("held", "Held-out")):
        s = by[clock,]
        n = int(s["n_complete"])
        if (s["horizon"], s["threshold_pct"], s["persistence"]) != e.endpoint(h) or n != len(paired):
            raise ValueError(f"interaction summary/blocks mismatch for {clock}")
        arms = ("freeze32", "freeze512", "adapt32", "adapt512")
        observed = sum(all(row[f"{a}_{clock}_observed"] == "True" for a in arms) for row in paired)
        if observed != int(s["all_four_observed"]):
            raise ValueError(f"interaction observed-count mismatch for {clock}")
        measures = [("frozen_width_advance", f"frozen_{clock}_advance"),
                    ("adaptive_width_advance", f"adaptive_{clock}_advance"),
                    ("adaptive_minus_frozen", f"interaction_{clock}")]
        for total, per_block in measures:
            if not n or not np.isclose(float(s[total]), np.mean([float(r[per_block]) for r in paired]),
                                       rtol=0, atol=1e-10):
                raise ValueError(f"interaction summary/paired value mismatch for {clock}/{total}")
        if not np.isclose(float(s["adaptive_minus_frozen"]),
                          float(s["adaptive_width_advance"]) - float(s["frozen_width_advance"])):
            raise ValueError(f"interaction sign mismatch for {clock}")
        body.append([label, f"{n}/{s['n_planned']}", f"{observed}/{n}",
                     f"{float(s['frozen_width_advance']):.1f}", f"{float(s['adaptive_width_advance']):.1f}",
                     paired_cell(s["adaptive_minus_frozen"], s["simultaneous_lo"], s["simultaneous_hi"], places=1)])
    write_tex(path, "lrrrrc", ["Clock", "Blocks", r"\shortstack{All four\\observed}",
                               r"\shortstack{Frozen width\\advance}", r"\shortstack{Adaptive width\\advance}",
                               r"\shortstack{Adaptive minus\\frozen}"], body)


def rare_clock_bounds(e: Evidence, path: Path, h: int) -> None:
    labels = {"P1_ordinary": "Primary ordinary", "P2_frozen": "Primary frozen extra",
              "prime31_ordinary": "Prime 31 ordinary", "prime31_frozen": "Prime 31 frozen extra",
              "density60_ordinary": "60\\% ordinary", "density60_frozen": "60\\% frozen extra",
              "gain_ordinary": "Gain ordinary", "nodecay_ordinary": "Zero-decay ordinary"}
    target = e.endpoint(h)
    body = []
    for r in rows(e.tables / "incidence_contrasts.csv"):
        if (r["contrast"] not in labels or (r["horizon"], r["threshold_pct"], r["persistence"]) != target
                or r["event"] not in ("fit", "held") or not r.get("absence_mean_abs_clock_bound95")):
            continue
        n = int(r["n_paired"])
        if not n or any(int(r[k]) for k in ("left_only", "right_only", "both")) or n != int(r["neither"]):
            raise ValueError("the no-event bound must use nonempty blocks with neither arm crossing")
        pol = 100 * required_number(r, "rate_either_upper95")
        t = required_number(r, "absence_mean_abs_clock_bound95")
        body.append([labels[r["contrast"]], {"fit": "Fit", "held": "Held-out"}[r["event"]],
                     f"0/{n}", f"{pol:.1f}", f"{t:.0f}"])
    if body:
        write_tex(path, "llrrr", ["Contrast", "Clock", r"\shortstack{Either\\arm event}",
                                   r"\shortstack{Rate upper\\bound (\%)}", r"\shortstack{Absolute mean\\bound (updates)}"], body)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--analysis", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    e = Evidence(args.analysis, args.config)
    h = e.regimes["primary"]["horizon"]
    mechanism_figure(e, args.output / "hybrid-readouts.pdf", h)
    early_mechanism(e, args.output / "hybrid-early-diagnostics.tex", h)
    if (e.tables / "diagnostic_arm_summaries.csv").exists():
        readout_comparison(e, args.output / "hybrid-readout-gaps.tex", h)
    endpoint_sensitivity(e, args.output / "endpoints.tex", h)
    transpose_accuracy(e, args.output / "transpose-accuracy.tex", h)
    modifiers(e, args.output / "modifier-effects.tex", h)
    if (e.tables / "scope_changes.csv").exists():
        scope_changes(e, args.output / "scope-changes.tex", h)
    if (e.tables / "hybrid_interaction.csv").exists():
        hybrid_interaction(e, args.output / "hybrid-interaction.tex", h)
    rare_clock_bounds(e, args.output / "rare-clock-bounds.tex", h)


if __name__ == "__main__":
    main()
