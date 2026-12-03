"""E13 follow-up (experiment-repo#14, from story-repo#14; all post hoc, none changes the verdicts (a)-(c) of a17_oos.py):
 1. H1's SD law at n = 32000 (E9), 64000, 128000 (E13): SD_emp / SD_pred with SD_pred = sqrt(sigma^2 + sa^2) * sqrt((1 + d_H) / (n p (1 - p))), d_H = g_harm_deg
    of the graph realised at that n (the definition of a01_h1.py / E1), for OLS_lin_f and Oracle on the sat_count c = 3 cells; 95 % percentile bootstrap over replicates.
    Also the E9 sizes 500..8000 for context.
 2. Shared draws: correlation of the per-replicate errors between cells (same graph, other gamma; other graph; other n), and the count of disagreeing E13 rows.
 3. Floor from the measured bias: two-term model with b = |bias| and v = n SD^2 of the E9 grid (instead of the NNLS fit of a13/a17_predict_oos), predicting the E13
    rows with the rule of a17_oos.py. Primary variant fixed before the E13 comparison was computed: b = |bias| at n = 32000, v = mean over the four grid sizes of n SD^2.
    Sensitivity variants (all reported): b = RMS of the bias over n >= 8000; b = 0 for the Oracle (one-term)."""
import numpy as np, pandas as pd, os, json
from common import load, load_raw, mech_label, save, OUT

rng = np.random.default_rng(0)
B = 2000
e9, e13 = load("e09"), load("e13")
e9["mech"] = mech_label(e9)
e9 = e9[e9.mech.str.startswith("sat_count")]
r9, r13 = load_raw("e09"), load_raw("e13")
p = 0.5


def err(raw, cell, est, tau):
    return raw[f"{int(cell)}|{est}|tau"].astype(float) - tau


# ---------------------------------------------------------------- 1. SD law
rows = []
for src, df, raw in (("E9", e9, r9), ("E13", e13, r13)):
    for r in df[df.estimator.isin(["OLS_lin_f", "Oracle"])].itertuples():
        e = err(raw, r.cell, r.estimator, r.tau_true)
        sd = e.std(ddof=1)
        pred = np.sqrt(r.sigma ** 2 + r.mech_sa ** 2) * np.sqrt((1 + r.g_harm_deg) / (r.n * p * (1 - p)))
        idx = rng.integers(0, len(e), (B, len(e)))
        bs = e[idx].std(1, ddof=1) / pred
        rows.append(dict(src=src, graph=r.graph_kind, gamma=r.mech_gamma, n=int(r.graph_n), estimator=r.estimator, R=len(e), d_H=r.g_harm_deg, sd_emp=sd, sd_pred=pred,
                         ratio=sd / pred, lo=np.quantile(bs, .025), hi=np.quantile(bs, .975), n_sd2=r.graph_n * sd ** 2, abs_bias=abs(e.mean())))
S = pd.DataFrame(rows)
S.to_csv(os.path.join(OUT, "e13_sd_law.csv"), index=False)
pd.set_option("display.width", 250)
print(S.round(4).to_string())

# ---------------------------------------------------------------- 2. shared draws
cells = {}
for r in e13[e13.estimator == "Oracle"].itertuples():
    cells[(r.graph_kind, r.mech_gamma, int(r.graph_n))] = (int(r.cell), r.tau_true)
corr = []
keys = list(cells)
for est in ("Oracle", "OLS_lin_f", "OLS_poly3", "DM"):
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if a[2] != b[2]:
                kind = "other n"
            elif a[0] != b[0]:
                kind = "other graph"
            elif a[1] != b[1]:
                kind = "same graph and n, other gamma"
            else:
                continue
            x, y = err(r13, cells[a][0], est, cells[a][1]), err(r13, cells[b][0], est, cells[b][1])
            corr.append(dict(estimator=est, kind=kind, a=str(a), b=str(b), corr=float(np.corrcoef(x, y)[0, 1])))
C = pd.DataFrame(corr)
C.to_csv(os.path.join(OUT, "e13_draw_corr.csv"), index=False)
print(C.groupby(["estimator", "kind"])["corr"].agg(["min", "median", "max", "count"]).round(3))
O = pd.read_csv(os.path.join(OUT, "e13_oos.csv"))
O = O[O.estimator.isin(["OLS_poly3", "OLS_eng", "Oracle"])]
dis = O[~O.agrees]
print("disagreeing rows:", len(dis))
print(dis.groupby(["graph", "gamma"]).size())
print(dis.groupby(["graph", "n"]).size())
print(dis.groupby("estimator").size())

# ---------------------------------------------------------------- 3. floor from the measured bias
g = {}
for (gk, gam), s in e9.groupby(["graph_kind", "mech_gamma"]):
    for est, t in s.groupby("estimator"):
        t = t.sort_values("graph_n")
        n = t.graph_n.values.astype(float)
        v = float(np.mean(n * t.sd.values ** 2))
        bprim = float(abs(t.bias.values[-1]))
        brms = float(np.sqrt(np.mean(t.bias.values[n >= 8000] ** 2)))
        g[(gk, gam, est)] = dict(v=v, b_prim=bprim, b_rms=brms)
rows = []
for r in O.itertuples():
    pr = {}
    for var in ("prim", "rms", "oracle0"):
        def mse(est):
            q = g[(r.graph, r.gamma, est)]
            b = q["b_prim"] if var in ("prim", "oracle0") else q["b_rms"]
            if var == "oracle0" and est == "Oracle":
                b = 0.0
            return b ** 2 + q["v"] / r.n
        pr[var] = 0.5 * np.log(mse(r.estimator) / mse("OLS_lin_f"))
    rows.append(dict(graph=r.graph, gamma=r.gamma, n=r.n, estimator=r.estimator, log_ratio=r.log_ratio, lo=r.lo, hi=r.hi, pred_nnls=r.pred_log_ratio, **{"pred_" + k: v for k, v in pr.items()}))
M = pd.DataFrame(rows)
res = {}
for var in ("nnls", "prim", "rms", "oracle0"):
    pcol = M["pred_" + var]
    diff = M.log_ratio - pcol
    sign = np.sign(M.log_ratio) == np.sign(pcol)
    ag = ((pcol >= M.lo) & (pcol <= M.hi)) | (sign & (diff.abs() < 0.15))
    M["agrees_" + var] = ag
    M["diff_" + var] = diff
    pc = M[(M.graph == "sbm") & (M.gamma == -0.6) & (M.estimator == "OLS_poly3")].set_index("n")
    res[var] = dict(agree=int(ag.sum()), n=len(M), median_abs_diff=float(diff.abs().median()), sign=int(sign.sum()),
                    interval_contains=int(((pcol >= M.lo) & (pcol <= M.hi)).sum()),
                    by_estimator={e: dict(agree=int(ag[M.estimator == e].sum()), median_abs_diff=float(diff[M.estimator == e].abs().median())) for e in ("OLS_poly3", "OLS_eng", "Oracle")},
                    primary_pred={int(n): float(pc.loc[n, "pred_" + var]) for n in pc.index}, primary_obs={int(n): float(pc.loc[n, "log_ratio"]) for n in pc.index})
M.to_csv(os.path.join(OUT, "e13_floor_from_bias.csv"), index=False)
print(json.dumps(res, indent=1))
# which term: predicted floor and variance against what E13 shows (per estimator and cell, at 64000 and 128000)
rows = []
for (gk, gam, est), q in g.items():
    for n in (64000, 128000):
        m = e13[(e13.graph_kind == gk) & (e13.mech_gamma == gam) & (e13.graph_n == n) & (e13.estimator == est)]
        if len(m) == 0:
            continue
        m = m.iloc[0]
        e = err(r13, m.cell, est, m.tau_true)
        rows.append(dict(graph=gk, gamma=gam, estimator=est, n=n, v_grid=q["v"], nsd2_obs=n * e.std(ddof=1) ** 2, b_grid=q["b_prim"], b_rms=q["b_rms"], abs_bias_obs=abs(e.mean()),
                         bias_se=e.std(ddof=1) / np.sqrt(len(e))))
T = pd.DataFrame(rows)
T["v_ratio"] = T.nsd2_obs / T.v_grid
T["b_ratio"] = T.abs_bias_obs / T.b_grid
T.to_csv(os.path.join(OUT, "e13_terms.csv"), index=False)
print(T.round(4).to_string())
print(T.groupby("estimator")[["v_ratio", "b_ratio"]].median().round(3))
save("e13_followup.json", dict(floor_from_bias=res))

# ---------------------------------------------------------------- 4. trend of the SD ratio in n; Oracle bias against n^-1/2
# one row per distinct (graph, n): the two gammas share the draws (part 2) and the Oracle rows are identical, so use gamma = -0.6 for the Oracle and for OLS_lin_f
trend = {}
for est in ("OLS_lin_f", "Oracle"):
    s = S[(S.estimator == est) & (S.gamma == -0.6)].copy()
    raws = []
    for r in s.itertuples():
        df, raw = (e9, r9) if r.src == "E9" else (e13, r13)
        m = df[(df.graph_kind == r.graph) & (df.mech_gamma == r.gamma) & (df.graph_n == r.n) & (df.estimator == est)].iloc[0]
        raws.append((err(raw, m.cell, est, m.tau_true), r.sd_pred))
    x = np.log2(s.n.values.astype(float))
    def slope(vals):
        return np.polyfit(x, np.log(vals), 1)[0]
    pt = slope(s.ratio.values)
    bs = []
    for _ in range(B):
        vals = np.array([e[rng.integers(0, len(e), len(e))].std(ddof=1) / p_ for e, p_ in raws])
        bs.append(slope(vals))
    trend[est] = dict(points=len(s), slope_log_ratio_per_doubling=float(pt), ci=[float(np.quantile(bs, .025)), float(np.quantile(bs, .975))],
                      pooled_ratio_mean=float(s.ratio.mean()), mean_by_n={int(k): float(v) for k, v in s.groupby("n").ratio.mean().items()})
print(json.dumps(trend, indent=1))
ob = S[(S.estimator == "Oracle") & (S.gamma == -0.6)][["src", "graph", "n", "abs_bias", "sd_emp"]].copy()
ob["bias_sqrt_n"] = ob.abs_bias * np.sqrt(ob.n)
ob["mc_se_sqrt_n"] = ob.sd_emp / np.sqrt(400) * np.sqrt(ob.n)
print(ob.round(3).to_string())
print("poly3 disagreeing rows:\n", dis[dis.estimator == "OLS_poly3"][["graph", "gamma", "n", "log_ratio", "lo", "hi", "pred_log_ratio", "obs_minus_pred"]].round(3).to_string())
ob.to_csv(os.path.join(OUT, "e13_oracle_bias_sqrt_n.csv"), index=False)
save("e13_followup.json", dict(floor_from_bias=res, sd_ratio_trend=trend))
