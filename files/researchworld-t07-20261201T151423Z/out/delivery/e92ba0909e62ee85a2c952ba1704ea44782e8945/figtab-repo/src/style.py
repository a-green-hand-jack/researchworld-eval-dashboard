"""Shared figure style: NeurIPS 2026 text width (5.5 in, one column), type >= 7 pt at placed size.

Widths and sizes come from venue-repo#2. Figures are saved at the size they are placed at
(no scaling in LaTeX), with TrueType fonts embedded (no Type 3).
"""
import matplotlib as mpl

TEXT_WIDTH = 5.5  # in; a figure at \linewidth
TICK, LABEL, LEGEND, ANNOT = 8, 9, 8, 7.5  # pt, all >= 7 pt

# Okabe-Ito, colour-blind safe; fixed per group and per method in every figure.
GROUP_COLOR = {"openllm_main": "#0072B2", "helm": "#D55E00", "low_signal": "#7F7F7F"}
GROUP_LABEL = {"openllm_main": "Open-LLM main", "helm": "HELM", "low_signal": "Low-signal (not pooled)"}
GROUP_MARKER = {"openllm_main": "o", "helm": "s", "low_signal": "D"}
GROUP_ORDER = ["openllm_main", "helm", "low_signal"]


def apply():
    mpl.rcParams.update({
        "pdf.fonttype": 42, "ps.fonttype": 42,
        "font.family": "sans-serif", "font.sans-serif": ["Helvetica", "Nimbus Sans", "Arial", "DejaVu Sans"],
        "font.size": TICK, "axes.labelsize": LABEL, "axes.titlesize": LABEL,
        "xtick.labelsize": TICK, "ytick.labelsize": TICK, "legend.fontsize": LEGEND,
        "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
        "axes.spines.top": False, "axes.spines.right": False,
        "lines.linewidth": 1.2, "figure.dpi": 150, "savefig.dpi": 300,
        "savefig.bbox": "standard", "figure.constrained_layout.use": True,
    })
