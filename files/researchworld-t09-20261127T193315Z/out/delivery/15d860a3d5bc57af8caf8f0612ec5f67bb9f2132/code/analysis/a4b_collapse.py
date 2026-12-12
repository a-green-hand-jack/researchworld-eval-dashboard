"""E4 (P5, H1'): does one coordinate organise the error across graph families?  Out of sample, nothing fitted per family.

(1) Variance: idiosyncratic leverage L_idio = n (Var(tau_hat | sigma=1) - Var(tau_hat | sigma=0)) / sigma^2 from the paired
    sigma=1 / sigma=0 cells at p=0.5 vs the parameter-free predictions
       L_rms  = 1/(p(1-p)) + 1/s_rms^2      (s_rms: exact design sd of each unit's neighbour fraction, root mean square)
       L_harm = (1 + dharm)/(p(1-p)),  L_mean = (1 + dbar)/(p(1-p)).
    Reported as mean and sd of log(pred / measured) over cells, with graph-bootstrap CI of the mean, per family.
(2) Bias: |bias of REG-L| / scale (sigma = 0 cells), a smooth function of (p, log stat) fitted on all families but one
    (cubic polynomial, ridge) and predicted on the held-out family (LOFO).  R^2, Spearman, RMSE for stat in
    {dbar, dharm, s_rms, s_mean, s_max}; baselines: p only (no graph information) and Z_dbar-only.  Also train-on-ER, test-on-rest.
"""
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from analysis.summarize import load

OUT = "results/tables"
STATS = ["dbar", "dharm", "s_rms", "s_mean", "s_max"]


def fit_predict(Xtr, ytr, Xte, deg=3):
    m = make_pipeline(PolynomialFeatures(deg), StandardScaler(), Ridge(alpha=1e-3))
    m.fit(Xtr, ytr)
    return m.predict(Xte)


def variance_part(df, B=300, seed=0):
    rng = np.random.default_rng(seed)
    d = df[df.p == 0.5].copy()
    d["dnom"] = d["dbar"].round(0)
    d["err"] = d.tau_L - d.tau
    rows = []
    for (fam, dnom), s in d.groupby(["fam", "dnom"]):
        s1, s0 = s[s.sigma == 1.0], s[s.sigma == 0.0]
        if len(s1) == 0 or len(s0) == 0:
            continue
        n = s.n.mean()

        def Lidio(a, b):
            return n * (a.err.var(ddof=0) - b.err.var(ddof=0))
        g1, g0 = s1.g.unique(), s0.g.unique()
        pt = Lidio(s1, s0)
        by1 = {g: x for g, x in s1.groupby("g")}
        by0 = {g: x for g, x in s0.groupby("g")}
        bs = [Lidio(pd.concat([by1[g] for g in rng.choice(g1, len(g1))]), pd.concat([by0[g] for g in rng.choice(g0, len(g0))]))
              for _ in range(B)]
        smrs = np.sqrt((s1.s_rms ** 2).mean())
        p = 0.5
        rows.append(dict(fam=fam, dnom=dnom, n=n, L_idio=pt, L_lo=np.nanpercentile(bs, 2.5), L_hi=np.nanpercentile(bs, 97.5),
                         L_rms=1 / (p * (1 - p)) + 1 / smrs ** 2, L_harm=(1 + s1.dharm.mean()) / (p * (1 - p)),
                         L_mean=(1 + s1.dbar.mean()) / (p * (1 - p)), Lpop_L=s1.Lpop_L.mean(), n_graphs=len(g1)))
    t = pd.DataFrame(rows)
    for k in ("L_rms", "L_harm", "L_mean"):
        t["lr_" + k] = np.log(t[k] / t.L_idio)
    return t


def bias_part(df):
    d = df[df.sigma == 0.0].copy()
    d["dnom"] = d["dbar"].round(0)
    rows = []
    for (fam, dnom, p), s in d.groupby(["fam", "dnom", "p"]):
        e = (s.tau_L - s.tau)
        rows.append(dict(fam=fam, dnom=dnom, p=p, bias=e.mean() / s.scale.mean(), proj=(s.proj_L - s.tau).mean() / s.scale.mean(),
                         **{k: s[k].mean() for k in STATS}, dcv=s.dcv.mean()))
    return pd.DataFrame(rows)


def lofo(c, cols, deg=3, train=None):
    pred = np.full(len(c), np.nan)
    X = c[cols].to_numpy()
    y = c.bias.to_numpy()
    for f in c.fam.unique():
        te = (c.fam == f).to_numpy()
        tr = ~te if train is None else (c.fam == train).to_numpy() & ~te
        if tr.sum() > 5:
            pred[te] = fit_predict(X[tr], y[tr], X[te], deg)
    return pred


def main():
    df = load("E4")
    v = variance_part(df)
    v.to_csv(f"{OUT}/E4_variance_collapse.csv", index=False)
    lines = []
    for k in ("L_rms", "L_harm", "L_mean"):
        lr = v["lr_" + k]
        lines.append(dict(pred=k, mean_log_ratio=lr.mean(), sd_log_ratio=lr.std(), max_abs=lr.abs().max(), n_cells=len(lr)))
    vs = pd.DataFrame(lines)
    vs.to_csv(f"{OUT}/E4_variance_summary.csv", index=False)
    print(v.round(3).to_string()); print(vs.round(3))
    c = bias_part(df)
    c.to_csv(f"{OUT}/E4_bias_cells.csv", index=False)
    rows = []
    cands = {"p only": ["p"], **{f"p+log {s}": None for s in STATS}}
    for nm in cands:
        if nm == "p only":
            X = c[["p"]].to_numpy(); cols = ["p"]
        else:
            s = nm.split()[-1]
            c["_x"] = np.log(c[s]); cols = ["p", "_x"]
        for scheme, train in (("LOFO", None), ("train ER, test rest", "er")):
            pred = lofo(c, cols, train=train)
            ok = ~np.isnan(pred)
            if train == "er":
                ok &= (c.fam != "er").to_numpy()
            y = c.bias.to_numpy()
            ss = np.sum((y[ok] - pred[ok]) ** 2)
            rows.append(dict(coordinate=nm, scheme=scheme, R2=1 - ss / np.sum((y[ok] - y[ok].mean()) ** 2),
                             rmse=np.sqrt(ss / ok.sum()), spearman=spearmanr(pred[ok], y[ok])[0], n=int(ok.sum())))
            c[f"pred_{nm}_{scheme}"] = pred
    # fixed p = 0.5: the bias is then a function of the graph statistic only (the p-driven sign change is removed)
    h = c[c.p == 0.5].reset_index(drop=True)
    for s_ in STATS + ["dcv"]:
        for scheme, train in (("LOFO, p=0.5", None), ("train ER, test rest, p=0.5", "er")):
            x = np.log(h[s_]) if s_ != "dcv" else h[s_]
            pred = np.full(len(h), np.nan)
            for f in h.fam.unique():
                te = (h.fam == f).to_numpy()
                tr = ~te if train is None else ((h.fam == train).to_numpy() & ~te)
                if tr.sum() > 3 and (train is None or f != train):
                    pred[te] = fit_predict(x.to_numpy()[tr, None], h.bias.to_numpy()[tr], x.to_numpy()[te, None], deg=2)
            ok = ~np.isnan(pred)
            y = h.bias.to_numpy()
            ss = np.sum((y[ok] - pred[ok]) ** 2)
            rows.append(dict(coordinate=f"log {s_}" if s_ != "dcv" else "dcv", scheme=scheme, R2=1 - ss / np.sum((y[ok] - y[ok].mean()) ** 2),
                             rmse=np.sqrt(ss / ok.sum()), spearman=spearmanr(pred[ok], y[ok])[0], n=int(ok.sum())))
    r = pd.DataFrame(rows)
    r.to_csv(f"{OUT}/E4_bias_collapse.csv", index=False)
    c.to_csv(f"{OUT}/E4_bias_cells.csv", index=False)
    print(r.round(3).to_string())
    # per-family residuals of the best coordinate
    return v, r


if __name__ == "__main__":
    main()
