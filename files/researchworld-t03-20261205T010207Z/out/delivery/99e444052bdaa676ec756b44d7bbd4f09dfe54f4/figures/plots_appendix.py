"""Native appendix views of supplied risk sweeps and score-specific margin diagnostics."""

from __future__ import annotations

from math import ceil, floor, log10

from graphics import BP_PER_IN, TEX_PT_PER_IN, check_text_inside, check_text_overlap, plt, print_style, save_pdf
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, PercentFormatter

CURVE_TYPES = {
    "margin": ("#007259", "--", "Raw margin"),
    "maxse": ("#864876", "-.", "Margin / max SE"),
    "contrast": ("#B34500", "-", "Signed contrast"),
}


def risk_grid(curves, fits, caps, output, width_tex_pt, minimum):
    """One page per budget, on common axes; descriptive coordinates only."""
    width_bp = width_tex_pt * BP_PER_IN / TEX_PT_PER_IN
    if len(fits) != 5:
        raise ValueError("The fixed 2-by-3 grid has five fit cells")
    max_risk = max(y for series in curves.values() for _, y in series)
    top = max(.12, ceil(max_risk / .05) * .05)
    ticks = [i * .05 for i in range(ceil(top / .05))] if top <= .25 else [0, .25, .50, .75, 1.0]
    ticks = [t for t in ticks if t <= top]
    output.parent.mkdir(parents=True, exist_ok=True)
    with print_style(minimum) as font_bp, PdfPages(output, metadata={
        "Title": "Descriptive held-out risk-coverage curves", "CreationDate": None, "ModDate": None,
    }) as pdf:
        height_bp = 38.5 * font_bp
        for p in caps:
            fig = plt.figure(figsize=(width_bp / BP_PER_IN, height_bp / BP_PER_IN))
            try:
                left_bp, gap_bp, right_bp = 6.0 * font_bp, 2.8 * font_bp, 1.8 * font_bp
                panel_bp = (width_bp - left_bp - gap_bp - right_bp) / 2
                panel_h = 6.4 * font_bp
                for i, (dataset, model, label) in enumerate(fits):
                    x = left_bp + (i % 2) * (panel_bp + gap_bp)
                    y = (5.5 + (2 - i // 2) * 10.0) * font_bp
                    ax = fig.add_axes([x/width_bp, y/height_bp, panel_bp/width_bp, panel_h/height_bp])
                    ax.set(xlim=(0, 1.02), ylim=(-.028*top, 1.02*top),
                           xticks=[0, .5, 1] if i >= 3 else [],
                           yticks=ticks if i % 2 == 0 else [])
                    ax.set_title(label, pad=4)
                    ax.axhline(.10, color="#777777", linestyle=(0, (2, 4)), linewidth=.85, zorder=1)
                    for key, (color, line, _) in CURVE_TYPES.items():
                        x_data, y_data = zip(*curves[dataset, model, str(p), key])
                        ax.plot(x_data, y_data, color=color, linestyle=line, linewidth=1.2, zorder=2)
                    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
                    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
                    ax.spines["left"].set_bounds(0, top)
                    ax.spines["bottom"].set_bounds(0, 1)
                fig.text(.5, .98, f"{p} antithetic pairs per request", ha="center", va="top")
                fig.text(.038, .51, "Wrong among displays", rotation=90, ha="center", va="center")
                fig.text(.5, .081, "Display coverage (test sweep)", ha="center", va="center")
                handles = [Line2D([], [], color=c, linestyle=st, label=l) for c, st, l in CURVE_TYPES.values()]
                fig.legend(handles=handles, loc="lower center", ncols=3, frameon=False, borderaxespad=.2)
                check_text_overlap(check_text_inside(fig))
                pdf.savefig(fig)
            finally:
                plt.close(fig)


def margin_error(points, output, width_tex_pt, minimum):
    """Plot exact margin against max coordinate error for the locked first run."""
    if not points or any(m <= 0 or e <= 0 for m, e, _ in points):
        raise ValueError("The log diagnostic requires measured, strictly positive margins and errors")
    if any(wrong and err < margin for margin, err, wrong in points):
        raise ValueError("Recheck the signed endpoint before displaying the sufficient region")
    lower = 10.0**floor(log10(min(min(m, e) for m, e, _ in points)))
    upper = 10.0**ceil(log10(max(max(m, e) for m, e, _ in points)))
    width_bp = width_tex_pt * BP_PER_IN / TEX_PT_PER_IN
    with print_style(minimum):
        fig = plt.figure(figsize=(width_bp / BP_PER_IN, 3.05))
        try:
            ax = fig.add_axes([.18, .24, .77, .70])
            ticks = [10.0**k for k in range(round(log10(lower)), round(log10(upper)) + 1)]
            ax.set(xscale="log", yscale="log", xlim=(lower, upper), ylim=(lower, upper), xticks=ticks, yticks=ticks)
            ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}"))
            ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}"))
            ax.fill_between([lower, upper], [lower, lower], [lower, upper], color="#e2f0ed", linewidth=0)
            ax.plot([lower, upper], [lower, upper], color="#666666", linestyle="--", linewidth=1.0)
            for wrong in (False, True):
                pair = [(m, e) for m, e, w in points if bool(w) == wrong]
                if not pair:
                    continue
                x, y = zip(*pair)
                ax.scatter(x, y, label="Wrong reason" if wrong else "Exact signed set", marker="x" if wrong else "o",
                           color="#a43d00" if wrong else "#00669e", s=22 if wrong else 9,
                           linewidths=1.05 if wrong else 0, alpha=1 if wrong else .34, zorder=3 if wrong else 2)
            ax.grid(which="major", color="#dbdbdb", linewidth=.7, zorder=1)
            ax.set_xlabel("Exact sign-and-rank margin (raw score units)")
            ax.set_ylabel("Maximum attribution error\n(raw score units)")
            handles, labels = ax.get_legend_handles_labels()
            fig.legend(handles, labels, frameon=False, ncols=2, loc="lower center", borderaxespad=.20)
            save_pdf(fig, output, "Exact margin versus attribution error, designated run")
        finally:
            plt.close(fig)
