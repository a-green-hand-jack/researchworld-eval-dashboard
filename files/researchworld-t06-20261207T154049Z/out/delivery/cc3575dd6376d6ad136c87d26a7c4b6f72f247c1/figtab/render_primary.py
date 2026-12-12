#!/usr/bin/env python3
"""Render the core fixed-schedule exhibits from a keyed result projection."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from math import isfinite
from pathlib import Path
import os
import subprocess

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.text import Text
from matplotlib.ticker import MaxNLocator, FuncFormatter


BOARDS = {
    "arena": "Chatbot Arena",
    "mt_expert": "MT-Bench experts",
    "mt_gpt4": "MT-Bench GPT-4",
    "nba_2014": "NBA 2014 season",
    "nba_2015": "NBA 2015 season",
}
VERDICT = {
    "exposed": "Witnessed",
    "protected": "No overtake (cert.)",
    "strict": "Lead preserved",
    "unresolved": "Unresolved",
    "baseline_ambiguous": "Clean lead ambiguous",
}
MATCH_DECISION = {
    "expert_larger": "Materially larger expert radius",
    "gpt4_larger": "Materially larger GPT-4 radius",
    "small": "Bounded within the margin",
    "unresolved": "Unresolved",
    "undefined": "Clean lead ambiguous",
}
ABSENT = {"missing", "failed", "not_run", "not_applicable", "no_support", "timeout"}
INK = "#242b34"
BLUE = "#124b79"
GRAY = "#58616d"
LINE = "#d6dbe1"
BAND = "#dddddd"
PDF_META = {"CreationDate": None, "ModDate": None, "Creator": "render_primary.py"}
PGF_LITERAL = {
    "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
    "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
    "\\": r"\textbackslash{}", "·": r"\textperiodcentered{}", "−": r"\ensuremath{-}",
    "∞": r"\ensuremath{\infty}", "±": r"\ensuremath{\pm}", "–": r"\textendash{}", "—": r"\textemdash{}",
}


def pgf_pdf(fig, path):
    for text in fig.findobj(match=Text):
        text.set_text("".join(PGF_LITERAL.get(ch, ch) for ch in text.get_text()))
    # Fix build time only for the standalone artwork compiler so two release
    # regenerations give identical assets. The paper uses the system build.
    keys = {"SOURCE_DATE_EPOCH": "0", "FORCE_SOURCE_DATE": "1"}
    saved = {key: os.environ.get(key) for key in keys}
    try:
        os.environ.update(keys)
        fig.savefig(path, backend="pgf", metadata=PDF_META)
    finally:
        for key, value in saved.items():
            if value is None:
                del os.environ[key]
            else:
                os.environ[key] = value


def font_report(out, names):
    checks = []
    for name in names:
        report = subprocess.run(["pdffonts", name], cwd=out, check=True, capture_output=True, text=True).stdout
        fonts = report.splitlines()[2:]
        require(fonts and all(" Type 1 " in f and f.split()[-5] == "yes" for f in fonts),
                f"{name}: ICML requires every font to be embedded Type 1")
        checks.append(f"{name}:\n{report}")
    (out / "font-check.txt").write_text("\n".join(checks), encoding="utf-8")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integer(x):
    return type(x) is int


def count(x):
    return integer(x) and x >= 0


def number(x):
    return type(x) in (int, float) and isfinite(x)


def safe_key(x):
    return isinstance(x, str) and bool(x.strip())


def write_json(path: Path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def validate_radius(radius, where, n):
    require(safe_key(radius["source_key"]), f"{where}: missing radius source key")
    lo, hi = radius["lower"], radius["upper"]
    if radius["status"] == "baseline_ambiguous":
        require(lo is None and hi is None, f"{where}: undefined radius has endpoints")
    else:
        require(radius["status"] == "defined" and integer(lo) and lo >= 1,
                f"{where}: defined radius requires a positive integer lower endpoint")
        # If all N edits were ruled out, the next-count lower statement is N+1;
        # it can never be a finite verified witness cost.
        require(lo <= n + 1 and (hi is None or (integer(hi) and lo <= hi <= n)),
                f"{where}: incompatible edit counts")
    if hi is None:
        require(safe_key(radius["reason"]), f"{where}: missing reason for absent upper endpoint")


def validate_board(board, key):
    n, cap = board["eligible"], board["cap"]
    require(integer(n) and n > 0 and integer(cap) and cap == n // 100,
            f"{key}: 1% cap is floor(eligible / 100)")
    require(safe_key(board["source_key"]) and safe_key(board["unit"]), f"{key}: missing board provenance or unit")
    radius = board["radius"]
    validate_radius(radius, key, n)
    verdict = board["targeted"]
    require(verdict in VERDICT, f"{key}: unknown targeted verdict")
    require((verdict == "baseline_ambiguous") == (radius["status"] == "baseline_ambiguous"),
            f"{key}: inconsistent clean-lead status")
    if verdict != "baseline_ambiguous":
        implied = ("protected" if cap < radius["lower"] else
                   "exposed" if radius["upper"] is not None and radius["upper"] <= cap else "unresolved")
        require(("protected" if verdict == "strict" else verdict) == implied,
                f"{key}: 1% verdict inconsistent with verified radius endpoints")
    tie = board.get("exact_tie_at_cap")
    require(tie is None or type(tie) is bool, f"{key}: exact tie flag must be true, false, or not established")
    require(not tie or verdict not in ("strict", "baseline_ambiguous"),
            f"{key}: exact tie witness contradicts strict preservation or lacks guarded baseline")
    if "display_label" in board:
        require(safe_key(board["display_label"]), f"{key}: empty display label")

    risk = board["uniform"]
    require(safe_key(risk["source_key"]), f"{key}: missing uniform source key")
    require(verdict != "baseline_ambiguous" or risk["status"] != "measured",
            f"{key}: random leader-overtake risk undefined without a guarded clean leader")
    if risk["status"] != "measured":
        require(risk["status"] in ABSENT and safe_key(risk["reason"]), f"{key}: missing risk status/reason")
        require(all(risk[k] is None for k in ("confirmed", "unknown", "adjusted_lower", "adjusted_upper")),
                f"{key}: unavailable uniform risk cannot have point values")
        return
    draws, drawn, confirmed, unknown = (risk[k] for k in ("planned", "drawn", "confirmed", "unknown"))
    require(cap > 0 and all(count(a) for a in (draws, drawn, confirmed, unknown))
            and draws == 1200 and 0 < drawn <= draws and draws - drawn <= unknown <= draws - confirmed,
            f"{key}: expected 1,200 planned nonzero-cap draws, with undrawn slots counted as unknown")
    lower, upper = risk["adjusted_lower"], risk["adjusted_upper"]
    require(lower is None or (number(lower) and 0 <= lower <= confirmed / draws),
            f"{key}: invalid lower random-risk limit")
    require(upper is None or (number(upper) and (confirmed + unknown) / draws <= upper <= 1),
            f"{key}: invalid upper random-risk limit")
    if lower is None or upper is None:
        require(safe_key(risk["reason"]), f"{key}: absent adjusted limit lacks reason")


def derive_difference(expert, judge, margin):
    if any(r["status"] != "defined" for r in (expert, judge)):
        return None, None, "undefined"
    lower = None if judge["upper"] is None else expert["lower"] - judge["upper"]
    upper = None if expert["upper"] is None else expert["upper"] - judge["lower"]
    if lower is not None and lower > margin:
        return lower, upper, "expert_larger"
    if upper is not None and upper < -margin:
        return lower, upper, "gpt4_larger"
    if lower is not None and upper is not None and -margin <= lower <= upper <= margin:
        return lower, upper, "small"
    return lower, upper, "unresolved"


def validate(bundle):
    require(bundle["schema"] == 1 and safe_key(bundle["snapshot"]), "unrecognized projection schema or missing snapshot")
    boards = bundle["boards"]
    require(set(boards) == set(BOARDS), "unexpected or missing primary board IDs")
    for key, board in boards.items():
        validate_board(board, key)
    risk_meta = bundle["uniform_method"]
    require(risk_meta["one_sided_level"] == 0.99 and safe_key(risk_meta["method"]),
            "headlines require per-board level 1−.05/5, even for missing/ineligible boards")
    require(risk_meta["decision_threshold"] == 0.05, "risk threshold differs from display contract")
    matched = bundle["matched"]
    require(safe_key(matched["source_key"]), "missing matched comparison key")
    n, margin = matched["eligible"], matched["margin"]
    require(integer(n) and n > 0 and integer(margin) and margin == n // 200
            and all(boards[k]["eligible"] == n for k in ("mt_expert", "mt_gpt4")),
            "matched N/margin not compatible with the two primary boards")
    for key in ("mt_expert", "mt_gpt4"):
        roles = matched["entrants"][key]
        for role in ("leader", "best_witnessed", "least_certified"):
            require(roles[role] is None or safe_key(roles[role]), f"{key}: invalid {role} label")
    e, g = (boards[k]["radius"] for k in ("mt_expert", "mt_gpt4"))
    shown = (matched["lower"], matched["upper"], matched["decision"])
    require(all(x is None or integer(x) for x in shown[:2]) and derive_difference(e, g, margin) == shown,
            "stored signed match bracket or rule differs from integer endpoint arithmetic")


class Ledger:
    HEADERS = "panel series point snapshot status estimate lower upper interval scope level n_independent n_eligible n_evaluated n_events source_key".split()

    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.panels = {}
        self.rows = []

    def panel(self, key, ax, unit, population, independent_unit):
        # The checker names the value-axis limits y_min/y_max. Our numeric axis is x.
        lo, hi = ax.get_xlim()
        self.panels[key] = dict(unit=unit, population=population, independent_unit=independent_unit,
                                numeric_axis="x", y_min=lo, y_max=hi, series={})

    def series(self, panel, name, points, *, quantity="reference", contrast="none", support,
               interval="none", scope="none", level=None, method="none"):
        self.panels[panel]["series"][name] = dict(points=list(points), quantity=quantity, contrast=contrast,
                                                  support=support, interval=interval, scope=scope,
                                                  level=level, method=method)

    def row(self, panel, series, point, source_key, value=None, *, status="missing", **facts):
        row = dict(panel=panel, series=series, point=point, snapshot=self.snapshot,
                   source_key=source_key, status=status)
        if value is not None:
            row.update({k: self.panels[panel]["series"][series][k] for k in ("interval", "scope", "level")})
            row.update(status="measured", estimate=value)
        row.update(facts)
        self.rows.append(row)

    def write(self, out):
        with (out / "primary-points.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=self.HEADERS)
            w.writeheader()
            w.writerows(self.rows)
        write_json(out / "primary-panels.json", dict(snapshot=self.snapshot, panels=self.panels))


def setup_axis(ax, label, ticks=5, *, integer_ticks=False):
    ax.xaxis.set_major_locator(MaxNLocator(nbins=ticks, integer=integer_ticks, min_n_ticks=3))
    if not integer_ticks:
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:.3g}"))
    ax.set_xlabel(label, labelpad=3)
    ax.tick_params(axis="x", length=2.5, width=0.65, pad=3, color=GRAY)
    ax.yaxis.set_visible(False)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRAY)
    ax.spines["bottom"].set_linewidth(0.65)


def row_text(ax, y, text, *, x=0.02, **kwargs):
    ax.text(x, y, text, transform=ax.get_yaxis_transform(), va="center", **kwargs)


def rails(axes, y_bottom, y_top):
    for ax in axes:
        ax.set_ylim(y_bottom, y_top)
        for y in range(1, int(y_top) + 1):
            ax.axhline(y - 0.5, color=LINE, lw=0.55, zorder=0)


def bracket_label(lo, hi, *, undefined=False):
    if undefined:
        return "Undefined"
    if lo is None and hi is None:
        return "No finite endpoints"
    if lo == hi:
        return f"{lo:,}".replace("-", "−")
    lstr = "−∞" if lo is None else f"{lo:,}".replace("-", "−")
    hstr = "+∞" if hi is None else f"{hi:,}".replace("-", "−")
    return f"{'(' if lo is None else '['}{lstr}, {hstr}{')' if hi is None else ']'}"


def draw_bracket(ax, y, lo, hi, status, color=BLUE):
    """Finite bars are inclusive; arrows are missing endpoints, never tested caps."""
    if lo is None and hi is None:
        row_text(ax, y, status, color=GRAY)
        return
    if lo == hi:
        ax.plot(lo, y, "D", ms=5.0, color=color, zorder=4)
        return
    left, right = ax.get_xlim()
    if lo is not None and hi is not None:
        ax.plot([lo, hi], [y, y], color=color, lw=1.7, solid_capstyle="butt", zorder=3)
    else:
        base = lo if hi is None else hi
        direction = 1 if hi is None else -1
        to = base + direction * 0.103 * (right - left)
        ax.annotate("", xy=(to, y), xytext=(base, y),
                    arrowprops=dict(arrowstyle="-|>", lw=1.25, color=color, shrinkA=0, shrinkB=0,
                                    mutation_scale=8), annotation_clip=False)
    finite = [x for x in (lo, hi) if x is not None]
    ax.plot(finite, [y] * len(finite), "|", color=color, ms=8, mew=1.25, zorder=4)


def level_values(boards):
    return [100 * v / b["eligible"] for b in boards.values() for v in
            (b["radius"]["lower"], b["radius"]["upper"]) if v is not None]


def fmt_percent(fraction):
    return f"{100 * fraction:.4f}".rstrip("0").rstrip(".") + "%"


def risk_decision(risk, threshold):
    if risk["status"] != "measured":
        return "unavailable"
    if risk["adjusted_upper"] is not None and risk["adjusted_upper"] < threshold:
        return "below"
    if risk["adjusted_lower"] is not None and risk["adjusted_lower"] >= threshold:
        return "at_or_above"
    return "unresolved"


def draw_boards(bundle, out, ledger, width):
    boards = bundle["boards"]
    risk_meta = bundle["uniform_method"]
    fig, (meta_ax, rad_ax, risk_ax) = plt.subplots(1, 3, figsize=(width, 2.97),
                                                  gridspec_kw={"width_ratios": [1.35, 1.87, 2]})
    fig.subplots_adjust(left=.015, right=.978, bottom=.184, top=.884, wspace=.17)
    rails((meta_ax, rad_ax, risk_ax), -0.5, 4.5)
    meta_ax.set_axis_off()
    meta_ax.set_title("Observed board", loc="left", pad=8, fontweight="bold")
    rad_ax.set_title("A   Strict-overtake radius", loc="left", pad=8, fontweight="bold")
    risk_ax.set_title("B   Uniform-edit risk", loc="left", pad=8, fontweight="bold")
    setup_axis(rad_ax, "Eligible outcomes edited (%)")
    setup_axis(risk_ax, "Chance of strict overtake (%)")
    show = max(level_values(boards), default=1.)
    rad_ax.set_xlim(-0.025 * show, 1.19 * show)
    rad_ax.xaxis.set_major_locator(MaxNLocator(nbins=5, prune="lower", min_n_ticks=3))
    threshold = 100 * risk_meta["decision_threshold"]
    risk_right = max([threshold] + [100 * v for b in boards.values() if b["uniform"]["status"] == "measured"
                                  for v in ((b["uniform"]["confirmed"] + b["uniform"]["unknown"]) / b["uniform"]["planned"],
                                            b["uniform"]["adjusted_upper"], b["uniform"]["adjusted_lower"]) if v is not None])
    risk_ax.set_xlim(-0.031 * risk_right, min(101., 1.14 * risk_right))
    risk_ax.xaxis.set_major_locator(MaxNLocator(nbins=5, prune="lower", min_n_ticks=3))
    risk_ax.axvline(threshold, color=GRAY, lw=0.8, linestyle=(0, (3, 2)), zorder=1)
    risk_ax.text(threshold, 4.55, f"{threshold:g}%", ha="center", va="bottom", color=GRAY)

    ledger.panel("board_radius", rad_ax, "% eligible outcomes edited", "five primary observed boards",
                 "none; deterministic endpoints conditional on each board")
    ledger.panel("uniform_cap", risk_ax, "% probability of strict overtake", "same primary boards, exactly floor(N/100) edits",
                 "uniform edit draw, conditional on fixed observed board")
    for side in ("lower", "upper"):
        ledger.series("board_radius", side, BOARDS,
                      support="deterministic integer endpoints scaled by exact eligible board N")
    for series in ("confirmed", "possible"):
        ledger.series("uniform_cap", series, BOARDS, quantity="estimate",
                      support="all planned slots, even if not drawn; confirmed or confirmed plus unknown divided by planned, then in percent")
    for side in ("lower", "upper"):
        ledger.series("uniform_cap", f"adjusted_{side}", BOARDS, quantity="estimate",
                      support="all planned draws; confirmed events for lower, confirmed plus unknown for upper",
                      interval=f"{side}_ci", scope="pointwise", level=risk_meta["one_sided_level"],
                      method=risk_meta["method"] + "; adjusted for its own family, not a joint two-sided confidence band")
    ledger.series("uniform_cap", "risk_threshold", ["threshold"], support="fixed 5% reference; no sampling units")
    ledger.row("uniform_cap", "risk_threshold", "threshold", "uniform_method/decision_threshold", threshold)

    for i, (key, label) in enumerate(BOARDS.items()):
        y = 4 - i
        board = boards[key]
        n, cap, radius = (board[k] for k in ("eligible", "cap", "radius"))
        row_text(meta_ax, y + .25, board.get("display_label", label), x=0, fontweight="bold")
        row_text(meta_ax, y - .01, f"N = {n:,}", x=0, color=GRAY)
        row_text(meta_ax, y - .28, f"Cap {cap:,} ({fmt_percent(cap/n)})", x=0, color=GRAY)
        lo, hi = (None if radius[k] is None else 100 * radius[k] / n for k in ("lower", "upper"))
        for side, value in (("lower", lo), ("upper", hi)):
            ledger.row("board_radius", side, key, radius["source_key"], value,
                       status="not_applicable" if lo is None else "missing")
        verdict = VERDICT[board["targeted"]]
        draw_bracket(rad_ax, y + .26, lo, hi, verdict)
        if lo is not None:
            rv = bracket_label(radius["lower"], radius["upper"])
            row_text(rad_ax, y - .03, f"{rv} edits", color=GRAY)
            if board.get("exact_tie_at_cap"):
                verdict += "; exact tie"
            row_text(rad_ax, y - .29, verdict, color=GRAY)

        uniform = board["uniform"]
        if uniform["status"] != "measured":
            for series in ("confirmed", "possible", "adjusted_lower", "adjusted_upper"):
                ledger.row("uniform_cap", series, key, uniform["source_key"], status=uniform["status"],
                           n_eligible=uniform["planned"], n_evaluated=0 if uniform["status"] == "no_support" else None)
            label = "No random draws at zero cap" if cap == 0 else uniform["status"].replace("_", " ").capitalize()
            row_text(risk_ax, y + .14, label, color=GRAY,
                     bbox=dict(facecolor="white", edgecolor="none", pad=.28))
            continue
        d, u, m = (uniform[k] for k in ("confirmed", "unknown", "planned"))
        observed = 100 * d / m, 100 * (d + u) / m
        for series, value in zip(("confirmed", "possible"), observed):
            ledger.row("uniform_cap", series, key, uniform["source_key"], value,
                       n_eligible=m, n_evaluated=m, n_independent=uniform["drawn"])
        risk_ax.plot(observed, [y + .12] * 2, "o-", color=INK, markersize=3.4, lw=2.0, zorder=4)
        for side, marker, estimate, shift in zip(("lower", "upper"), (">", "<"), observed, (-.06, .30)):
            series = f"adjusted_{side}"
            value = uniform[series]
            if value is not None:
                risk_ax.plot(100 * value, y + shift, marker=marker, ms=5.0, mfc="white", mec=BLUE,
                             mew=0.9, linestyle="none", zorder=5)
                ledger.row("uniform_cap", series, key, uniform["source_key"], estimate,
                           **{side: 100 * value}, n_eligible=m, n_evaluated=m, n_independent=uniform["drawn"])
            else:
                ledger.row("uniform_cap", series, key, uniform["source_key"], n_eligible=m, n_evaluated=m)
        row_text(risk_ax, y - .29, f"D={d:,} · U={u:,} · {m:,} draws", color=GRAY,
                 bbox=dict(facecolor="white", edgecolor="none", pad=.28))
    pgf_pdf(fig, out / "radius-noise.pdf")
    plt.close(fig)


def draw_matched(bundle, out, ledger, width):
    matched = bundle["matched"]
    boards = bundle["boards"]
    e, g = boards["mt_expert"]["radius"], boards["mt_gpt4"]["radius"]
    lo, hi = matched["lower"], matched["upper"]
    margin, n = matched["margin"], matched["eligible"]
    fig, (label_ax, ax) = plt.subplots(1, 2, figsize=(width, 2.55), gridspec_kw={"width_ratios": [1.62, 2]})
    fig.subplots_adjust(left=.018, right=.97, bottom=.165, top=.895, wspace=.11)
    rails((label_ax, ax), -.5, 2.5)
    label_ax.set_axis_off()
    label_ax.set_title(f"Same schedule · N={n:,}", loc="left", pad=8, fontweight="bold")
    ax.set_title(f"Materiality: ±{margin:,} edits ({fmt_percent(margin/n)})", loc="left", pad=8, fontweight="bold")
    setup_axis(ax, "Number of outcome edits", integer_ticks=True)
    sizes = [v for v in (-margin, margin, lo, hi, e["lower"], e["upper"], g["lower"], g["upper"]) if v is not None]
    span = max(5., max(sizes) - min(sizes))
    ax.set_xlim(min(sizes) - .16 * span, max(sizes) + .16 * span)
    # Band applies to the signed contrast only; its width is exact, including zero width.
    if margin > 0:
        ax.fill_betweenx([-.025, .40], -margin, margin, facecolor=BAND, zorder=0.5)
    ax.axvline(0, color=GRAY, lw=.8, linestyle=(0, (3, 2)), zorder=1)
    ledger.panel("matched_radius", ax, "outcome edits", "primary matched MT-Bench boards on shared eligible schedule",
                 "none; deterministic endpoints conditional on matched observed boards")
    for side in ("lower", "upper"):
        for group, contrast in (("radius", "none"), ("difference", "expert radius minus GPT-4 radius")):
            ledger.series("matched_radius", f"{group}_{side}", ["mt_expert", "mt_gpt4"] if group == "radius" else ["expert_minus_gpt4"],
                          contrast=contrast, support="integer edits; matching restricts both boards to the same N")
    ledger.series("matched_radius", "references", ["margin_lower", "zero", "margin_upper"],
                  support="fixed materiality margin conditional on shared eligible N")
    for point, value in (("margin_lower", -margin), ("zero", 0), ("margin_upper", margin)):
        ledger.row("matched_radius", "references", point, matched["source_key"], value)
    for y, key, label, span_record in ((2, "mt_expert", "Expert-consensus radius", e), (1, "mt_gpt4", "GPT-4 judge radius", g),
                                       (0, "expert_minus_gpt4", "Expert minus GPT-4", matched)):
        a, b = span_record["lower"], span_record["upper"]
        signed = y == 0
        undefined = matched["decision"] == "undefined" if signed else span_record["status"] != "defined"
        group = "difference" if signed else "radius"
        for side, value in (("lower", a), ("upper", b)):
            ledger.row("matched_radius", f"{group}_{side}", key, span_record["source_key"], value,
                       status="not_applicable" if undefined else "missing")
        row_text(label_ax, y + .33, label, x=0, fontweight="bold")
        if not signed:
            entrants = matched["entrants"][key]
            leader = entrants["leader"]
            row_text(label_ax, y + .105, f"Leader: {leader}" if leader is not None else "No guarded clean leader",
                     x=0, color=GRAY)
            if leader is not None:
                for offset, field, title in ((-.12, "best_witnessed", "Best witness"), (-.345, "least_certified", "Least certified")):
                    row_text(label_ax, y + offset, f"{title}: {entrants[field] or 'None reported'}", x=0, color=GRAY)
        else:
            row_text(label_ax, y + .025, MATCH_DECISION[matched["decision"]], x=0, color=GRAY)
            row_text(label_ax, y - .29, f"One edit: {fmt_percent(1/n)} of eligible outcomes", x=0, color=GRAY)
        note = bracket_label(a, b, undefined=undefined)
        if a is None and b is None:
            row_text(ax, y - .19, note, color=GRAY)
        else:
            draw_bracket(ax, y + .19, a, b, note, color=INK if signed else BLUE)
            row_text(ax, y - .19, note, color=GRAY)
    pgf_pdf(fig, out / "matched-mt.pdf")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, help="normalized primary exhibit projection JSON")
    parser.add_argument("output", type=Path)
    parser.add_argument("--board-width", type=float, default=6.75, help="native board-figure width in inches")
    parser.add_argument("--matched-width", type=float, default=6.75, help="native matched-figure width in inches")
    args = parser.parse_args()
    raw = args.results.read_bytes()
    bundle = json.loads(raw)
    validate(bundle)
    require(all(isfinite(a) and a >= 6.5 for a in (args.board_width, args.matched_width)),
            "aligned panel layouts use an ICML 6.75 in text block; redesign for narrow placement")
    args.output.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(bundle["snapshot"])
    with plt.rc_context({"font.family": "serif", "font.size": 9.1,
                         "axes.titlesize": 9.1, "axes.labelsize": 9.1, "xtick.labelsize": 9.1,
                         "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK,
                         "pgf.texsystem": "pdflatex", "pgf.rcfonts": False,
                         "pgf.preamble": r"\usepackage{times}\usepackage{textcomp}"}):
        draw_boards(bundle, args.output, ledger, args.board_width)
        draw_matched(bundle, args.output, ledger, args.matched_width)
    ledger.write(args.output)
    pdfs = ("radius-noise.pdf", "matched-mt.pdf")
    font_report(args.output, pdfs)
    assets = (*pdfs, "primary-points.csv", "primary-panels.json", "font-check.txt")
    threshold = bundle["uniform_method"]["decision_threshold"]
    verdicts = {}
    for key, board in bundle["boards"].items():
        target = board["targeted"]
        risk = risk_decision(board["uniform"], threshold)
        verdicts[key] = dict(eligible=board["eligible"], cap=board["cap"],
                             achieved_fraction=board["cap"]/board["eligible"], targeted=target, risk=risk,
                             exact_tie_at_cap=board.get("exact_tie_at_cap"),
                             supports_gap=(target == "exposed" and risk == "below"),
                             rules_against_gap=(target in ("strict", "protected") or risk == "at_or_above"))
    adjudication = ("supported" if any(row["supports_gap"] for row in verdicts.values()) else
                    "rule_rejected" if all(row["rules_against_gap"] for row in verdicts.values()) else "inconclusive")
    write_json(args.output / "primary-receipt.json", dict(
        snapshot=bundle["snapshot"], projection_sha256=hashlib.sha256(raw).hexdigest(),
        matplotlib=matplotlib.__version__, widths_in={"board": args.board_width, "matched": args.matched_width},
        file_sha256={p: hashlib.sha256((args.output / p).read_bytes()).hexdigest() for p in assets},
        matched_facts=bundle["matched"], uniform_method=bundle["uniform_method"],
        e2_by_board=verdicts, e2_adjudication=adjudication,
    ))


if __name__ == "__main__":
    main()
