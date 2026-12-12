"""Render checked C2 gap-matching and pivotal-order-statistic results."""

import argparse
from collections import Counter
from fractions import Fraction as F
import gzip
import json
from pathlib import Path

import matplotlib as mpl
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
import numpy as np

from paired_display import TEXT
from primary_exhibits import CLASS_MAP, COHORTS, PANELS, pp, read_keys
from transitions import paired_transition_counts, write_transition_table

LABELS = {"mean_advantage": "Mean\nonly", "median_advantage": "Median\nonly", "reversal": "Reversal"}


def read_order(path):
    records = {}
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            key = (row["rule"], row["id"])
            if key in records:
                raise ValueError(f"duplicate order-statistic case: {key!r}")
            records[key] = row
    return records


def check_summary(summary, counts):
    exact = {(CLASS_MAP[r["observed"]], CLASS_MAP[r["matched"]]): r["n"] for r in summary["transitions"]}
    if len(exact) != len(summary["transitions"]) or {k: v for k, v in counts.full.items() if v} != exact:
        raise ValueError("case-level transition table does not match analysis summary")
    if counts.n_full != summary["n"]:
        raise ValueError("transition table denominator does not match summary")


def load_panel(results: Path, panel: str):
    primary = read_keys(results / f"primary/{panel}-cases.jsonl.gz")
    path = results / "mechanism"
    cases = read_keys(path / f"{panel}-mechanism-cases.jsonl.gz")
    order = read_order(path / f"{panel}-order-cases.jsonl.gz")
    summary = json.loads((path / f"{panel}-mechanism.json").read_text(encoding="utf-8"))
    if summary["panel"] != panel or summary["cap_model"] != "absolute" or summary["margin_pp"] != 0.1:
        raise ValueError("unexpected mechanism snapshot or settings")
    if primary.keys() != cases.keys():
        raise ValueError("C2 must preserve the exact primary paired target set")
    for key, case in cases.items():
        if case["observed_class"] != primary[key]["class"] or case["near_top"] != primary[key]["near_top"]:
            raise ValueError(f"observed class or frozen stratum changed: {key}")
    subset = {r["cohort"]: r for r in summary["subsets"]}
    out = {}
    for cohort in COHORTS:
        records = {k: r for k, r in cases.items() if cohort == "full" or r["near_top"]}
        observed = {k: CLASS_MAP[r["observed_class"]] for k, r in records.items()}
        matched = {k: CLASS_MAP[r["matched_shortfall"]["class"]] for k, r in records.items()}
        attainable = {k for k, r in records.items() if not (r["matched_shortfall"]["ceiling_median"] or
                                                           any(primary[k]["ceiling"].values()))}
        counts = paired_transition_counts(observed, matched, attainable)
        check_summary(subset[cohort], counts)
        out[cohort] = {"counts": counts, "summary": subset[cohort]}
    # Exact target intersection for ordinary/lower median (not quartile), on the full rivalry field.
    for cohort in COHORTS:
        common = {k: primary[k] for rule, k in order if rule == "lower_median" and k in primary and
                  (cohort == "full" or primary[k]["near_top"])}
        if any(order["lower_median", k]["near_top"] != r["near_top"] for k, r in common.items()):
            raise ValueError("lower-median join changed frozen rank scope")
        top = {k for k, r in common.items() if r["near_top"]}
        out[cohort]["lower"] = paired_transition_counts(
            {k: CLASS_MAP[r["class"]] for k, r in common.items()},
            {k: CLASS_MAP[order["lower_median", k]["class"]] for k in common}, top)
    return out


def mechanism_figure(values, out: Path):
    with mpl.rc_context({"font.family": "DejaVu Sans", "font.size": 9.5,
                         "text.color": TEXT, "pdf.fonttype": 42, "savefig.bbox": None}):
        fig = Figure(figsize=(5.5, 2.35))
        FigureCanvasAgg(fig)
        fig.text(0.02, 0.955, "How the frontier class changes when gaps are matched", va="center", fontweight="bold")
        for i, (key, obj) in enumerate(values.items()):
            counts = obj["full"]["counts"]
            if counts.n_retained != counts.n_full or any(n for (a, b), n in counts.full.items() if a not in LABELS or b not in LABELS):
                raise ValueError("figure omits classes or unattainable cases now present; revise layout")
            left = (0.207, 0.603)[i]
            ax = fig.add_axes((left, 0.295, 0.366, 0.47))
            mat = np.array([[counts.full[a, b] for b in LABELS] for a in LABELS])
            totals = mat.sum(axis=1, keepdims=True)
            shares = np.divide(mat, totals, where=totals != 0, out=np.zeros(mat.shape, dtype=float))
            for (r, c), n in np.ndenumerate(mat):
                color = mpl.colormaps["Blues"](shares[r, c] / 2.1)
                ax.add_patch(Rectangle((c - 0.5, r - 0.5), 1, 1, linewidth=0, facecolor=color))
                ax.text(c, r, f"{n:,}", va="center", ha="center", fontweight="bold" if r != c and n else "normal")
            ax.set_xlim(-0.5, len(LABELS) - 0.5)
            ax.set_ylim(len(LABELS) - 0.5, -0.5)
            ax.set_xticks(range(len(LABELS)), LABELS.values())
            ax.set_yticks(range(len(LABELS)), LABELS.values())
            ax.set_xticks(np.arange(len(LABELS) - 1) + 0.5, minor=True)
            ax.set_yticks(np.arange(len(LABELS) - 1) + 0.5, minor=True)
            ax.grid(which="minor", color="#b4bbbf", linewidth=0.6)
            ax.tick_params(which="both", length=0, labelleft=i == 0, pad=3)
            for spine in ax.spines.values():
                spine.set_color("#818990")
                spine.set_linewidth(0.65)
            fig.text(left + 0.183, 0.819, f"{PANELS[key]}  |  n={counts.n_full:,}", fontweight="bold", ha="center")
        fig.text(0.037, 0.53, "Observed first place", ha="center", va="center", rotation=90)
        fig.text(0.59, 0.08, "Equal aggregate improvement (not first place)", ha="center")
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out, format="pdf", metadata={"CreationDate": None, "ModDate": None})


def orders_table(values, out):
    e = r" \\"
    lines = [r"% Requires booktabs. Center at natural size.", r"\begingroup\small\setlength{\tabcolsep}{3pt}",
             r"\begin{tabular}{@{}lrrrrrrrr@{}}", r"\toprule",
             r"& & \multicolumn{2}{c}{Median onset} & & \multicolumn{2}{c}{Mean alone} & & " + e,
             r"\cmidrule(lr){3-4}\cmidrule(lr){6-7}",
             r"Comparator & $n$ & $K$ & $c_Q$ (pp) & $Q$ alone & Narrower & Lower cap & Reversal & Gain sum (pp)" + e]
    for key, obj in values.items():
        for cohort, data in obj.items():
            lines.extend([r"\midrule", rf"\multicolumn{{9}}{{@{{}}l}}{{\textbf{{{PANELS[key]}}}, {COHORTS[cohort].lower()}}}" + e])
            for row in data["summary"]["order_statistics"]:
                if row["comparison_cohort"] != "comparison_pair":
                    continue
                line = [row["rule"].replace("_", " ").capitalize(), f"{row['n']:,}",
                        pp(str(row["first_support"]["median"])) if row["first_support"]["median"] is not None else "--",
                        pp(str(row["depth_pp"]["median"])) if row["depth_pp"]["median"] is not None else "--",
                        f"{row['q_only_onset']:,}", f"{row['smaller_width_mean']:,}", f"{row['lower_cap_mean']:,}",
                        f"{row['counts']['reversal']:,}",
                        pp(str(row["minimum_total_gain_sum_pp"]["median"])) if row["minimum_total_gain_sum_pp"]["median"] is not None else "--"]
                lines.append(" & ".join(line) + e)
    lines.extend([r"\bottomrule", r"\end{tabular}%", r"\endgroup", ""])
    out.write_text("\n".join(lines), encoding="utf-8")


def gap_table(values, out):
    e = r" \\"
    lines = [r"% Requires booktabs. Center at natural size.", r"\begingroup\small\setlength{\tabcolsep}{3pt}",
             r"\begin{tabular}{@{}lrrrrrr@{}}", r"\toprule",
             r"& & \multicolumn{2}{c}{Median gap (pp)} & \multicolumn{2}{c}{Median onset budget} & " + e,
             r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}",
             r"Cohort & $n$ & Mean & Median & Tasks & Cap (pp) & Mean also wins" + e]
    for key, obj in values.items():
        lines.extend([r"\midrule", rf"\multicolumn{{7}}{{@{{}}l}}{{\textbf{{{PANELS[key]}}}}}" + e])
        for cohort, data in obj.items():
            d = data["summary"]
            row = [COHORTS[cohort], f"{d['n']:,}",
                   *[pp(str(d['paired_gap_pp'][r]['median'])) for r in ('mean','median')],
                   pp(str(d["median_first_support"]["median"])),
                   pp(str(d["median_depth_at_first_support_pp"]["median"])),
                   f"{d['mean_feasible_at_median_onset']:,}"]
            lines.append(" & ".join(row) + e)
    lines.extend([r"\bottomrule", r"\end{tabular}%", r"\endgroup", ""])
    out.write_text("\n".join(lines), encoding="utf-8")


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--results", type=Path, default=Path("analysis/results"))
    a.add_argument("--out", type=Path, default=Path("exhibits"))
    cfg = a.parse_args()
    values = {k: load_panel(cfg.results, k) for k in PANELS}
    mechanism_figure(values, cfg.out / "figures/mechanism.pdf")
    table_dir = cfg.out / "tables"
    table_dir.mkdir(parents=True, exist_ok=True)
    write_transition_table({f"{PANELS[k]}, {COHORTS[c].lower()}": v["counts"] for k, r in values.items() for c, v in r.items()},
                           table_dir / "matched-transitions.tex")
    write_transition_table({PANELS["hf"]: values["hf"]["full"]["lower"]}, table_dir / "lower-median-transitions.tex",
                           retained_label="near-top")
    orders_table(values, table_dir / "order-statistics.tex")
    gap_table(values, table_dir / "observed-gaps.tex")


if __name__ == "__main__":
    main()
