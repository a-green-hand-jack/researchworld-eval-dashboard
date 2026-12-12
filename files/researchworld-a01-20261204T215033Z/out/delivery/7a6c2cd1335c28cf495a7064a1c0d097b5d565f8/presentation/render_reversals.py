"""Reversal cohort display and exact measured witness traces."""

from bisect import bisect_right
from itertools import pairwise

from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from read_audit import CAP_POINTS, INF, k_at
from render_primary import STYLE, budget_ticks
from reversal import CATEGORIES, DOMAINS

JOINT_COLOR = "#397A9D"
NEEDS_COLOR = "#E7B670"


def exact_intervals(curves, domain):
    """Constant breadth intervals, inclusive ends in cap-lattice units."""
    upper = domain * CAP_POINTS
    starts = sorted({0, upper + 1} | {x for c in curves for x in c if x <= upper})
    for lo, nxt in pairwise(starts):
        yield lo, nxt - 1, *(k_at(values, lo) for values in curves)


def choose_witness(board, records):
    # One trace per board, chosen by domain then witness type then canonical ID.
    rows = [r for r in records if r.board == board.key and r.mean_less and r.median_less]
    if not rows:
        return None
    return min(rows, key=lambda r: (r.max_cap, r.category != "reversal_joint", r.entrant))


def pick_directions(found, category):
    """A separate exact witnessing cap for each direction, same entrant."""
    chosen = {}
    for rule in ("mean", "median"):
        kinds = ["both_finite"] if category == "reversal_joint" else ["both_finite", "one_unreachable"]
        chosen[rule] = min(found[rule, kind] for kind in kinds if (rule, kind) in found)
    return chosen


def selected_witnesses(boards, records, frontiers, witnesses):
    for b in boards:
        r = choose_witness(b, records)
        if r is None:
            continue
        curves = frontiers[b.key][r.entrant]
        found = witnesses[b.key, r.entrant, r.max_cap]
        selected = pick_directions(found, r.category)
        yield dict(board=b.key, entrant=r.entrant, max_cap=r.max_cap, category=r.category,
                   directions=selected, intervals=list(exact_intervals(curves, r.max_cap)))


def draw_reversals(boards, counts, examples, frontiers, path, *, width_tex_pt, min_type_tex_pt):
    # Style sizes are in PDF bp; width is in TeX pt as in the paper class.
    width = width_tex_pt / 72.27
    font = min_type_tex_pt * (72.0 / 72.27) + 0.25
    height = 3.35
    by_board = {e["board"]: e for e in examples}
    short = {"helm": "HELM MMLU", "openllm": "Open LLM"}
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": font, "pdf.fonttype": 42,
                         "axes.titlesize": font, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.linewidth": 0.65, "axes.labelsize": font, "grid.linewidth": 0.55,
                         "xtick.labelsize": font, "ytick.labelsize": font, "xtick.major.pad": 2.3,
                         "ytick.major.pad": 2.3, "xtick.major.size": 2.0, "ytick.major.size": 2.0}):
        fig = plt.figure(figsize=(width, height))
        fig.text(.01, .964, "A", weight="bold", va="center")
        fig.legend(handles=[Patch(facecolor=JOINT_COLOR, edgecolor="#26516D", label="Both rules feasible"),
                            Patch(facecolor=NEEDS_COLOR, edgecolor="#795B2D", hatch="//",
                                  label="Needs an unreachable witness")],
                   loc="upper center", ncols=2, frameon=False, borderaxespad=.30)
        left, gap, right = .66, .66, .17
        panel_width = (width-left-gap-right)/2
        left_a, gap_a = 1.30, .43
        width_a = (width-left_a-gap_a-right)/2
        fig.text((left_a-.052)/width, 2.85/height, "Cap range\n(displayed points)",
                 ha="right", va="center", multialignment="right")
        for j, b in enumerate(boards):
            x = left_a + j * (width_a + gap_a)
            ax = fig.add_axes((x / width, 2.22 / height, width_a / width, .53 / height))
            ax.set_title(f"{short[b.key]} (n = {len(b.matched)})", fontweight="bold", pad=4)
            ax.set_axisbelow(True)
            ax.grid(axis="x", color="#DDDDDD")
            ax.set(xlim=(0, 121), ylim=(-.5, 1.5), xticks=(0,50,100), yticks=(1,0),
                   yticklabels=("0–20", "0–100") if j == 0 else ("", ""))
            ax.spines["left"].set_visible(False)
            ax.tick_params(axis="y", length=0)
            for row in (r for r in counts if r["board"] == b.key):
                n = row["denominator"]
                y = int(row["max_cap"] == 20)
                a, c = row["reversal_joint"], row["reversal_needs_infeasibility"]
                p, q = 100 * a / n, 100 * c / n
                if a:
                    ax.barh(y, p, height=.53, color=JOINT_COLOR, edgecolor="#26516D", linewidth=.5)
                if c:
                    ax.barh(y, q, left=p, height=.53, color=NEEDS_COLOR, edgecolor="#795B2D",
                            hatch="//", linewidth=.5)
                ax.text(p+q+3, y, f"{a}+{c}", ha="left", va="center", clip_on=False)
        fig.text((left_a + (width-left_a-right)/2)/width, 1.88/height,
                 "Entrants with a reversal (%)", ha="center", va="center")
        fig.text(.01, 1.61/height, "B", weight="bold", va="center")
        fig.legend(handles=[Line2D([0,1], [0,0], color=STYLE[r]["color"],
                                   linestyle=STYLE[r]["linestyle"], linewidth=1.65, label=r.title())
                            for r in ("mean", "median")], loc="upper center",
                   bbox_to_anchor=(.51, 1.76/height), ncols=2, frameon=False, borderaxespad=0)
        for j, b in enumerate(boards):
            x = left + j * (panel_width + gap)
            ax = fig.add_axes((x / width, .37 / height, panel_width / width, .99 / height))
            example = by_board.get(b.key)
            if example is None:
                ax.text(.5, .5, "No reversal on either domain", ha="center", va="center", transform=ax.transAxes)
                ax.set_axis_off()
                continue
            top = b.tasks * 1.19
            depth = example["max_cap"]
            e = example["entrant"]
            curves = frontiers[b.key][e]
            ax.set_axisbelow(True)
            ax.grid(axis="y", color="#DDDDDD")
            ax.set_title(short[b.key] + " witness", pad=3)
            ticks = [k for k in budget_ticks(b.tasks) if k % 2 == 0 or k == b.tasks] if b.tasks <= 6 else budget_ticks(b.tasks)
            ax.set(xlim=(-.013*depth, 1.025*depth), ylim=(-.055*b.tasks, top*1.09),
                   xticks=[0,depth/4,depth/2,3*depth/4,depth], yticks=ticks+[top],
                   yticklabels=[str(k) for k in ticks]+["No win"])
            for rule, values in zip(("mean", "median"), curves, strict=True):
                st = {k: STYLE[rule][k] for k in ("color", "linestyle", "linewidth")}
                breaks = sorted({0, depth*CAP_POINTS} | {t for t in values if t <= depth*CAP_POINTS})
                coords = [(t/CAP_POINTS, k_at(values, t)) for t in breaks]
                finite = [(t,k) for t,k in coords if k != INF]
                if coords[0][1] == INF:
                    ax.plot([0, finite[0][0] if finite else depth], [top, top], **st)
                if finite:
                    ax.step(*zip(*finite), where="post", **st)
                for cap, km, kd in example["directions"].values():
                    val = km if rule == "mean" else kd
                    ax.plot(cap/CAP_POINTS, top if val == INF else val, marker="o" if rule == "mean" else "s",
                            markersize=3.9, markeredgewidth=.85, markerfacecolor="white",
                            color=st["color"], clip_on=False)
        fig.text(.51, .09/height, "Cap (score points)", ha="center", va="center")
        fig.text(.071/width, .85/height, "Minimum tasks", rotation=90, ha="center", va="center")
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        for text in fig.findobj(plt.Text):
            if text.get_visible() and text.get_text():
                bb = text.get_window_extent(renderer)
                if not (fig.bbox.contains(bb.x0, bb.y0) and fig.bbox.contains(bb.x1, bb.y1)):
                    raise ValueError(f"reversal label outside plot: {text.get_text()!r}")
        fig.savefig(path, metadata={"Title": "Exact within-entrant reversals", "CreationDate": None, "ModDate": None})
        plt.close(fig)


def reversal_tabular(boards, counts):
    out = [r"\begin{tabular}{@{}lrrrrrr@{}}", r"\toprule",
           r" & & & & \multicolumn{2}{c}{Reversal} & \\", r"\cmidrule(lr){5-6}",
           r"Board & Cap & \shortstack{Mean\\only} & \shortstack{Median\\only} & \shortstack{Both\\feasible} & \shortstack{Needs\\failure} & \shortstack{Neither\\direction} \\",
           r"\midrule"]
    titles = {"helm": "HELM", "openllm": "Open LLM"}
    for b in boards:
        for i, r in enumerate(x for x in counts if x["board"] == b.key):
            name = f'{titles[b.key]} ($n={r["denominator"]}$)' if i == 0 else ""
            out.append(" & ".join([name, f'0--{r["max_cap"]}', *[str(r[c]) for c in CATEGORIES]]) + r" \\")
    return "\n".join(out + [r"\bottomrule", r"\end{tabular}", ""])


def tex_k(k):
    return r"$\infty$" if k == INF else str(k)


def witnesses_tabular(examples):
    out = [r"\begin{tabular}{@{}llrrrr@{}}", r"\toprule",
           r"Board & Fewer tasks & Cap & Mean $K$ & Median $K$ & Const. cap interval \\", r"\midrule"]
    for e in examples:
        label = "HELM" if e["board"] == "helm" else "Open LLM"
        lows = [row[0] for row in e["intervals"]]
        for r, (cap, km, kd) in e["directions"].items():
            lo, hi, *_ = e["intervals"][bisect_right(lows, cap)-1]
            out.append(f"{label} & {r.title()} & {cap/CAP_POINTS:.4f} & {tex_k(km)} & {tex_k(kd)}"
                       f" & [{lo/CAP_POINTS:.4f}, {hi/CAP_POINTS:.4f}]" + r" \\")
    return "\n".join(out + [r"\bottomrule", r"\end{tabular}", ""])


def helm_pivot_tabular(board, frontiers):
    from statistics import median

    observed = []
    for mean, md in frontiers[board.key].values():
        finite = [k for k, cap in enumerate(md) if cap <= 100*CAP_POINTS]
        if not finite:
            continue
        s = finite[0]
        if len(set(md[s:])) != 1:
            raise ValueError("HELM odd-median frontier has more than one depth threshold")
        observed.append((s, md[s]))
    lines = [r"\begin{tabular}{@{}lrrrr@{}}", r"\toprule",
             r"Cap domain & Reachable & Pivotal breadth & Median depth & Depth range \\", r"\midrule"]
    for d in DOMAINS:
        finite = [(s, a/CAP_POINTS) for s, a in observed if a <= d*CAP_POINTS]
        n = len(finite)
        if not n:
            stats = "--- & --- & ---"
        else:
            s, a = zip(*finite)
            stats = f"{min(s)}--{max(s)} & {median(a):.4f} & {min(a):.4f}--{max(a):.4f}"
        lines.append(f"0--{d} & {n}/{len(board.matched)} & {stats}" + r" \\")
    return "\n".join(lines + [r"\bottomrule", r"\end{tabular}", ""])


def examples_standalone(examples):
    """Exact entrant IDs for figures whose visual space cannot carry long IDs."""
    return "\n".join(f"- {e['board']}: `{e['entrant']}`, 0–{e['max_cap']} score points, `{e['category']}`."
                     for e in examples) + "\n"
