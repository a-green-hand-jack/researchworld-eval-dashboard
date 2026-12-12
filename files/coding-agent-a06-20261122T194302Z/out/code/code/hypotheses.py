"""Evaluates the pre-specified decision rules of DESIGN.md section 3 on the result tables; writes results/tables/hypotheses.json and
results/numbers.tex (LaTeX macros used by the paper). usage: python hypotheses.py TABLE_DIR OUT_TEX"""
import sys, json, numpy as np, pandas as pd
T, OUT = sys.argv[1], sys.argv[2]
g = pd.read_csv(f"{T}/gap.csv"); m = pd.read_csv(f"{T}/methods.csv"); c = pd.read_csv(f"{T}/claims.csv"); cp = pd.read_csv(f"{T}/compare.csv")
pr = pd.read_csv(f"{T}/gauss_pred.csv")
H = {}; M = {}   # verdict dict, macro dict
def mac(name, val, fmt="{:.1f}"): M[name] = fmt.format(val) if not isinstance(val, str) else val
def G(w, p, n, mm): r = g[(g.world == w) & (g["proc"] == p) & (g.n == n) & (g.m == mm)].iloc[0]; return r.gap, r.gap_se
for w in ["r15", "r05"]:
    if not (g.world == w).any(): continue
    # H1
    gp, se = G(w, "grid", 100, 90); H[f"H1_{w}"] = dict(gap=gp, ci=[gp - 1.96 * se, gp + 1.96 * se], supported=bool(gp - 1.96 * se > 0 and gp >= 2.0))
    mac(f"Hone{w}", gp); mac(f"HoneSE{w}", 1.96 * se, "{:.2f}")
    # H2a slope (m=90)
    d = g[(g.world == w) & (g["proc"] == "grid") & (g.m == 90)].sort_values("n"); x = np.log(d.n.values); y = np.log(d.gap.values); sey = d.gap_se.values / d.gap.values
    wts = 1 / sey ** 2; A = np.vstack([np.ones_like(x), x]).T; W = np.diag(wts); cov = np.linalg.inv(A.T @ W @ A); beta = cov @ A.T @ W @ y
    sl, sls = beta[1], np.sqrt(cov[1, 1]); H[f"H2a_{w}"] = dict(slope=sl, ci=[sl - 1.96 * sls, sl + 1.96 * sls], supported=bool(-0.8 <= sl <= -0.3), refuted=bool(sl > -0.2 or sl + 1.96 * sls >= 0))
    mac(f"slope{w}", sl, "{:.2f}"); mac(f"slopeSE{w}", 1.96 * sls, "{:.2f}")
    # H2b
    for n in (100, 200):
        a, sa = G(w, "grid", n, 90); b, sb = G(w, "grid", n, 5); dd = a - b; sd = np.hypot(sa, sb)
        H[f"H2b_{w}_n{n}"] = dict(diff=dd, ci=[dd - 1.96 * sd, dd + 1.96 * sd], supported=bool(dd - 1.96 * sd > 0))
    mono = True
    for n in (50, 100, 200, 400):
        v = [G(w, "grid", n, mm)[0] for mm in (2, 5, 15, 45, 90)]; mono &= all(v[i + 1] >= v[i] - 0.3 for i in range(4))
    H[f"H2b_{w}_monotone"] = bool(mono)
    # H2c
    q = g[(g.world == w) & (g["proc"] == "grid") & g.m.isin([2, 5, 15, 45, 90])].merge(pr[pr.world == w], on=["world", "n", "m"])
    q["ok"] = (q.pred - q.gap).abs() <= np.maximum(0.5, 0.25 * q.gap); H[f"H2c_{w}"] = dict(frac_ok=float(q.ok.mean()), cells=int(len(q)), max_abs_err=float((q.pred - q.gap).abs().max()), supported=bool(q.ok.mean() >= 0.8))
    H[f"H2c_{w}"]["frac_ok_pct"] = 100 * float(q.ok.mean())
    r_ = g[(g.world == w) & (g["proc"] == "grid") & (g.n == 100) & (g.m == 90)].iloc[0]; avg_ = pd.read_csv(f"{T}/world_stats.csv").set_index("world").loc[w, "mean_acc"]
    H[f"spurious_share_{w}_n100_m90"] = 100 * r_.gap / (r_.naive - avg_)
    mac(f"hctwo{w}", 100 * q.ok.mean(), "{:.0f}"); mac(f"hctwoerr{w}", (q.pred - q.gap).abs().max(), "{:.2f}")
    # H2d low spread vs random 18
    for n in (100, 200):
        a, sa = G(w, "grid_lowspread", n, 18); b, sb = G(w, "grid", n, 18); dd = a - b; sd = np.hypot(sa, sb)
        H[f"H2d_{w}_n{n}"] = dict(low_minus_high=dd, ci=[dd - 1.96 * sd, dd + 1.96 * sd], supported=bool(dd - 1.96 * sd > 0))
        mac(f"lowspread{w}n{n}", a, "{:.2f}"); mac(f"highspread{w}n{n}", b, "{:.2f}")
    # H5 reliability (grid, m in 15,45,90, n 50..400)
    rel = {}
    for k in ["m0", "m1_0.2", "m1_0.5", "m2", "m3", "m4", "m5", "m6", "m8"]:
        x = m[(m.world == w) & (m["proc"] == "grid") & (m.method == k) & m.m.isin([15, 45, 90])]
        if len(x) == 0: continue
        okb = bool(((x.bias - 1.96 * x.bias_se >= -1.0) & (x.bias + 1.96 * x.bias_se <= 1.0)).all()); okc = bool((x.cover >= 0.94).all())
        nfail = int((~((x.bias - 1.96 * x.bias_se >= -1.0) & (x.bias + 1.96 * x.bias_se <= 1.0))).sum()); rel[k] = dict(n_bias_fail=nfail, bias_ok=okb, cover_ok=okc, reliable=okb and okc, mean_width=float(x.width.mean()), mean_rmse=float(x.rmse.mean()), min_cover=float(x.cover.min()), max_abs_bias=float(x.bias.abs().max()), cells=int(len(x)))
    H[f"H5_{w}"] = rel
for w in ["r15", "r05"]:
    if not (g.world == w).any(): continue
    ws_ = pd.read_csv(f"{T}/world_stats.csv").set_index("world")
    r_ = g[(g.world == w) & (g["proc"] == "grid") & (g.n == 100) & (g.m == 90)].iloc[0]
    H[f"tune_gain_{w}_n100_m90"] = r_.true_sel - ws_.loc[w, "mean_acc"]; H[f"rep_gain_{w}_n100_m90"] = r_.naive - ws_.loc[w, "mean_acc"]
    H[f"H2a_{w}"]["ci_half"] = (H[f"H2a_{w}"]["ci"][1] - H[f"H2a_{w}"]["ci"][0]) / 2
    H[f"ratio_m90_m15_{w}_n100"] = G(w, "grid", 100, 90)[0] / G(w, "grid", 100, 15)[0]
    thv = np.load(f"/work/results/tables/theta_{w}.npy"); H[f"subg_{w}_n100_m90"] = 100 * np.sqrt(np.log(90) / (2 * 100))
    H[f"subg_ratio_{w}"] = H[f"subg_{w}_n100_m90"] / G(w, "grid", 100, 90)[0]
    for n in (100, 200):
        if f"H2d_{w}_n{n}" in H:
            H[f"H2d_{w}_n{n}"]["low"] = G(w, "grid_lowspread", n, 18)[0]; H[f"H2d_{w}_n{n}"]["high"] = G(w, "grid", n, 18)[0]
    for n in (50, 100, 200, 400):
        a = m[(m.world == w) & (m["proc"] == "grid") & (m.n == n) & (m.m == 90)].set_index("method")
        H[f"holdout_cost_{w}_n{n}"] = a.loc["sel_truth_full", "truth"] - a.loc["sel_truth_m1_0.5", "truth"]
json.dump(H, open(f"{T}/hypotheses.json", "w"), indent=1, default=float)
open(OUT, "w").write("% generated by code/hypotheses.py -- do not edit\n" + "".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in M.items()))
print(json.dumps(H, indent=1, default=float)[:6000])
