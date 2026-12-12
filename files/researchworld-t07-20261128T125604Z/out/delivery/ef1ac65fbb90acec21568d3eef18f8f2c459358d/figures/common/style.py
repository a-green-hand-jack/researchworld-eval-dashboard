"""Shared figure style: venue geometry, fixed method colours, matplotlib rc.

Venue numbers are read from common/venue.json (from venue-repo);
figures are drawn at their final width and saved at exactly that width (save() fits the
margins instead of cropping with bbox tight), so \\includegraphics[width=\\linewidth]
never rescales the type.
"""
import json, pathlib
import matplotlib as mpl
import matplotlib.pyplot as plt

HERE = pathlib.Path(__file__).parent
VENUE = json.loads((HERE / "venue.json").read_text())
TEXTWIDTH = VENUE["textwidth_in"]
MIN_PT = VENUE["min_pt"]          # smallest text in any figure, in points

# Okabe-Ito (colour-blind safe); one fixed colour/marker per 2x2 cell.
CELLS = {
    "uniform":            dict(label="uniform design, no predictor",      color="#000000", marker="o", ls="-"),
    "uniform+pred":       dict(label="uniform design + source predictor", color="#0072B2", marker="s", ls="--"),
    "informed":           dict(label="source-informed design, no predictor", color="#D55E00", marker="^", ls="-"),
    "informed+pred":      dict(label="source-informed design + predictor", color="#009E73", marker="D", ls="--"),
    "crossfit":           dict(label="uniform design + strict cross-fit predictor", color="#CC79A7", marker="P", ls="-."),
    "published":          dict(label="best published method",             color="#7F7F7F", marker="v", ls=":"),
}
SPLITS = ["random", "top", "family", "size"]          # `group` values of the result files
SPLIT_TITLE = {"random": "random targets", "top": "top-10% targets", "family": "family held out", "size": "$\\geq$30B held out"}
# one fixed colour per method id; the 2x2 cell it fills is in CELL_OF
METHOD_STYLE = {
    "srs/ridge-diff": dict(CELLS["uniform+pred"], name="uniform + ridge difference"),
    "ney/plain":      dict(CELLS["informed"],     name="source-informed (Neyman), no predictor"),
    "ney/ridge-diff": dict(CELLS["informed+pred"], name="source-informed + ridge difference"),
    "cf5/ridge-xf":   dict(CELLS["crossfit"],     name="strict 5-fold cross-fit ridge"),
}


def apply(size_pt=None):
    s = size_pt or max(MIN_PT, 8)
    mpl.rcParams.update({
        "font.family": "serif", "mathtext.fontset": "cm",
        "font.size": s, "axes.labelsize": s, "axes.titlesize": s,
        "xtick.labelsize": MIN_PT, "ytick.labelsize": MIN_PT,
        "legend.fontsize": MIN_PT, "figure.dpi": 150,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.6, "lines.linewidth": 1.3, "lines.markersize": 4,
        "grid.linewidth": 0.4, "grid.color": "#dddddd",
        "pdf.fonttype": 42, "ps.fonttype": 42,
    })


def fig_width(frac=1.0):
    return TEXTWIDTH * frac


def min_font_check(fig):
    """Fail if any text object in fig is below the venue minimum."""
    bad = [(t.get_text(), t.get_fontsize()) for t in fig.findobj(mpl.text.Text)
           if t.get_text().strip() and t.get_fontsize() < MIN_PT - 1e-6]
    if bad:
        raise SystemExit(f"text below {MIN_PT} pt: {bad[:5]}")


def fit_width(fig, pad=0.02, iters=5, tol=0.003):
    """Move the subplot margins until the tight bbox spans [0, W] in x (W = figure width)."""
    W = fig.get_size_inches()[0]
    for _ in range(iters):
        fig.canvas.draw()
        bb = fig.get_tightbbox(fig.canvas.get_renderer())
        dl, dr = pad - bb.x0, (W - pad) - bb.x1
        if abs(dl) < tol and abs(dr) < tol:
            break
        sp = fig.subplotpars
        fig.subplots_adjust(left=sp.left + dl / W, right=sp.right + dr / W)
    return bb


def save(fig, path, fit=True):
    """Save at exactly the figure width; the height is cropped to the content."""
    from matplotlib.transforms import Bbox
    min_font_check(fig)
    W = fig.get_size_inches()[0]
    if fit and fig.axes:
        bb = fit_width(fig)
    else:
        fig.canvas.draw(); bb = fig.get_tightbbox(fig.canvas.get_renderer())
    if bb.x0 < -0.005 or bb.x1 > W + 0.005:
        raise SystemExit(f"{path}: content spans {bb.x0:.2f}..{bb.x1:.2f} in, outside 0..{W:.2f}: move the overflowing artist")
    fig.savefig(path, bbox_inches=Bbox([[0, bb.y0 - 0.02], [W, bb.y1 + 0.02]]))
    print("wrote", path)


# model-based / published methods (F3, F4, T2): fixed once, not reused for a 2x2 cell
MB_STYLE = {
    "none/srcmean": dict(name="source-mean (0 items)",    color="#000000", marker="x", ls=":"),
    "srs/rslearn":  dict(name="random + learn from sources", color="#7B3294", marker="*", ls="-"),
    "srs/irt-mb":   dict(name="IRT predictor (model only)", color="#56B4E9", marker="o", ls="-"),
    "pub/lasso":    dict(name="Lasso (published)",          color="#7F7F7F", marker="v", ls="--"),
    "pub/metalite": dict(name="metabench-lite (published)", color="#444444", marker="<", ls="-."),
    "pub/pirt":     dict(name="pIRT, own fit (published)",  color="#999933", marker=">", ls="--"),
    "pub/dopt":     dict(name="double-optimize (published)", color="#117733", marker="p", ls="-."),
    "pub/anchor":   dict(name="anchor points (published)",  color="#E69F00", marker="h", ls=":"),
    "ney/ridge-mb": dict(name="Neyman design + ridge predictor, no correction", color="#AA4499", marker="X", ls="--"),
}
# published / source-fitted predictors drawn as a light group next to the unbiased cells (F2, F4)
LIGHT = ["pub/lasso", "pub/metalite", "pub/pirt", "pub/dopt", "pub/anchor"]
