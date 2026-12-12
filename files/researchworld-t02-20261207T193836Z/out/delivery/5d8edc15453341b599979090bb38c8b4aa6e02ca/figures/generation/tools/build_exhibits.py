#!/usr/bin/env python3
"""Regenerate measured exhibits from the locked analysis snapshot, offline.

From the release root: python3 -m figures.generation.tools.build_exhibits \
    --root . --out /empty/staging

Outputs PDFs, TeX table bodies and numeric/placement handoff facts. No fixture or
pilot input is accepted by the production entry point. Never builds the paper.
"""

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from statistics import fmean, median

import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, MaxNLocator, PercentFormatter

from .clock_marks import FAILURE_TYPES, PAIR_STATES, detection_points, fork_shift_marks
from .display_input import ARMS, EVENT_STATES, NATIVE, Snapshot, bool_field, float_or_none, int_or_none, load_json, same, sha
from .render_contrast_table import render, row_cells
from .scope_tables import main_coverage, supplementary_scope
from .verify_exhibits import LABEL_ASSET, expected_path


COLORS = {"N": "#20242b", "M": "#08668e", "W": "#a23f15", "B0": "#5a4983", "BF": "#20745c"}
STYLES = {"N": "-", "M": (0, (5, 2)), "W": (0, (1, 1.5))}
MARKERS = {"N": "o", "M": "s", "W": "D"}
STYLE = {
    "font.family": "DejaVu Sans", "font.size": 9, "axes.labelsize": 9,
    "axes.titlesize": 9.5, "axes.titleweight": "bold", "pdf.fonttype": 42,
    "pdf.use14corefonts": False, "axes.spines.top": False, "axes.spines.right": False,
    "axes.linewidth": 0.6, "figure.facecolor": "white", "legend.frameon": False,
}


def json_out(path, data, **kw):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False, **kw) + "\n", encoding="utf-8")


class Marks:
    # The typed CSV doubles as an exact plot ledger. x and source are additional
    # audit columns not interpreted by the bundled statistical checker.
    fields = ("panel", "series", "point", "snapshot", "status", "estimate", "lower", "upper",
              "interval", "scope", "level", "n_independent", "n_eligible", "n_evaluated", "n_events", "x", "source", "disposition")

    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.panels = {}
        self.rows = []

    def series(self, panel, name, ax, population, unit, rows, *, quantity="estimate",
               contrast="none", support, method="none", interval="none", scope="none", level=None):
        lo, hi = ax.get_ylim()
        spec = dict(y_min=float(lo), y_max=float(hi), population=population, unit=unit,
                    independent_unit="assigned random seed block", series={})
        record = self.panels.setdefault(panel, spec)
        same((record["y_min"], record["y_max"], record["unit"]), (lo, hi, unit), f"{panel}: consistent axes")
        if name in record["series"]:
            raise ValueError(f"repeated mark series {panel}/{name}")
        points = []
        for row in rows:
            point = str(row["point"])
            points.append(point)
            fixed = dict(panel=panel, series=name, point=point, snapshot=self.snapshot)
            if row["status"] == "measured":
                fixed.update(interval=interval, scope=scope, level=level)
            self.rows.append(row | fixed)
        record["series"][name] = dict(quantity=quantity, contrast=contrast, support=support, interval=interval,
                                       scope=scope, level=level, method=method, points=points)

    def write(self, out):
        with (out / "points.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, self.fields)
            w.writeheader()
            w.writerows(self.rows)
        json_out(out / "panels.json", dict(snapshot=self.snapshot, panels=self.panels))


def row(point, x, value, eligible, evaluated, source, *, edges=None, events=None, absent="failed", disposition=None):
    return dict(point=point, x=x, estimate=value, lower=edges[0] if edges is not None else None,
                upper=edges[1] if edges is not None else None, n_independent=evaluated, n_eligible=eligible,
                n_evaluated=evaluated, n_events=events, status="measured" if value is not None else absent,
                source=source, disposition=disposition)


def export(fig, path):
    # Do not crop: TeX places the 396-bp media box at full column width.
    fig.savefig(path, metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)


def format_updates(x):
    return f"{x/1000:g}k" if x >= 1000 else f"{x:g}"


def xlabel_updates(ax):
    ax.xaxis.set_major_locator(MaxNLocator(4, integer=True))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: format_updates(x)))
    ax.set_xlabel("Optimizer updates")


def spread_ids(ids, span=.2):
    ordered = sorted(ids)
    return {block: (span * (2 * i / (len(ordered) - 1) - 1) if len(ordered) > 1 else 0.)
            for i, block in enumerate(ordered)}


def native_figure(p, out, marks):
    fig = plt.figure(figsize=(5.5, 4.1))
    gs = fig.add_gridspec(2, 2, left=.15, right=.945, bottom=.14, top=.86, wspace=.24, hspace=.68)
    axs = [fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])]
    wait_ax = fig.add_subplot(gs[1, :])
    widths = p.cfg["widths"]
    labels = [f"{width} ch. ({p.summary['parameter_counts'][arm]:,})" for arm, width in zip(NATIVE, widths, strict=True)]
    handles = [Line2D([], [], color=COLORS[a], linestyle=STYLES[a], lw=1.6) for a in NATIVE]
    fig.legend(handles, labels, loc="upper center", ncol=3, fontsize=9, handlelength=1.6,
               columnspacing=.75, handletextpad=.45)
    event_facts = {}
    all_fit = [p.endpoint(b, arm, "F") for b in p.by_id for arm in NATIVE]
    fit_end = p.horizon
    if all(e.state == "detected" for e in all_fit):
        end = max(e.at for e in all_fit) + 2*p.cfg["cadence"]
        if end <= p.horizon/4:
            fit_end = end  # Only the flat 100% tail is omitted; no censor/detection is cropped.
    for j, (clock, tag, title, ax) in enumerate(zip(("F", "G"), ("a", "b"), ("Train fit", "Held-out generalization"), axs, strict=True)):
        end = fit_end if clock == "F" else p.horizon
        ax.set(xlim=(0, end), ylim=(-.028, 1.028), yticks=(0, .5, 1.0))
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        ax.grid(axis="y", linewidth=.45, color=".85")
        ax.set_title(f"{tag}  {title}", loc="left")
        xlabel_updates(ax)
        if j == 0:
            ax.set_ylabel("Recorded detections")
        else:
            ax.tick_params(axis="y", labelleft=False)
        fact = event_facts[clock] = {}
        for arm, lw in zip(NATIVE, (2.5, 1.8, 1.27), strict=True):
            events = {block: p.endpoint(block, arm, clock) for block in p.by_id}
            points, states = detection_points(events, p.grid, p.horizon)
            fact[arm] = states
            rendered = [row(str(t), t, count / p.n, p.n, p.n, f"{p.src}:{arm}_{clock}@<={t}", events=count)
                        for t, count in points if t <= end]
            ax.step([v["x"] for v in rendered], [v["estimate"] for v in rendered], where="post",
                    color=COLORS[arm], linestyle=STYLES[arm], lw=lw)
            marks.series(f"native.{clock}", arm, ax, p.population, "fraction of assigned seed blocks", rendered,
                         quantity="rate", support=f"recorded detections divided by {p.n} assigned blocks; unresolved records remain in denominator")
    wait_ax.set(xlim=(-.53, 2.53), ylim=(-.04, 1.04), yticks=(0, .5, 1.), xticks=range(3),
                ylabel="Restricted waiting")
    wait_ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    wait_ax.grid(axis="y", linewidth=.45, color=".85")
    wait_ax.set_title("c  Restricted post-fit waiting", loc="left")
    xticklabels, wait_facts = [], {}
    for j, (arm, width) in enumerate(zip(NATIVE, widths, strict=True)):
        x_offset = spread_ids(p.by_id, span=.28)
        values = [row(block, j+x_offset[block], float_or_none(r[f"{arm}_L"]), 1, int(r[f"{arm}_L"] != ""),
                      f"{p.src}:{block}:{arm}_L", disposition=r.get(f"{arm}_state")) for block, r in p.by_id.items()]
        known = [v for v in values if v["status"] == "measured"]
        n = len(known)
        xticklabels.append(f"{width} channels\n{n}/{p.n} known")
        wait_facts[arm] = dict(observed=n, assigned=p.n)
        if known:
            wait_ax.scatter([v["x"] for v in known], [v["estimate"] for v in known], s=6,
                            color=COLORS[arm], marker=MARKERS[arm], alpha=.37, linewidths=0)
            avg = fmean(v["estimate"] for v in known)
            wait_ax.hlines(avg, j-.32, j+.32, color=COLORS[arm], linewidth=1.7)
            values.append(row("mean", j, avg, p.n, n, f"{p.src}:{arm}_L known mean"))
            same(round(avg, 12), round(p.summary["mean_capped_clocks"][arm]["L"], 12), f"{arm} waiting mean")
        marks.series("native.wait", arm, wait_ax, p.population, "fraction of H", values,
                     support=f"{n}/{p.n} known capped pairs of F/G endpoints; horizontal line is mean of known L, not an interval")
    wait_ax.set_xticks(range(3), xticklabels)
    export(fig, out / "native-clocks.pdf")
    return dict(panels=["native.F", "native.G", "native.wait"], n=p.n, tested_stride=p.cfg["cadence"],
                H=p.horizon, train_axis_end=fit_end, population=p.population, recorded_events=event_facts, waiting=wait_facts,
                params=p.summary["parameter_counts"], event_states=p.summary["event_states"],
                wait_glyph="one dot per known block, horizontally spread by seed ID (no time displacement); line is known-block mean")


def fork_figure(p, out, marks):
    fig, axs = plt.subplots(2, 1, figsize=(5.5, 4.25), gridspec_kw={"height_ratios": [1.3, .85]})
    fig.subplots_adjust(left=.15, right=.955, bottom=.21, top=.91, hspace=.79)
    ax, room = axs
    H = p.horizon
    narrow = {b: p.endpoint(b, "N", "G") for b in p.by_id}
    expanded = {b: p.endpoint(b, "BF", "G") for b in p.by_id if p.usable_fork(b)}
    invalid = sorted(narrow.keys() - expanded.keys())
    bymark, unknown = fork_shift_marks({b: narrow[b] for b in expanded}, expanded, H) if expanded else ({}, {})
    if sum(map(len, bymark.values())) + sum(map(len, unknown.values())) + len(invalid) != p.n:
        raise ValueError("fork display must cover all assignments")
    indices = {key: j for j, key in enumerate(PAIR_STATES)}
    by_state = Counter()
    marks_by_id = {}
    offsets = {state: spread_ids([b for (n, bf, _), ids in bymark.items() if (n, bf) == state for b in ids], span=.26)
               for state in PAIR_STATES}
    for (n, bf, updates), ids in bymark.items():
        index = indices[(n, bf)]
        for b in ids:
            y = updates / H
            matches = float_or_none(p.by_id[b]["fork_G"])
            same(round(y, 12), round(matches, 12), f"block {b}: BF−N sign and capped clock")
            marks_by_id[b] = row(b, index+offsets[n, bf][b], y, 1, 1, f"{p.src}:{b}:fork_G")
        by_state[(n, bf)] += len(ids)
    for state, index in indices.items():
        relevant = [marks_by_id[b] for b in offsets[state]]
        ax.scatter([r["x"] for r in relevant], [r["estimate"] for r in relevant],
                   color=COLORS["BF"], marker=["o", "^", "v", "s"][index], s=8, alpha=.51, linewidths=0, zorder=3)
    why_unknown = {b: ("producer_failure" if "producer_failure" in states else "numerical_failure")
                   for states, ids in unknown.items() for b in ids}
    why_unknown.update({b: "invalid_fork" for b in invalid})
    for b in p.by_id.keys() - marks_by_id.keys():
        same(p.by_id[b]["fork_G"], "", f"block {b}: absent fork contrast")
        marks_by_id[b] = row(b, None, None, 1, 0, f"{p.src}:{b}:fork_G", disposition=why_unknown[b])
    counts = [by_state[key] for key in PAIR_STATES]
    changes = [d/H for _, _, d in bymark] + [0.]
    lo, hi = min(-.06, min(changes)-.06), max(.06, max(changes)+.06)
    ax.set(xlim=(-.58, 3.58), ylim=(lo, hi), ylabel="Shift / horizon")
    ax.axhline(0, color=".4", lw=.75, ls="--")
    ax.yaxis.set_major_locator(MaxNLocator(5))
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0 if hi-lo >= .2 else 1))
    ax.set_xticks(range(4), [f"{k}\n$n$={c}" for k, c in zip(("Both detect", "N capped", "BF capped", "Both capped"), counts, strict=True)])
    ax.set_title("a  Paired held-out clock shifts (BF − N)", loc="left")
    marks.series("fork.shift", "BF_minus_N", ax, p.population, "fraction of H", [marks_by_id[b] for b in p.by_id],
                 contrast="fit-triggered widening (BF) minus N continuation, on capped G", support=f"{sum(counts)}/{p.n} valid observed capped pairs; invalid and unresolved not plotted as zero")
    reported = p.summary["opportunity"]
    same(len(invalid), reported["n_invalid_attached"], "invalid attached count")
    same(sum(counts), p.summary["effects"]["fork_G"]["n_known"], "known fork pairs")
    same(sum(bool_field(r["A"]) for r in p.by_id.values()), reported["n_opportunity"], "fork opportunity")
    same(sum(bool_field(r["V"]) for r in p.by_id.values()), reported["n_verified_active"], "fork activity")
    same(dict(Counter(r["fork_policy_state"] for r in p.by_id.values())), reported["policy_states"], "fork policy states")
    positions = (("plus", 0), ("minus", 1))
    room_records = defaultdict(list)
    for sign, x in positions:
        c = [float_or_none(r[f"C_{sign}"]) for r in p.by_id.values()]
        vc = [float_or_none(r[f"VC_{sign}"]) for r in p.by_id.values()]
        # Pair C and V by block before forming the all-assigned lower summary.
        for r, headroom, joint in zip(p.by_id.values(), c, vc, strict=True):
            same(joint, headroom if bool_field(r["V"]) else 0., f"block {r['block']}: verified {sign} headroom")
        a, v = (sum(z or 0. for z in series) / p.n for series in (c, vc))
        same(round(v, 12), round(reported[f"mean_VC_{sign}_lower_missing_as_zero"], 12), f"{sign} active headroom lower mean")
        for series, xx, y, vals in (("available", x-.15, a, c), ("verified_active", x+.15, v, vc)):
            room_records[series].append(row(sign, xx, y, p.n, p.n, f"{p.src}:{sign}/{series} sum known / all assigned"))
            room.bar(xx, y, width=.26, color="white" if series == "available" else COLORS["BF"],
                     edgecolor=COLORS["BF"], hatch="///" if series == "available" else None, linewidth=.7)
    room.set(title="", ylabel="Headroom / horizon", ylim=(0, max(.16, max(r["estimate"] for rows in room_records.values() for r in rows) * 1.37)),
             xlim=(-.65, 1.65))
    room.set_xticks([0, 1], ["Delay possible", "Advance possible"])
    room.set_title("b  Headroom on the same seed blocks", loc="left")
    room.yaxis.set_major_locator(MaxNLocator(4))
    room.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    room.legend([mpl.patches.Patch(facecolor="white", edgecolor=COLORS["BF"], hatch="///"),
                 mpl.patches.Patch(facecolor=COLORS["BF"])], ["All", "Verified active"],
                loc="upper center", ncol=2, handletextpad=.45, borderaxespad=.1)
    for series, records in room_records.items():
        marks.series("fork.headroom", series, room, p.population, "fraction of H", records,
                     support=f"lower mean over all {p.n} assigned seed blocks; unknown headroom contributes zero only in this lower-bound calculation")
    policy = reported["policy_states"]
    nop = policy.get("no_fit_noop", 0) + policy.get("fit_at_cap_noop", 0)
    already = policy.get("G_already_detected_at_attach", 0)
    checks = [int(r["fork_n_assessed"]) for r in p.by_id.values()]
    kept = sum(int(r["fork_n_train_retained"]) for r in p.by_id.values())
    failure_counts = Counter(why_unknown.values())
    if failure_counts:
        fig.set_figheight(4.46)
        fig.subplots_adjust(bottom=.24)
        fig.text(.15, .114, f"Unresolved: {failure_counts['invalid_fork']} invalid fork · "
                 f"{failure_counts['producer_failure']} producer · {failure_counts['numerical_failure']} numerical",
                 ha="left", va="center")
    fig.text(.15, .077 if failure_counts else .087,
             f"{reported['n_opportunity']}/{p.n} waiting · {reported['n_verified_active']}/{p.n} verified active · "
             f"{p.n-sum(counts)}/{p.n} shift unresolved", ha="left", va="center")
    note = f"{nop} no-ops · {already} already detected · {kept:,}/{sum(checks):,} fit checks pass"
    if not sum(checks):
        note = f"{nop} no-ops · {already} already detected · fit retention unassessed"
    fig.text(.15, .039, note, ha="left", va="center")
    export(fig, out / "fit-triggered-width.pdf")
    return dict(panels=["fork.shift", "fork.headroom"], population=p.population, n=p.n, paired_known=sum(counts),
                pair_states={f"N={n},BF={bf}": by_state[(n, bf)] for n, bf in PAIR_STATES},
                unresolved_endpoint_pairs={f"N={n},BF={bf}": list(v) for (n, bf), v in unknown.items()},
                unresolved_shift_disposition=why_unknown, invalid=invalid,
                opportunity=reported, fit_retention=dict(n_assessed_blocks=sum(v > 0 for v in checks),
                n_assessed_checkpoints=sum(checks), n_retained_checkpoints=kept),
                headroom_glyph="hatching: lower mean available headroom; solid: lower mean verified-active contribution on same blocks; both divide by all assigned",
                shift_glyph="one dot per valid capped pair, horizontally spread by seed ID within censoring state (no time displacement); positive means larger capped G")


def clock_context(p, out):
    """B0 near the matched comparison; raw state counts, not a formal test."""
    groups = ("N", "M", "W", "B0", "BF")
    stages = ("delayed", "quick_or_tie", "G_before_F", "F_only", "G_without_F", "neither",
              *(f"event_unknown_{kind}" for kind in FAILURE_TYPES))
    body = [r"\begingroup\setlength{\tabcolsep}{3.5pt}", r"\begin{tabular}{@{}lrrr@{\quad}rrrrrr@{\quad}rrr@{}}", r"\toprule",
            r"& \multicolumn{3}{c}{Mean, \% of $H$} & \multicolumn{6}{c}{Known states} & \multicolumn{3}{c}{Unresolved} \\",
            r"Arm & $F^*$ & $G^*$ & $L$ & Delay & Quick & $G<F$ & $F$ only & $G$ only & Neither & Num. & Prod. & Inv. \\", r"\midrule"]
    rows = {}
    for arm in groups:
        states = p.summary["event_states"][arm]
        counts = [states.get(k, 0) for k in stages]
        same(sum(counts), p.n, f"{arm}: exhaustive context counts")
        stats, supports = [], []
        for clock in ("Fcap", "Gcap", "L"):
            values = [float_or_none(r[f"{arm}_{clock}"]) for r in p.by_id.values()]
            n = sum(v is not None for v in values)
            estimate = p.summary["mean_capped_clocks"][arm][clock]
            if estimate is None:
                stats.append("--")
            else:
                stats.append(f"{100 * estimate / (1 if clock == 'L' else p.horizon):.1f}")
            supports.append(n)
        rows[arm] = dict(stats=stats, supports=supports, event_counts=dict(zip(stages, counts)))
        body.append(" & ".join([arm, *stats, *map(str, counts)]) + r" \\")
    (out / "clock-context.tex").write_text("\n".join([*body, r"\bottomrule", r"\end{tabular}", r"\endgroup", ""]), encoding="utf-8")
    return dict(n=p.n, rows=rows, population=p.population,
                semantics="Descriptive means over known values, not paired comparison; for invalid BF, only the verified prefix supplies these observations. Delay and Quick are both detected with G>=F, Delay requires G−F≥0.05H. Unknown event states Num., Prod., Inv. distinguish numerical failure, terminal producer failure and invalid fork. No unknown is a censor at H.")


def transition_table(p, out):
    """Check onset/sharpness separately from the waiting measure."""
    body = [r"\begin{tabular}{@{}lrrrr@{}}", r"\toprule",
            r"Arm & $G_{10}$ & $G_{90}$ & Both & $G_{90}-G_{10}$ (updates) \\", r"\midrule"]
    summary = {}
    for arm in ARMS:
        pairs = [(int_or_none(r[f"{arm}_G10"]), int_or_none(r[f"{arm}_G90"])) for r in p.by_id.values()]
        delays = [hi - lo for lo, hi in pairs if hi is not None and lo is not None]
        if any(d < 0 for d in delays) or any(a is None and b is not None for a, b in pairs):
            raise ValueError(f"{arm}: nested accuracy thresholds in wrong order")
        hits = [sum(z[i] is not None for z in pairs) for i in range(2)]
        descr = (median(delays), min(delays), max(delays)) if delays else None
        formatted = f"{descr[0]:g} [{descr[1]}, {descr[2]}]" if descr else "Undefined"
        body.append(" & ".join([arm, *(f"{n}/{p.n}" for n in (*hits, len(delays))), formatted]) + r" \\")
        summary[arm] = dict(hits=hits, n_both=len(delays), conditional_median_and_range=descr)
    (out / "transition-duration.tex").write_text("\n".join([*body, r"\bottomrule", r"\end{tabular}", ""]), encoding="utf-8")
    return dict(n=p.n, population=p.population, rows=summary,
                conditioning="Observed sustained detections only for durations; missing/censored runs remain in displayed denominators. Range is descriptive, not CI.")


def table(snap, out):
    from decimal import Decimal
    ledger = json.loads(snap.ledger_path.read_text(encoding="utf-8"), parse_float=Decimal)
    ledger = main_coverage(ledger, snap)
    (out / "primary-contrasts.tex").write_text(render(ledger), encoding="utf-8")
    json_out(out / "primary-contrast-ledger.json", ledger, default=float)
    common = snap.summary["coverage_common_support"]
    return dict(rows={r["key"]: dict(cells=row_cells(r), source=r["source_key"], interval=r["interval"] and
                                     (r["interval"] | {"level": float(r["interval"]["level"]) if r["interval"]["level"] else None})) for r in ledger["rows"]},
                primary_population=snap.primary.population, higher_population=snap.coverage.population,
                coverage_overlap_n=len(common["block_ids"]), coverage_common_support=common,
                margin=snap.primary.summary["delta"], primary_decisions=snap.primary.summary["clock_decisions"],
                fork_policy=snap.primary.summary["opportunity"],
                native_early_fit_dominance=snap.primary.summary["native_early_fit_dominance"])


def readout_clock_order(panel, records):
    """Describe assay timing relative to *observed* first G, not capped G*."""
    counts = dict(after_detection=0, at_detection=0, before_detection=0,
                  no_recorded_detection=0, unknown=0)
    for b, r in records.items():
        detection = panel.endpoint(b, "BF", "G")
        u = int(r["update"])
        if detection.state == "detected":
            key = ("after_detection" if u > detection.at else
                   "at_detection" if u == detection.at else "before_detection")
        elif detection.state == "censored":
            key = "no_recorded_detection"
        else:
            key = "unknown"
        counts[key] += 1
    return dict(assessed=len(records), **counts)


def readout_figure(snap, out, marks):
    """Intervals are read verbatim from diagnostics; scores share block and checkpoint keys."""
    sec = load_json(snap.input("analysis/results/secondary.json"))
    same(sec["plan_sha256"], snap.plan_sha, "secondary analysis plan hash")
    p = snap.primary
    diag = [r for r in sec["readout"] if r["panel"] == p.name and r["arm"] == "BF"]
    if not diag:
        return dict(status="no scored BF diagnostic triples in primary", source="analysis/results/secondary.json")
    # Audit that every summary record is conditional on the correctly keyed raw matched pairs.
    with snap.input("analysis/results/readout_pairs.csv").open(encoding="utf-8", newline="") as f:
        contributors = defaultdict(dict)
        for r in csv.DictReader(f):
            if (r["panel"], r["arm"]) != (p.name, "BF"):
                continue
            b, age, scope = int(r["block"]), int(r["newborn_age"]), r["scope"]
            if b in contributors[scope, age] or not bool_field(p.by_id[b]["fork_valid"]):
                raise ValueError(f"invalid BF diagnostic triple {b}/{scope}/{age}")
            same(int(r["update"]), int(p.by_id[b]["N_F"]) + age, f"{b}: same-checkpoint diagnostics age")
            same(int(r["denominator"]), int(p.by_id[b]["n_train" if scope == "train" else "n_holdout"]) if scope != "all" else p.cfg["prime"]**2,
                 f"{b}: same-scope readout denominator")
            contributors[scope, age][b] = r
    # Follow grok.diagnostics.readout_grid rather than inferring eligibility
    # from scored cases. An entirely unsupported age keeps a 0 count and gap.
    cadence = p.cfg["cadence"]
    ages = sorted({((p.horizon * pct + 100 * cadence - 1) // (100 * cadence)) * cadence
                   for pct in (5, 10, 25, 50)})
    if any(r["newborn_age"] not in ages for r in diag):
        raise ValueError("readout age differs from upstream checkpoint contract")
    groups = {(r["scope"], r["newborn_age"]): r for r in diag}
    same(len(groups), len(diag), "unique readout summary key")
    same(groups.keys(), contributors.keys(), "matched readout summary/detail keys")
    fig, axs = plt.subplots(1, 2, figsize=(5.5, 2.75))
    fig.subplots_adjust(left=.155, right=.956, bottom=.235, top=.78, wspace=.59)
    names = ("full_vs_old", "old_vs_N", "full_vs_N")
    readable = ("Full − old only", "Old only − N", "Full − N")
    colors = ("#08668e", "#a23f15", "#20242b")
    shapes = ("o", "s", "D")
    fig.legend([Line2D([], [], marker=m, color=c, lw=0, ms=5) for c, m in zip(colors, shapes)], readable,
               loc="upper center", ncol=3, columnspacing=.9, handletextpad=.38)
    for j, (ax, scope, metric, scale, ylabel) in enumerate(zip(axs, ("holdout", "train"), ("acc", "margin"),
                                                               (100., 1.), ("Accuracy shift (pp)", "Margin shift (logits)"), strict=True)):
        ax.set_title(("a  Held-out pairs", "b  Training pairs")[j], loc="left")
        ax.set(xlabel="Updates after attachment", ylabel=ylabel)
        ax.axhline(0, lw=.7, ls="--", color=".5")
        ax.yaxis.set_major_locator(MaxNLocator(5))
        # Discrete age positions (often unequally spaced in updates) and a fixed
        # within-age offset to identify the three effects; not a time series fit.
        by_series = {}
        for k, (key, color, shape) in enumerate(zip(names, colors, shapes, strict=True)):
            records = []
            for i, age in enumerate(ages):
                name = key + "_" + metric
                q = groups.get((scope, age), {}).get(name)
                n = len(contributors.get((scope, age), {}))
                same(n, q["n"] if q else 0, f"{scope}/{age}/{name} support")
                x = i + (k-1) * .16
                field = f"analysis/results/secondary.json:{scope}/{age}/{name}"
                if not q or q["mean"] is None:
                    records.append(row(age, x, None, p.n, 0, field, absent="no_support"))
                else:
                    y = scale*q["mean"]
                    values = [float(r[name]) for r in contributors[scope, age].values()]
                    same(round(q["mean"], 12), round(fmean(values), 12), field)
                    interval = q["pointwise_t95"]
                    edges = tuple(scale * v for v in interval) if interval is not None else None
                    ax.scatter(x, y, marker=shape, c=color, s=20, zorder=3)
                    if edges is not None:
                        ax.vlines(x, *edges, color=color, linewidth=1)
                    records.append(row(age, x, y, p.n, n, field, edges=edges))
            by_series[key] = records
        ax.margins(y=.11, x=.11)
        ax.set_xlim(-.52, len(ages)-.48)
        for key, records in by_series.items():
            # A single observed block has no t interval; keep its point in the
            # figure but register a separate interval convention in the ledger.
            ci = [r for r in records if r["lower"] is not None or r["status"] != "measured"]
            single = [r for r in records if r not in ci]
            for suffix, rs, kw in (("ci", ci, dict(interval="ci", scope="pointwise", level=.95, method=sec["interval"])),
                                   ("single", single, {})):
                if rs:
                    marks.series(f"readout.{scope}", f"{key}_{suffix}", ax, p.population, ylabel, rs,
                                 contrast=readable[names.index(key)], support="valid BF same-block, same-update score triples conditional on availability; actual n by age", **kw)
        counts = [len(contributors.get((scope, age), {})) for age in ages]
        ax.set_xticks(range(len(ages)), [f"{format_updates(age)}\n({n})" for age, n in zip(ages, counts, strict=True)])
    export(fig, out / "readout-scope.pdf")
    return dict(status="rendered", panels=["readout.holdout", "readout.train"], population=p.population,
                contrasts=readable, uncertainty=sec["interval"], glyph="Unclamped segments are 95% intervals; some are smaller than their markers; exact endpoints in points.csv.",
                x_axis="discrete ages since fork; count of matched seed blocks in parentheses",
                relative_to_first_G_source="readout_pairs.csv:update joined to primary_blocks.csv:BF_G by panel and block (strict order; never BF_Gcap)",
                relative_to_first_G={f"{s}/{age}": readout_clock_order(p, rows)
                                     for (s, age), rows in contributors.items()},
                keyed_contributors={f"{s}/{age}": sorted(b) for (s, age), b in contributors.items()})


def build(root, out):
    if out.exists() and any(out.iterdir()):
        raise ValueError("--out must be a clean staging directory")
    snap = Snapshot(root)
    out.mkdir(parents=True, exist_ok=True)
    marks = Marks(snap.summary_sha)
    with mpl.rc_context(STYLE):
        facts = {
            "fig:native-clocks": native_figure(snap.primary, out, marks),
            "fig:fit-triggered-width": fork_figure(snap.primary, out, marks),
            "tab:primary-contrasts": table(snap, out),
            "tab:clock-context": clock_context(snap.primary, out),
            "tab:transition-duration": transition_table(snap.primary, out),
            "tab:scope-checks": supplementary_scope(snap, out),
            "fig:readout-scope": readout_figure(snap, out, marks),
        }
    marks.write(out)
    json_out(out / "caption-facts.json", dict(snapshot=snap.summary_sha, exhibits=facts))
    output_hashes = {p.name: sha(p) for p in sorted(out.iterdir())}
    locations = {label: str(expected_path(name)) for label, name in LABEL_ASSET.items() if name in output_hashes}
    json_out(out / "source-receipt.json", dict(snapshot=snap.summary_sha, plan_sha256=snap.plan_sha, inputs=snap.inputs,
             output_sha256=output_hashes, exhibit_assets=locations, matplotlib=mpl.__version__, native_width_bp=396))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    build(args.root, args.out)


if __name__ == "__main__":
    main()
