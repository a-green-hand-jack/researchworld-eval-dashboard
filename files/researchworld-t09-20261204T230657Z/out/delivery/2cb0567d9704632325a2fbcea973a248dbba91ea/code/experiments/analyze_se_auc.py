"""C5: unfitted rank AUC of the estimator's own SE against the bias-driven label |cell bias| > thr (no model, no held-out scheme).
Label: a cell (graph, mechanism, mean degree, beta_deg, p) is 'bias-driven' when |mean error over its replicates| > thr (same
definition as analyze_diag.py); replicates of a cell share the label, so the unit of inference is the cell.
Two versions per feature map: (cell) one point per cell, score = median over replicates of the own SE (the SE a cell's analyst would
see), n = number of cells; (rep) every replicate scored by its own SE, AUC with ties at 1/2, intervals by cell-block bootstrap.
AUC < .5 means that the cells with the smaller own SE are the more bias-driven ones. Strata: pooled; within mechanism; within graph;
within (mechanism, beta_deg) ; and the cell-count-weighted mean of the within-mechanism AUCs (removes between-mechanism confounding).
Writes results/summary_c5_se_auc.csv."""
import glob
import os
import warnings

import numpy as np
import pandas as pd
from scipy.stats import rankdata

warnings.filterwarnings("ignore")
R = os.path.join(os.path.dirname(__file__), "..", "results")
df = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{R}/diag_*.csv"))], ignore_index=True)
MAPS = ["frac", "frac_quad", "count_dm", "both", "count", "frac_deg"]
THRS = (0.15, 0.25)
NB = 1000
CELL = ["graph", "mech", "dbar", "beta_deg", "p"]
df["cell"] = df.groupby(CELL).ngroup()


def auc(score, y):
    """Mann-Whitney AUC with ties at 1/2; nan if one class is empty."""
    n1 = int(y.sum()); n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    r = rankdata(score)
    return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


rng = np.random.default_rng(0)
rows = []
for m in MAPS:
    g = df.groupby("cell")
    cells = g.agg(graph=("graph", "first"), mech=("mech", "first"), dbar=("dbar", "first"), beta_deg=("beta_deg", "first"),
                  p=("p", "first"), bias=(f"err__{m}", "mean"), se=(f"se__{m}", "median")).reset_index()
    cells["absbias"] = cells.bias.abs()
    d = df[["cell", "graph", "mech", "beta_deg", f"se__{m}"]].rename(columns={f"se__{m}": "se"})
    d = d.merge(cells[["cell", "absbias"]], on="cell")
    for thr in THRS:
        cells["y"] = (cells.absbias > thr).astype(int)
        d["y"] = (d.absbias > thr).astype(int)
        strata = [("pooled", None, None)]
        strata += [("within mechanism", ["mech"], k) for k in sorted(cells.mech.unique())]
        strata += [("within graph", ["graph"], k) for k in sorted(cells.graph.unique())]
        strata += [("within mechanism x beta_deg", ["mech", "beta_deg"], k) for k in sorted(set(zip(cells.mech, cells.beta_deg)))]
        for sname, cols, key in strata:
            if cols is None:
                mc = np.ones(len(cells), bool); md = np.ones(len(d), bool)
            else:
                kk = key if isinstance(key, tuple) else (key,)
                mc = np.all([cells[c].values == v for c, v in zip(cols, kk)], axis=0)
                md = np.all([d[c].values == v for c, v in zip(cols, kk)], axis=0)
            c_ = cells[mc]
            if len(c_) == 0:
                continue
            # cell-level AUC with cell bootstrap (resample cells within stratum)
            a = auc(c_.se.values, c_.y.values)
            bs = []
            for _ in range(NB):
                ii = rng.integers(0, len(c_), len(c_))
                v = auc(c_.se.values[ii], c_.y.values[ii])
                if not np.isnan(v):
                    bs.append(v)
            lo, hi = (np.percentile(bs, [2.5, 97.5]) if len(bs) > 50 else (np.nan, np.nan))
            # replicate-level AUC with cell-block bootstrap
            dd = d[md]
            ar = auc(dd.se.values, dd.y.values)
            blocks = {c: np.where(dd.cell.values == c)[0] for c in c_.cell.values}
            cl = c_.cell.values
            bs = []
            for _ in range(300):
                pk = rng.choice(cl, len(cl))
                ii = np.concatenate([blocks[c] for c in pk])
                v = auc(dd.se.values[ii], dd.y.values[ii])
                if not np.isnan(v):
                    bs.append(v)
            rlo, rhi = (np.percentile(bs, [2.5, 97.5]) if len(bs) > 50 else (np.nan, np.nan))
            rows.append(dict(feature_map=m, target=f"|cell bias|>{thr}", stratum=sname, level=str(key) if key is not None else "all",
                             n_cells=len(c_), n_bias_driven=int(c_.y.sum()), base_rate=c_.y.mean(),
                             auc_cell=a, auc_cell_lo=lo, auc_cell_hi=hi, auc_rep=ar, auc_rep_lo=rlo, auc_rep_hi=rhi))
    print("done", m, flush=True)
out = pd.DataFrame(rows)
# cell-weighted mean of within-mechanism AUCs (strata with both classes), cluster bootstrap over cells within each mechanism
wrows = []
for m in MAPS:
    cells = df.groupby("cell").agg(mech=("mech", "first"), bias=(f"err__{m}", "mean"), se=(f"se__{m}", "median")).reset_index()
    cells["absbias"] = cells.bias.abs()
    for thr in THRS:
        cells["y"] = (cells.absbias > thr).astype(int)
        for wname, key in [("mech", ["mech"]), ("mech x beta_deg", ["mech", "beta_deg"])]:
            if wname == "mech x beta_deg":
                bd = df.groupby("cell").beta_deg.first().values
                cells["beta_deg"] = bd
            grp = {k: v for k, v in cells.groupby(key)}

            def wmean(gs):
                a = []; w = []
                for k, v in gs.items():
                    x = auc(v.se.values, v.y.values)
                    if not np.isnan(x):
                        a.append(x); w.append(len(v))
                return np.average(a, weights=w) if a else np.nan, len(a)
            est, k_used = wmean(grp)
            bs = []
            for _ in range(NB):
                gs = {k: v.iloc[rng.integers(0, len(v), len(v))] for k, v in grp.items()}
                bs.append(wmean(gs)[0])
            bs = np.array([b for b in bs if not np.isnan(b)])
            wrows.append(dict(feature_map=m, target=f"|cell bias|>{thr}", stratum=f"weighted mean of within-{wname} AUCs",
                              level=f"{k_used} strata with both classes", n_cells=len(cells), n_bias_driven=int(cells.y.sum()),
                              base_rate=cells.y.mean(), auc_cell=est, auc_cell_lo=np.percentile(bs, 2.5), auc_cell_hi=np.percentile(bs, 97.5)))
out = pd.concat([out, pd.DataFrame(wrows)], ignore_index=True)
out.to_csv(f"{R}/summary_c5_se_auc.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
for thr in THRS:
    sub = out[out.target == f"|cell bias|>{thr}"]
    print(f"\n=== target |cell bias|>{thr}: cell-level AUC of own SE (95% cell-bootstrap) ===")
    for m in ["frac", "count"]:
        s = sub[sub.feature_map == m]
        print(f"--- {m}")
        print(s[["stratum", "level", "n_cells", "n_bias_driven", "base_rate", "auc_cell", "auc_cell_lo", "auc_cell_hi", "auc_rep"]].round(3).to_string(index=False))

# what drives the sign: the own SE of the fraction map rises with mean degree, and so does the bias of the misspecified cells
from scipy.stats import spearmanr
cells = df.groupby("cell").agg(dbar=("dbar", "first"), p=("p", "first"), mech=("mech", "first"), bias=("err__frac", "mean"), se=("se__frac", "median")).reset_index()
cells["absbias"] = cells.bias.abs()
print("\nfrac map, over the 288 cells: Spearman(SE, mean degree) = %.2f, Spearman(|bias|, mean degree) = %.2f, Spearman(SE, |bias|) = %.2f"
      % (spearmanr(cells.se, cells.dbar)[0], spearmanr(cells.absbias, cells.dbar)[0], spearmanr(cells.se, cells.absbias)[0]))
print("within mechanism: Spearman(SE, |bias|), then partial on mean degree (residual ranks)")
rk = lambda x: rankdata(x)
for k, v in cells.groupby("mech"):
    if v.absbias.max() < 1e-9:
        continue
    r_se, r_b, r_d = rk(v.se), rk(v.absbias), rk(v.dbar)
    res = lambda y: y - np.polyval(np.polyfit(r_d, y, 1), r_d)
    print(f"  {k:9s} rho(SE,|bias|)={spearmanr(v.se, v.absbias)[0]:.2f}  rho(SE,dbar)={spearmanr(v.se, v.dbar)[0]:.2f}  rho(|bias|,dbar)={spearmanr(v.absbias, v.dbar)[0]:.2f}  partial rho given dbar={np.corrcoef(res(r_se), res(r_b))[0,1]:.2f}")
