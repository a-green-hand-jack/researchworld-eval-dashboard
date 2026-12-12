"""E11 quantile failure-rule check (results/e11_check.csv, results/e11_check_cells.csv); requested in experiment-repo#12 by story-repo.

Is the L-only floor-ratio estimate (e11_quantile.py) a better guide to the realised CalPPI/PPI++ width ratio than two trivial predictors?
  est     : the L-only estimate, in two forms: `cellmean` = mean of the estimate over the draws of a cell (its bias, noise averaged out);
            `single`   = the estimate of ONE draw (what a practitioner holds), error averaged over the draws of the cell
  const1  : the constant 1 (no gap)
  dsmean  : the mean over the cells of the same dataset of the realised ratio (in-sample, hence favourable to the trivial predictor)
  dsloo   : the same, leaving the cell itself out
Realised ratio = (mean CalPPI width) / (mean PPI++ width) over all stored repetitions of the cell, both with the primary quantile interval rule
(inversion_rearranged_nullvar, 95%), as in paired.csv. The estimate is available on the first <=500 repetitions (same draws).
MAE per dataset and pooled (every cell weighs the same). 95% CIs: the repetitions of each cell are resampled with replacement (jointly for the
width and the estimate of the same repetition, independently across cells), everything is recomputed; cells are NOT resampled, so the CI covers
Monte-Carlo noise of the repetitions only, not the variation between datasets or pools.
Headroom = 1 - realised ratio. Share = fraction of cells with headroom >= 0.04 whose |error| <= headroom/2.
Rule (story-repo, fixed after the aggregate was seen): a dataset is `estimable` iff MAE(est) < MAE(const1) and < MAE(dsmean) and, over its cells with
headroom >= 0.04, mean |error| <= half the mean headroom (vacuous if there is no such cell). Applied to `cellmean` and to `single`.
usage: e11_check.py [B=1000]"""
import sys, os, re, glob, json, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from calppi.paths import RESULTS

B = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
HEAD = 0.04
E = pd.read_csv(f"{RESULTS}/e11_quantile.csv")
D = pd.read_csv(f"{RESULTS}/e11_quantile_perdraw.csv")
rng = np.random.default_rng(20261207)


def widths(ds, n, N):
    """per-repetition (calppi, ppi++) widths at the primary rule and 95%, for every q: dict q -> (Wc, Wp)"""
    files = sorted(glob.glob(f"{RESULTS}/cells/{ds}_n{n}_N{N}_*_s0_r*.npz"), key=lambda p: int(re.search(r"_r(\d+)\.npz", p)[1]))
    out = collections.defaultdict(lambda: ([], []))
    for p in files:
        d = np.load(p, allow_pickle=False)
        m = json.loads(str(d["meta"]))
        if m["what"] not in ("quant", "both"):
            continue
        arms = m["arms"]; i95 = int(np.where(np.isclose(m["cgrid"], 1.96))[0][0])
        ac, ap = arms.index("calppi_rn"), arms.index("ppipp_rn")
        lo, hi = d["q_lo"].astype(float), d["q_hi"].astype(float)
        for iq, q in enumerate(m["qs"]):
            if m["q_valid"][iq]:
                out[q][0].append(hi[:, ac, iq, i95] - lo[:, ac, iq, i95])
                out[q][1].append(hi[:, ap, iq, i95] - lo[:, ap, iq, i95])
    return {q: (np.concatenate(a), np.concatenate(b)) for q, (a, b) in out.items()}


cells = []  # dict(ds, q, n, N, Wc, Wp, est (R,) with NaN where unavailable)
Dg = {k: g for k, g in D.groupby(["dataset", "q", "n", "N"])}
for (ds, n, N), g in E.groupby(["dataset", "n", "N"]):
    W = widths(ds, n, N)
    for q in g.q:
        key = [k for k in W if np.isclose(k, q)][0]
        Wc, Wp = W[key]
        est = np.full(len(Wc), np.nan)
        dd = Dg[(ds, q, n, N)] if (ds, q, n, N) in Dg else Dg[[k for k in Dg if k[0] == ds and np.isclose(k[1], q) and k[2] == n and k[3] == N][0]]
        est[dd.rep.values] = dd.floor_hat.values
        cells.append(dict(ds=ds, q=q, n=n, N=N, Wc=Wc, Wp=Wp, est=est))
print(len(cells), "cells")


def stats_for(sel):
    """sel: list over cells of rep-index arrays; returns per-cell arrays and per-dataset/pooled metrics"""
    rho = np.array([c["Wc"][s].mean() / c["Wp"][s].mean() for c, s in zip(cells, sel)])
    cm = np.array([np.nanmean(c["est"][s]) for c, s in zip(cells, sel)])
    sg = np.array([np.nanmean(np.abs(c["est"][s] - r)) for c, s, r in zip(cells, sel, rho)])  # mean |single-draw error|
    ds = np.array([c["ds"] for c in cells])
    res = {}
    for name in list(dict.fromkeys(ds)) + ["pooled"]:
        m = np.ones(len(cells), bool) if name == "pooled" else ds == name
        r = rho[m]
        if name == "pooled":
            dsm = np.array([rho[ds == d].mean() for d in ds])[m]
            dsl = np.array([(rho[(ds == d)].sum() - x) / ((ds == d).sum() - 1) if (ds == d).sum() > 1 else np.nan for d, x in zip(ds, rho)])[m]
        else:
            dsm = np.full(m.sum(), r.mean())
            dsl = (r.sum() - r) / max(m.sum() - 1, 1) if m.sum() > 1 else np.full(m.sum(), np.nan)
        h = 1 - r
        hm = h >= HEAD
        e_cm, e_sg = np.abs(cm[m] - r), sg[m]
        out = dict(cells=int(m.sum()), mean_ratio=r.mean(), mae_cellmean=e_cm.mean(), mae_single=e_sg.mean(), mae_const1=np.abs(1 - r).mean(),
                   mae_dsmean=np.abs(dsm - r).mean(), mae_dsloo=np.nanmean(np.abs(dsl - r)), head_cells=int(hm.sum()),
                   mean_headroom=h[hm].mean() if hm.any() else np.nan,
                   mae_cellmean_head=e_cm[hm].mean() if hm.any() else np.nan, mae_single_head=e_sg[hm].mean() if hm.any() else np.nan,
                   share_cellmean=(e_cm[hm] <= h[hm] / 2).mean() if hm.any() else np.nan, share_single=(e_sg[hm] <= h[hm] / 2).mean() if hm.any() else np.nan)
        res[name] = out
    return res, rho, cm, sg


full = [np.arange(len(c["Wc"])) for c in cells]
point, rho, cm, sg = stats_for(full)
boot = collections.defaultdict(list)
for b in range(B):
    sel = [rng.integers(0, len(c["Wc"]), len(c["Wc"])) for c in cells]
    r, *_ = stats_for(sel)
    for name, o in r.items():
        boot[name].append(o)

rows = []
for name, o in point.items():
    row = dict(dataset=name, **o)
    bs = pd.DataFrame(boot[name])
    for k in ("mae_cellmean", "mae_single", "mae_const1", "mae_dsmean", "mae_dsloo", "share_cellmean", "share_single"):
        row[k + "_lo"], row[k + "_hi"] = bs[k].quantile(.025), bs[k].quantile(.975)
    for v in ("cellmean", "single"):
        for t in ("const1", "dsmean"):
            d = bs[f"mae_{v}"] - bs[f"mae_{t}"]
            row[f"diff_{v}_minus_{t}"], row[f"diff_{v}_minus_{t}_lo"], row[f"diff_{v}_minus_{t}_hi"] = o[f"mae_{v}"] - o[f"mae_{t}"], d.quantile(.025), d.quantile(.975)
        beats = o[f"mae_{v}"] < o["mae_const1"] and o[f"mae_{v}"] < o["mae_dsmean"]
        head_ok = (o["head_cells"] == 0) or (o[f"mae_{v}_head"] <= o["mean_headroom"] / 2)
        row[f"estimable_{v}"] = bool(beats and head_ok)
        row[f"beats_trivial_{v}"] = bool(beats); row[f"head_ok_{v}"] = bool(head_ok)
    row["boot_reps"] = B
    rows.append(row)
pd.DataFrame(rows).to_csv(f"{RESULTS}/e11_check.csv", index=False)
pd.DataFrame([dict(dataset=c["ds"], q=c["q"], n=c["n"], N=c["N"], reps=len(c["Wc"]), est_draws=int(np.isfinite(c["est"]).sum()), realised_ratio=r,
                   est_cellmean=m, abs_err_cellmean=abs(m - r), mean_abs_err_single=s, headroom=1 - r) for c, r, m, s in zip(cells, rho, cm, sg)]
             ).to_csv(f"{RESULTS}/e11_check_cells.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
print(pd.DataFrame(rows)[["dataset", "cells", "mean_ratio", "mae_cellmean", "mae_single", "mae_const1", "mae_dsmean", "mae_dsloo", "head_cells", "mean_headroom",
                          "share_cellmean", "share_single", "estimable_cellmean", "estimable_single"]].round(4).to_string())
