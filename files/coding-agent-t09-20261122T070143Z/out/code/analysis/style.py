import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
# validated categorical palette (light mode), fixed order
C = dict(blue="#2a78d6", orange="#eb6834", aqua="#1baf7a", yellow="#eda100", magenta="#e87ba4", green="#008300",
         violet="#6250d6", red="#e34948", gray="#6b6a66")
INK, INK2 = "#0b0b0b", "#52514e"
EST_STYLE = {   # estimator -> (label, color, marker, linestyle)
    "dm": ("DM", C["gray"], "x", ":"), "hajek": ("Hajek-full", C["yellow"], "v", ":"), "thr": ("IPW-thr", C["red"], "^", ":"),
    "linf": ("OLS $[z,f]$", C["blue"], "o", "-"), "linc": ("OLS $[z,c]$", C["magenta"], "s", "-"),
    "quad": ("OLS quad", C["orange"], "D", "-"), "twohop": ("OLS 2-hop", C["green"], "P", "-"),
    "rich": ("OLS rich", C["aqua"], "*", "-"), "truef": ("OLS true-$g$", C["violet"], "p", "--"),
    "truefd": ("OLS true-$g$+deg", C["violet"], "h", "-"), "gbm": ("GBM", C["red"], "<", "-"),
}
def setup():
    plt.rcParams.update({"font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8.5, "legend.fontsize": 7,
                         "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.edgecolor": INK2, "axes.labelcolor": INK,
                         "text.color": INK, "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True,
                         "grid.color": "#e6e5e1", "grid.linewidth": 0.6, "axes.axisbelow": True,
                         "figure.dpi": 150, "savefig.dpi": 300, "savefig.bbox": "tight", "pdf.fonttype": 42,
                         "lines.linewidth": 1.4, "lines.markersize": 4.5})
