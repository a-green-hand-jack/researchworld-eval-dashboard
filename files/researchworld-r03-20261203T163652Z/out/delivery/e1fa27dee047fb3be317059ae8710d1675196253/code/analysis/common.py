"""Shared loading and cluster-bootstrap helpers for the analysis scripts."""
import glob, os
import numpy as np, pandas as pd

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
RAW = os.path.join(ROOT, "results", "raw")
SUITES = ["mteb_eng2", "mteb_dense", "mteb_deu", "mteb_fra", "mteb_nld", "mteb_rus", "mteb_indic", "helm_lite", "oll"]
LABEL = {"mteb_eng2": "MTEB(eng,v2)", "mteb_dense": "MTEB-dense", "mteb_deu": "MTEB(deu)", "mteb_fra": "MTEB(fra)",
         "mteb_nld": "MTEB(nld)", "mteb_rus": "MTEB(rus)", "mteb_indic": "MTEB(Indic)", "helm_lite": "HELM Lite", "oll": "Open LLM LB"}


def family(suite, model):
    return model.split(" ")[0].split("-")[0] if suite.startswith("helm") else model.split("/")[0]


def load(suite, protocol="family", tag="main"):
    f = os.path.join(RAW, f"{suite}__{protocol}__{tag}.csv.gz")
    if not os.path.exists(f):
        return None
    d = pd.read_csv(f)
    d["fam"] = [family(suite, m) for m in d.model]
    d["mse_z"] = d.rmse_z ** 2
    return d


def per_model(d, selector, predictor, k, col="mse_z"):
    """Mean over random reps of `col` for each held-out model -> Series indexed by model (+ 'fam' via d)."""
    x = d[(d.selector == selector) & (d.predictor == predictor) & (d.k == k)]
    return x.groupby("model")[col].mean()


class Boot:
    """Cluster (family) bootstrap over held-out models. cell: Series model->value; paired differences share the resamples."""

    def __init__(self, models, fams, B=2000, seed=0):
        self.models = list(models)
        uf, inv = np.unique(np.asarray([fams[m] for m in self.models]), return_inverse=True)
        self.inv = inv; self.nf = len(uf)
        rng = np.random.default_rng(seed)
        self.counts = np.stack([np.bincount(rng.integers(0, self.nf, self.nf), minlength=self.nf) for _ in range(B)])  # B x nf
        self.n_f = np.bincount(inv, minlength=self.nf).astype(float)

    def _sum_f(self, v):
        return np.bincount(self.inv, weights=np.asarray(v, float), minlength=self.nf)

    def mean(self, v):
        """point estimate and the bootstrap distribution of the mean of v (aligned with self.models)."""
        s = self._sum_f(v)
        return float(np.mean(v)), (self.counts @ s) / (self.counts @ self.n_f)

    def ci(self, v, q=(2.5, 97.5), tf=None):
        p, bs = self.mean(v)
        if tf is not None:
            p, bs = tf(p), tf(bs)
        return p, *np.percentile(bs, q)


# ---- plotting style: Okabe-Ito (colour-blind safe), fixed colour/marker per entity, thin lines, recessive grid
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
STYLE = {  # name: (label, colour, marker, linestyle)
    "random": ("random", "#7f7f7f", "o", "-"),
    "strat": ("stratified", "#009E73", "s", "-"),
    "cover": ("most-reported", "#CC79A7", "v", "-"),
    "hub": ("most-correlated", "#F0E442", "^", "-"),
    "medoid": ("k-medoids", "#0072B2", "D", "-"),
    "qr": ("pivoted QR", "#56B4E9", "P", "-"),
    "fa_opt": ("factor-design", "#E69F00", "X", "-"),
    "emp": ("empirical greedy", "#D55E00", "*", "-"),
    "oracle": ("oracle (uses test models)", "#000000", None, ":"),
    "none": ("benchmark mean", "#000000", None, "--"),
}
plt.rcParams.update({"font.size": 7, "axes.labelsize": 7, "axes.titlesize": 7.5, "legend.fontsize": 6.5, "xtick.labelsize": 6.5,
                     "ytick.labelsize": 6.5, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": "#e6e6e6", "grid.linewidth": 0.5, "lines.linewidth": 1.1, "lines.markersize": 3.5,
                     "pdf.fonttype": 42, "figure.dpi": 150, "axes.axisbelow": True})
FIG = os.path.join(ROOT, "figures"); TAB = os.path.join(ROOT, "results", "tables")


def suite_models(d):
    models = sorted(d.model.unique()); fams = dict(zip(d.model, d.fam)); return models, fams


def curve(d, selector, predictor, ks, models, col="mse_z"):
    """pooled MSE (mean over held-out models) for each k; NaN where not run."""
    out = []
    for k in ks:
        v = per_model(d, selector, predictor, k, col)
        out.append(v.reindex(models).values)
    return out
