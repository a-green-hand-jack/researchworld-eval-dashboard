"""Style and PDF output for 5.5-inch NeurIPS result displays."""

from pathlib import Path
from tempfile import NamedTemporaryFile

from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from check_figure_text import audit

WIDTH_IN = 5.5
MIN_TEX_PT = 8.0

RC = {
    "font.family": "DejaVu Sans",
    "font.size": 8.5,
    "axes.titlesize": 9.0,
    "axes.titleweight": "bold",
    "axes.labelsize": 8.5,
    "axes.spines.right": False,
    "axes.spines.top": False,
    "axes.linewidth": 0.6,
    "axes.axisbelow": True,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "xtick.major.size": 2.2,
    "ytick.major.size": 2.2,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "grid.color": "#d7dbe0",
    "grid.linewidth": 0.5,
    "legend.fontsize": 8.5,
    "legend.frameon": False,
    "legend.handlelength": 2.2,
    "legend.columnspacing": 1.35,
    "lines.linewidth": 1.25,
    "lines.markersize": 4.3,
    "pdf.fonttype": 42,
    "pdf.use14corefonts": False,
    "savefig.transparent": False,
}

# Shape and dash encoding are intentionally redundant with hue.
METHODS = {
    "group_tail": dict(label="GroupTail", color="#005b8c", marker="o", linestyle="-"),
    "pooled": dict(label="Pooled", color="#a33c00", marker="s", linestyle="--"),
    "uniform": dict(label="Uniform", color="#444444", marker="^", linestyle=":"),
    "coverage": dict(label="Coverage-first", color="#006752", marker="D", linestyle="-."),
}


def method_legend(order: list[str]) -> list[Line2D]:
    return [Line2D([], [], **METHODS[method]) for method in order]


def save_figure(figure: Figure, path: Path) -> None:
    """Write an uncropped, embedded-text PDF after a physical-size check."""
    if abs(figure.get_figwidth() - WIDTH_IN) > 1e-6:
        raise ValueError(f"expected figure width {WIDTH_IN} in")
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(suffix=".pdf", dir=path.parent, delete=False) as fp:
        tmp = Path(fp.name)
    try:
        figure.savefig(tmp, format="pdf", metadata={"CreationDate": None, "ModDate": None})
        smallest, width, _, problems = audit(tmp, WIDTH_IN * 72.27, MIN_TEX_PT)
        if problems:
            raise ValueError(f"{path}: {', '.join(problems)}")
        # Never replace the reference artifact on a failed render.
        tmp.chmod(0o644)
        tmp.replace(path)
        print(f"{path}: min {smallest:.2f} TeX pt at {width:.2f} TeX pt width")
    finally:
        tmp.unlink(missing_ok=True)
