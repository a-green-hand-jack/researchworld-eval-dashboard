"""Loading, aggregation helpers and the provenance/plotted-data record shared by all generators.

Every generator reads files under `results/` (delivered by the analysis role), never numbers typed by hand.
`save_figure` writes the PDF, `<name>.plotted.csv` (each plotted row with the source file and the source row it
comes from, or the aggregation that made it) and `<name>.provenance.json` (input files and their SHA-256).
`verify.py` re-reads the sources and checks every plotted value against them.
"""
import hashlib, json, os, sys
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.environ.get("FIGTAB_RESULTS", os.path.join(ROOT, "results"))
OUT_FIG = os.environ.get("FIGTAB_OUT_FIG", os.path.join(ROOT, "figures"))
OUT_TAB = os.environ.get("FIGTAB_OUT_TAB", os.path.join(ROOT, "tables"))

PROTO_LABEL = {"naive": "naive", "holdout": "holdout", "crossfit": "5-fold cross-fit", "bonferroni": "Bonferroni",
               "maxt": "max-t", "akm_cond": "AKM conditional", "akm_hybrid": "AKM hybrid", "eb": "shrinkage (EB)",
               "ladder": "Ladder", "tt": "Tibshirani-Tibshirani"}
SEARCH_LABEL = {"random": "random search", "sh": "successive halving", "adaptive": "adaptive proposal"}


def path(name):
    """results/<name>; the large tables are delivered gzip-compressed (`<name>.gz`), which pandas reads as is."""
    p = os.path.join(RESULTS, name)
    return p if os.path.exists(p) or not os.path.exists(p + ".gz") else p + ".gz"


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read(name):
    """Read a results CSV, keeping the file row index (0-based data row) in `src_row`."""
    df = pd.read_csv(path(name))
    df["src_row"] = np.arange(len(df))
    df.attrs["file"] = name
    return df


def wilson(k, n, z=1.96):
    k = np.asarray(k, float); n = np.asarray(n, float)
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def pooled_coverage(df, col="coverage2"):
    """Pool replicates over cells: successes = coverage * n_reps; Wilson CI of the pooled binomial (descriptive:
    replicates within a finite universe are positively dependent, so the CI is too narrow)."""
    k = (df[col] * df["n_reps"]).sum(); n = df["n_reps"].sum()
    lo, hi = wilson(k, n)
    return k / n, float(lo), float(hi), int(n)


def save_figure(fig, name, plotted, sources):
    """Check, write PDF + plotted data + provenance. `sources`: list of results file names read."""
    style.check(fig)
    os.makedirs(OUT_FIG, exist_ok=True)
    fig.savefig(os.path.join(OUT_FIG, name + ".pdf"))
    plotted.to_csv(os.path.join(OUT_FIG, name + ".plotted.csv"), index=False)
    prov = {"figure": name, "inputs": {s: sha256(path(s)) for s in sources}, "size_in": list(map(float, fig.get_size_inches()))}
    json.dump(prov, open(os.path.join(OUT_FIG, name + ".provenance.json"), "w"), indent=1)
    plt.close(fig)
    print("wrote", name)


def panel_label(ax, text):
    ax.text(0.0, 1.04, text, transform=ax.transAxes, fontsize=style.LABEL_PT, fontweight="bold", va="bottom", ha="left")


def pts(x):
    return 100.0 * x
