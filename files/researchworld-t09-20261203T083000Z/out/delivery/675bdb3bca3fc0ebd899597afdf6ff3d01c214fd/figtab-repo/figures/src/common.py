"""Shared style and metrics for all figures/tables. Reads replicate tables (parquet) from results/."""
import os, glob
import numpy as np, pandas as pd
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "..")
TAB = os.path.join(FIG, "tables")
RES = os.environ.get("GATE_RESULTS", os.path.join(HERE, "..", "..", "results"))
FULL, HALF = 5.5, 2.6          # NeurIPS text width (in), half-width panel

# Okabe-Ito, colour-blind safe; one colour+marker per estimator in every figure
STYLE = {
    "dm": ("Difference in means", "#000000", "x"),
    "reg_frac": ("Regression: z + nbr. fraction (Chin)", "#0072B2", "o"),
    "reg_cnt": ("Regression: z + nbr. count", "#56B4E9", "v"),
    "reg_int": ("Regression: + interaction", "#009E73", "s"),
    "reg_quad": ("Regression: + quadratic", "#E69F00", "^"),
    "reg_cubic": ("Regression: + cubic", "#D55E00", "D"),
    "reg_2hop": ("Regression: + 2-hop", "#CC79A7", "P"),
    "reg_cov": ("Regression: + covariates", "#999999", "<"),
    "reg_sel": ("Regression: CV-selected terms", "#882255", "*"),
    "ridge": ("Ridge, rich features", "#117733", ">"),
    "gbm": ("Gradient boosting", "#AA4499", "h"),
    "oracle": ("Oracle-form OLS", "#444444", "+"),
    "ht1.0": ("Hajek, exposure q=1", "#DDAA33", "p"),
    "ht0.75": ("Hajek, exposure q=0.75", "#BB5566", "X"),
}
OUTCOME_LABEL = {"frac": "linear, fraction", "cnt": "linear, count", "twohop": "2-hop", "pow2": "quadratic",
                 "pow3": "cubic", "sqrt": "concave (sqrt)", "sat": "saturating", "thresh": "threshold"}
GRAPH_LABEL = {"er": "ER", "ba": "BA", "ws": "WS", "sbm": "SBM", "rgg": "RGG", "egofb": "ego-Facebook",
               "stanford3": "Stanford3"}


def setup():
    mpl.rcParams.update({
        "font.family": "serif", "font.serif": ["Times New Roman", "Times", "Nimbus Roman", "DejaVu Serif"],
        "mathtext.fontset": "stix", "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8,
        "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7, "axes.linewidth": 0.6,
        "xtick.major.width": 0.6, "ytick.major.width": 0.6, "lines.linewidth": 1.2, "lines.markersize": 4,
        "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42, "savefig.bbox": "tight",
        "savefig.pad_inches": 0.02,
    })


def load(exp):
    """Concatenate results/<exp>.parquet, or the shards if the combined file is absent."""
    p = os.path.join(RES, f"{exp}.parquet")
    if os.path.exists(p):
        return pd.read_parquet(p)
    fs = sorted(glob.glob(os.path.join(RES, "shards", exp, "*.parquet")) + glob.glob(os.path.join(RES, f"{exp}_*.parquet")))
    if not fs:
        raise FileNotFoundError(f"no replicate table for {exp} under {RES}")
    return pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)


def cells(exp):
    """Cell summaries written by experiment-repo's code/scripts/summarize.py (results/summary/<exp>_cells.csv):
    one row per condition x estimator (`est`), with bias, sd, rmse, rrmse (= RMSE/|tau|), bias2_share, within20,
    sign_wrong, cover_hc/cl/chin, MC SEs, n_graphs. Each cell pools the graph instances (seeds) of its condition."""
    return pd.read_csv(os.path.join(RES, "summary", f"{exp}_cells.csv"))


def save(fig, name):
    os.makedirs(FIG, exist_ok=True)
    fig.savefig(os.path.join(FIG, name + ".pdf"))
    plt.close(fig)


SHORT = {"dm": "DM", "ht0.75": "Hajek-.75", "ht1.0": "Hajek-1", "reg_frac": "Reg.", "reg_cov": "Reg.+cov", "reg_sel": "Reg.-sel",
         "ridge": "Ridge", "refex": "ReFeX", "oracle": "Oracle", "reg_cubic": "Cubic", "reg_2hop": "2-hop", "gbm": "GBM",
         "reg_int": "Reg.+int", "reg_quad": "Quad."}
SHAPE_LABEL = {"frac": "fraction", "cnt": "count", "pow2": "quadratic", "pow3": "cubic", "sqrt": "sqrt", "sat": "saturating",
               "twohop": "two-hop", "thresh": "threshold"}
SHAPE_ORDER = ["frac", "cnt", "sqrt", "pow2", "pow3", "sat", "twohop", "thresh"]
BASE_O = dict(o_b=1.0, o_sigma=1.0, o_cov_sd=1.0, o_comm_sd=0.5, o_smooth_sd=0.0)


def pick(df, **kw):
    """Rows of a cell table whose columns equal the given values (floats compared with a tolerance; None = NaN)."""
    m = np.ones(len(df), bool)
    for k, v in kw.items():
        if v is None:
            m &= df[k].isna().to_numpy()
        elif isinstance(v, (int, float, np.floating)):
            m &= np.isclose(df[k].astype(float), v, equal_nan=False)
        else:
            m &= (df[k] == v).to_numpy()
    return df[m]


def write_table(name, lines):
    os.makedirs(TAB, exist_ok=True)
    with open(os.path.join(TAB, name + ".tex"), "w") as f:
        f.write("\n".join(lines) + "\n")


def f2(x, nd=2):
    return "--" if x is None or not np.isfinite(x) else f"{x:.{nd}f}".replace("-", "$-$")
