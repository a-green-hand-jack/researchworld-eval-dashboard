"""E2 hold-out test (claim C2): is Delta predictable out of sample from (n, effective K, spread/noise)?
Models (fixed here, before any real-arm result; fitted on the training cells only; cells with K=1 or K_eff<=1 are excluded because Delta is then ~0):
  B1 mean_delta        : Delta_hat = mean Delta of the training cells                              (naive baseline 1)
  B2 const_exponent    : Delta_hat = c * n^-1/2, c least squares on training cells, K ignored        (naive baseline 2)
  M1 sqrt_logKeff_n    : Delta_hat = c * sqrt(log K_eff / n), c least squares                        (theory form, 1 parameter)
  M2 loglinear         : log Delta = b0 + b1 log n + b2 log log K_eff + b3 log(sn + 0.05), OLS on training cells with Delta > 0
Hold-out folds: leave one level of --by out (gen | proc | tau | tag). Score = RMSE of Delta_hat over the held-out cells; skill = 1 - RMSE_model / RMSE_B1.
Cell-level bootstrap (B=1000) gives the interval of the skill pooled over folds. With --live DIR, models trained on all cells predict each live run
(K_eff, sn computed from its (n x K) trace by core.k_eff / core.spread_noise) and are scored against the measured live Delta.
Usage: holdout.py OUT.csv --by gen CELLS.csv [CELLS.csv ...] [--live DIR] [--live-out FILE.csv]"""
import sys, os, json, glob, argparse, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("files", nargs="+"); ap.add_argument("--by", default="gen")
ap.add_argument("--live"); ap.add_argument("--live-out", default=None)
a = ap.parse_args()
D = pd.concat([pd.read_csv(f) for f in a.files], ignore_index=True)
D = D[(D.K >= 2) & (D.K_eff > 1.0001) & D.delta_mean.notna()].copy()
D["sn"] = D.spread_noise.fillna(0.0)


def feats(d): return np.log(d.n.values), np.log(np.log(d.K_eff.values)), np.log(d.sn.values + 0.05)


def fit(tr):
    y = tr.delta_mean.values; n = tr.n.values; ke = tr.K_eff.values
    m = {"B1": y.mean()}
    x2 = n ** -0.5; m["B2"] = float(x2 @ y / (x2 @ x2))
    x3 = np.sqrt(np.log(ke) / n); m["M1"] = float(x3 @ y / (x3 @ x3))
    pos = tr[tr.delta_mean > 0]; ln, lk, ls = feats(pos)
    A = np.column_stack([np.ones(len(pos)), ln, lk, ls]); beta, *_ = np.linalg.lstsq(A, np.log(pos.delta_mean.values), rcond=None)
    m["M2"] = beta
    return m


def predict(m, te):
    n = te.n.values; ke = te.K_eff.values; ln, lk, ls = feats(te)
    return {"B1": np.full(len(te), m["B1"]), "B2": m["B2"] * n ** -0.5, "M1": m["M1"] * np.sqrt(np.log(ke) / n),
            "M2": np.exp(np.column_stack([np.ones(len(te)), ln, lk, ls]) @ m["M2"])}


rows, preds = [], []
for lv in sorted(D[a.by].astype(str).unique()):
    te = D[D[a.by].astype(str) == lv]; tr = D[D[a.by].astype(str) != lv]
    if len(tr) < 8 or len(te) == 0: continue
    p = predict(fit(tr), te)
    for k, v in p.items(): preds.append(pd.DataFrame(dict(fold=lv, model=k, y=te.delta_mean.values, yhat=v)))
P = pd.concat(preds, ignore_index=True)


def skill(P):
    r = {k: np.sqrt(((g.y - g.yhat) ** 2).mean()) for k, g in P.groupby("model")}
    return r, {k: 1 - r[k] / r["B1"] for k in r if k != "B1"}, {k: 1 - r[k] / r["B2"] for k in r if k not in ("B1", "B2")}


rng = np.random.default_rng(0); rm, s1, s2 = skill(P)
idx = {k: g.index.values for k, g in P.groupby("model")}; ncell = len(idx["B1"])
bs = []
for _ in range(1000):
    b = rng.integers(0, ncell, ncell)
    Pb = pd.concat([P.loc[idx[k][b]] for k in idx]); bs.append(skill(Pb)[1:])
res = []
for k in rm:
    r = dict(by=a.by, model=k, n_cells=ncell, n_folds=P.fold.nunique(), rmse=rm[k])
    if k != "B1":
        v = [x[0][k] for x in bs]; r.update(skill_vs_B1=s1[k], skill_vs_B1_lo=np.percentile(v, 2.5), skill_vs_B1_hi=np.percentile(v, 97.5))
    if k not in ("B1", "B2"):
        v = [x[1][k] for x in bs]; r.update(skill_vs_B2=s2[k], skill_vs_B2_lo=np.percentile(v, 2.5), skill_vs_B2_hi=np.percentile(v, 97.5))
    res.append(r)
for f, g in P.groupby(["fold", "model"]):
    res.append(dict(by=a.by, model=f[1], fold=f[0], n_cells=len(g), rmse=float(np.sqrt(((g.y - g.yhat) ** 2).mean()))))
pd.DataFrame(res).to_csv(a.out, index=False); print(pd.DataFrame(res).head(8).to_string())

if a.live:
    from core import k_eff, spread_noise
    m = fit(D); rows = []
    for jf in sorted(glob.glob(a.live + "/live_n*_seed*.json")):
        r = json.load(open(jf)); Y = np.load(jf.replace(".json", "_trace.npz"))["Y"]
        te = pd.DataFrame(dict(n=[r["n"]], K_eff=[k_eff(Y)], sn=[0.0], spread_noise=[spread_noise(Y)]))
        te["sn"] = te.spread_noise.fillna(0.0)
        p = predict(m, te)
        rows.append(dict(n=r["n"], seed=r["seed"], K=r["K"], K_eff=te.K_eff[0], spread_noise=te.spread_noise[0], delta_live=r["delta"], **{"pred_" + k: float(v[0]) for k, v in p.items()}))
    L = pd.DataFrame(rows); L.to_csv(a.live_out or a.out.replace(".csv", "_live.csv"), index=False); print(L.groupby("n").mean(numeric_only=True).round(4).to_string())
