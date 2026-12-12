"""Reduce raw per-draw estimates to per-(fold, model, n, method) cell metrics and per-draw rank metrics.

usage: python -m bp.cells RAW_DIR OUT_DIR
"""
import glob, sys, os
import numpy as np
import pandas as pd
from scipy.stats import rankdata


def intervals(d, N):
    """90/95% intervals per row of a raw estimate table (est, se, n, method), as pre-specified (K5): Wilson with the
    finite-population effective n = n/(1-n/N) for rand_mean and for estimators without a model-based SE; est +- z*se otherwise.
    Returns ({'95': (lo, hi), '90': (lo, hi)}, wilson_mask)."""
    n = d.n.values
    se = d.se.values.astype(np.float64)
    nn = n / (1 - n / N)
    ph = np.clip(d.est.values.astype(np.float64), 0.0, 1.0)
    use_w = np.isnan(se) | (d.method.values == "rand_mean")
    out = {}
    for z, tag in ((1.959964, "95"), (1.644854, "90")):
        den = 1 + z * z / nn
        c = (ph + z * z / (2 * nn)) / den
        h = z * np.sqrt(ph * (1 - ph) / nn + z * z / (4 * nn * nn)) / den
        out[tag] = (np.where(use_w, c - h, d.est.values - z * np.nan_to_num(se)),
                    np.where(use_w, c + h, d.est.values + z * np.nan_to_num(se)))
    return out, use_w


def reduce_bench(path):
    d = pd.read_parquet(path)
    mp = path.replace(".parquet", "_models.parquet")
    if os.path.exists(mp):
        meta = pd.read_parquet(mp)
    else:  # run still in progress: rebuild the (deterministic) model table
        from . import data
        Y, names, fam = data.load(d.bench.iloc[0])
        meta = pd.DataFrame({"model": np.arange(len(names)), "name": names, "family": fam, "acc": Y.mean(1), "N": Y.shape[1]})
    N = int(meta.N.iloc[0])
    err = (d.est.values - d.truth.values).astype(np.float64)
    se = d.se.values.astype(np.float64)
    n = d.n.values
    # Intervals (pre-specified, K5): rand_mean and methods without a model-based SE (anchor, irt_rand, tiny)
    # get a Wilson interval of the estimate with effective sample size n/(1-n/N) (finite-population
    # correction); model-assisted estimators (ppi, regression, strata, irt_aipw) get est +- z*se with se
    # the residual-variance standard error with fpc. No bootstrap intervals were computed.
    lo_hi, use_w = intervals(d, N)
    truth_ = d.truth.values.astype(np.float64)
    out_c, out_w = {}, {}
    for tag, (lo, hi) in lo_hi.items():
        out_c[tag] = ((truth_ >= lo) & (truth_ <= hi)).astype(float)
        out_w[tag] = hi - lo
    d = d.assign(err=err, ae=np.abs(err), sq=err ** 2, c95=out_c["95"], c90=out_c["90"],
                 has_se=(~np.isnan(se)).astype(float), width95=out_w["95"])
    keys = ["bench", "fold", "model", "n", "method"]
    d["est64"] = d.est.astype(np.float64)
    d["est2"] = d.est64 ** 2
    g = d.groupby(keys, sort=False)
    cell = g.agg(truth=("truth", "first"), mae=("ae", "mean"), mse=("sq", "mean"), bias=("err", "mean"),
                 e1=("est64", "mean"), e2=("est2", "mean"), cov95=("c95", "mean"),
                 cov90=("c90", "mean"), has_se=("has_se", "first"), width95=("width95", "mean")).reset_index()
    cell["var"] = np.maximum(cell.e2 - cell.e1 ** 2, 0.0)
    cell = cell.drop(columns=["e1", "e2"])
    cell = cell.merge(meta[["model", "family", "acc"]], on="model", how="left")
    # rank metrics per (fold, n, method, draw) across the fold's test models (vectorised over draws)
    rk = []
    for (b, f, nn, m), gg in d.groupby(["bench", "fold", "n", "method"], sort=False):
        gg = gg.sort_values(["draw", "model"])
        t = gg.model.nunique()
        if t < 5:
            continue
        piv = gg.est64.values.reshape(-1, t)  # (D, t)
        tr = gg.truth.values[:t].astype(np.float64)  # same model order within the first draw
        ok = np.ptp(piv, axis=1) > 0
        rp = rankdata(piv, axis=1)
        rt = rankdata(tr)
        rpc = rp - rp.mean(1, keepdims=True); rtc = rt - rt.mean()
        sp = (rpc * rtc).sum(1) / np.sqrt((rpc ** 2).sum(1) * (rtc ** 2).sum() + 1e-30)
        sg_p = np.sign(piv[:, :, None] - piv[:, None, :])
        sg_t = np.sign(tr[:, None] - tr[None, :])
        iu = np.triu_indices(t, 1)
        kt = (sg_p[:, iu[0], iu[1]] * sg_t[iu[0], iu[1]]).mean(1)  # tau-a over pairs (ties count 0)
        rk.append(dict(bench=b, fold=f, n=nn, method=m, spearman=float(np.mean(sp[ok])) if ok.any() else np.nan,
                       kendall=float(np.mean(kt[ok])) if ok.any() else np.nan, t=t))
    return cell, pd.DataFrame(rk)


if __name__ == "__main__":
    raw, out = sys.argv[1], sys.argv[2]
    prefix = sys.argv[3] if len(sys.argv) > 3 else ""
    os.makedirs(out, exist_ok=True)
    cells, ranks = [], []
    for p in sorted(glob.glob(f"{raw}/*.parquet")):
        b = os.path.basename(p)
        if b.endswith("_models.parquet") or b.endswith("_folds.parquet"):
            continue
        if (prefix and not b.startswith(prefix)) or (not prefix and b.startswith(("test_", "rho2_", "ceil_", "abl_"))):
            continue
        c, r = reduce_bench(p)
        cells.append(c); ranks.append(r)
        print(p, len(c), flush=True)
    fi = pd.concat([pd.read_parquet(p) for p in [p for p in sorted(glob.glob(f"{raw}/*_folds.parquet")) if (os.path.basename(p).startswith(prefix) if prefix else not os.path.basename(p).startswith(("test_", "abl_")))]]).drop_duplicates(["bench", "fold"])
    fi.to_parquet(f"{out}/folds.parquet")
    pd.concat(cells).to_parquet(f"{out}/cells.parquet")
    pd.concat(ranks).to_parquet(f"{out}/ranks.parquet")
