"""Tests frozen in prereg/PREREG_v2c.md: C10a with the 'reversed' label, E_fit/E_val difference (S1), S5 race consistency, C10b on the extended ws grid, C11 (wd / lr at one width).
usage: python -m analysis.claims_v2c --runs tables/runs.csv --out DIR [--reps 1000] [--only s5_std53,s1,c10,c11]
Arms and the paired-seed resampling are those of analysis.claims_v2b; nothing here is tuned on ws/p=43 data."""
import argparse, json, os
import numpy as np, pandas as pd
from analysis.pass1 import km_median
from analysis.boundaries import delta_runs, n_hi_runs
from analysis.claims_v2b import arms, slope_fe, cellkm_slope, resample, resample_paired, ci, PAIR_SEEDS, WS_D

WS_N_EXT = (983, 1124, 1264, 1404, 1545, 1966)       # ws f = .35,.40,.45,.50,.55,.70 (v2c)
WS_N_V2B = (1124, 1404, 1966)
S5_DMIN = 32

def cell_med(df, col):
    """per-(d,n) median over fitted runs (t_train99 observed): t_train99 plain median; t_val95 Kaplan-Meier median with censored runs at ended_step (as v2b cellkm_slope)."""
    rows = []
    for (d, n), g in df[df.t_train99.notna()].groupby(["d_model", "n_train"]):
        m = float(np.median(g.t_train99)) if col == "t_train99" else km_median(g.t_val95.fillna(g.ended_step).to_numpy(), (~g.val95_censored.astype(bool)).to_numpy())
        if np.isfinite(m) and m > 0: rows.append(dict(d_model=d, n_train=n, m=m))
    return pd.DataFrame(rows, columns=["d_model", "n_train", "m"])

def fe_slope(c, x, g, y="m"):
    """slope of ln y on ln x with a fixed effect per g (within-g demeaning); nan if no group has two x values."""
    if len(c) < 3: return np.nan
    xv = np.log(c[x].to_numpy(float)); zv = np.log(c[y].to_numpy(float)); gv = c[g].to_numpy()
    xs = xv - pd.Series(xv).groupby(gv).transform("mean").to_numpy(); zs = zv - pd.Series(zv).groupby(gv).transform("mean").to_numpy()
    den = (xs ** 2).sum()
    return float((xs * zs).sum() / den) if den > 0 else np.nan

def s5_stats(df, dmin=S5_DMIN):
    """E_fit = -dln t_train99/dln d, E_val = -dln t_val95/dln d (both: cell medians, fixed effect per n), a = -dln t_val95/dln n (fixed effect per d), delta (n_hi ~ d^delta), all over d >= dmin;
    gap = delta - (E_fit - E_val)/a."""
    df = df[df.d_model >= dmin]
    ct, cv = cell_med(df, "t_train99"), cell_med(df, "t_val95")
    Ef, Ev, a = -fe_slope(ct, "d_model", "n_train"), -fe_slope(cv, "d_model", "n_train"), -fe_slope(cv, "n_train", "d_model")
    dl, ncross = delta_runs(df)
    return dict(E_fit=Ef, E_val=Ev, a=a, delta=dl, pred=(Ef - Ev) / a if a and np.isfinite(a) else np.nan,
                gap=dl - (Ef - Ev) / a if a and np.isfinite(a) else np.nan, n_cross_d=ncross)

def boot_stats(df, fn, reps, rng):
    keys = list(fn(df).keys()); B = {k: [] for k in keys}
    for _ in range(reps):
        r = fn(resample(df, rng))
        for k in keys: B[k].append(r[k])
    return B

def summarize(est, B, extra=None):
    out = {}
    for k, v in est.items():
        if k == "n_cross_d": out[k] = v; continue
        lo, hi = ci(B[k]); out[k] = dict(est=v, ci=[lo, hi], finite_frac=float(np.isfinite(np.asarray(B[k], float)).mean()))
    return out

def s5(df, reps, rng):
    est = s5_stats(df); B = boot_stats(df, s5_stats, reps, rng); out = summarize(est, B)
    g = out["gap"]["ci"]
    out["verdict"] = "not estimable" if not np.isfinite(g[0]) or not np.isfinite(est["gap"]) else ("consistent (CI of gap contains 0)" if g[0] <= 0 <= g[1] else "inconsistent (CI of gap excludes 0)")
    out["n_runs"] = int(len(df)); out["dmin"] = S5_DMIN
    out["all_d"] = {k: v for k, v in s5_stats(df, 0).items()}                  # secondary: all widths, point values only
    return out

def a10_label(sw, ss, cws, cd):
    """v2b C10a rule plus the v2c label 'reversed' (CI of s_ws excludes 0 with the sign opposite to s_std)."""
    if not (np.isfinite(cws[0]) and np.isfinite(cd[0]) and np.isfinite(ss) and np.isfinite(sw)): return "not estimable"
    half = abs(ss) / 2
    if cws[0] <= 0 <= cws[1] and (cd[0] > 0 or cd[1] < 0) and abs(sw) < half: return "removed"
    if (cws[0] > 0 or cws[1] < 0) and np.sign(sw) == np.sign(ss) and abs(sw) >= half: return "persists"
    if (cws[0] > 0 or cws[1] < 0) and np.sign(sw) == -np.sign(ss): return "reversed"
    return "partly removed / inconclusive"

def dP_stats(w, s):
    Pw = w.groupby(["d_model", "n_train"]).D95_theta10.apply(lambda z: z.astype(float).mean()); Ps = s.groupby(["d_model", "n_train"]).D95_theta10.apply(lambda z: z.astype(float).mean())
    j = pd.concat([Pw.rename("w"), Ps.rename("s")], axis=1).dropna(); dP = (j.w - j.s).astype(float)
    sel = ((j.w > .05) & (j.w < .95)) | ((j.s > .05) & (j.s < .95)); m = dP[sel].mean() if sel.sum() >= 6 else dP.mean()
    return float(m), int(sel.sum()), len(j)

def ws_vs_std(A, ns, reps, rng):
    """C10a (+reversed), S1 exponent differences, C10b, on the cells with n in ns (WS_N_V2B = v2b primary; WS_N_EXT = v2c extended grid)."""
    w = A["ws"][A["ws"].n_train.isin(ns)]; s = A["std_ws_cells"][A["std_ws_cells"].n_train.isin(ns)]
    if len(w) == 0 or len(s) == 0: return "no data"
    sts = {"t_train99": lambda z: slope_fe(z[z.t_train99.notna()], "t_train99"),
           "t_val95_nonD": lambda z: slope_fe(z[(z.D95_theta10 == 0) & z.t_val95.notna()], "t_val95"),
           "t_val95_cellKM": cellkm_slope}
    est = {k: (f(w), f(s)) for k, f in sts.items()}; m0, nsel, ncell = dP_stats(w, s)
    B = {k: ([], [], []) for k in sts}; bP = []
    for _ in range(reps):
        bw, bs = resample_paired([w, s], rng)
        for k, f in sts.items():
            x, y = f(bw), f(bs); B[k][0].append(x); B[k][1].append(y); B[k][2].append(x - y)
        bP.append(dP_stats(bw, bs)[0])
    out = {}
    for k in sts:
        cws, cs, cd = ci(B[k][0]), ci(B[k][1]), ci(B[k][2]); sw, ss = est[k]
        row = dict(s_ws=sw, s_ws_ci=cws, s_std=ss, s_std_ci=cs, diff=sw - ss, diff_ci=cd)
        if k == "t_train99":
            row["C10a_verdict"] = a10_label(sw, ss, cws, cd)
            # S1 (A1): E_fit,ws < E_fit,std  <=> s_ws - s_std > 0 with CI above 0
            row["S1_verdict"] = "not estimable" if not np.isfinite(cd[0]) else "E_fit,ws < E_fit,std (A1 form holds)" if cd[0] > 0 else "E_fit,ws > E_fit,std (opposite)" if cd[1] < 0 else "slopes equal (CI of difference contains 0): S1 refuted"
        out[k] = row
    cp = ci(bP)
    out["C10b"] = dict(mean_dP=m0, ci=cp, n_unsaturated_cells=nsel, n_cells=ncell, n_values=list(ns),
                       verdict="not estimable" if not np.isfinite(cp[0]) else "unchanged" if (cp[0] >= -.10 and cp[1] <= .10) else "shifted" if ((cp[0] > 0 or cp[1] < 0) and abs(m0) >= .10) else "inconclusive")
    pc = []
    for (d, n), g in w.groupby(["d_model", "n_train"]):
        gs = s[(s.d_model == d) & (s.n_train == n)]
        pc.append(dict(d_model=d, n_train=n, P_ws=float(g.D95_theta10.astype(float).mean()), P_std=float(gs.D95_theta10.astype(float).mean()) if len(gs) else np.nan, n_seeds=len(g)))
    out["per_cell_P"] = pc
    return out

def knob_arm(runs, knob, levels, base, d, pair_seeds=PAIR_SEEDS):
    """frames per level of a knob (wd or lr) at width d; the base level comes from the main1 standard cells of the same width (seeds 3000-3005)."""
    real = runs[(runs.label == "real") & (runs.d_model == d) & (runs.parametrization == "standard") & (runs.p == 53) & runs.seed.isin(pair_seeds)]
    other = {"wd": "lr", "lr": "wd"}[knob]; fixed = 3e-3 if other == "lr" else 1.0
    real = real[np.isclose(real[other], fixed)]
    return {lv: real[np.isclose(real[knob], lv) & (real.phase == ("main1" if np.isclose(lv, base) else "c11"))] for lv in levels}

def c11(R, knob, levels, base, d, reps, rng, predicted):
    """slope of ln n_hi on ln knob (levels, OLS), paired-seed bootstrap; mechanism slopes of ln t_train99 / ln t_val95 on ln knob with fixed effect per n."""
    fr = knob_arm(R, knob, levels, base, d)
    if any(len(v) == 0 for v in fr.values()): return {"status": "no data for levels %s" % [lv for lv, v in fr.items() if len(v) == 0]}
    lv = list(levels); x = np.log(lv)
    def stats(dfs):
        nh = [n_hi_runs(z)[d] for z in dfs]; nv = np.array([v[0] for v in nh], float)
        sl = np.polyfit(x, np.log(nv), 1)[0] if np.isfinite(nv).all() else np.nan
        al = pd.concat([z.assign(k=l) for z, l in zip(dfs, lv)])
        ct = al[al.t_train99.notna()]; cv = al[al.t_val95.notna()]
        mech = {}
        for name, z, col in (("t_train99", ct, "t_train99"), ("t_val95", cv, "t_val95")):
            zz = z.copy(); zz["m"] = zz[col]; mech[name] = fe_slope(zz, "k", "n_train")
        return dict(slope_n_hi=sl, **{f"n_hi@{l}": v for l, v in zip(lv, nv)}, mech_t_train99=mech["t_train99"], mech_t_val95=mech["t_val95"])
    est = stats([fr[l] for l in lv]); B = {k: [] for k in est}
    for _ in range(reps):
        b = resample_paired([fr[l] for l in lv], rng); r = stats(b)
        for k in est: B[k].append(r[k])
    out = summarize(est, B); out["predicted_slope_n_hi"] = predicted; out["n_runs"] = {str(l): int(len(fr[l])) for l in lv}
    c = out["slope_n_hi"]["ci"]
    if knob == "wd":
        out["verdict"] = "not estimable" if not np.isfinite(c[0]) else "refuted (CI contains 0 or above: the boundary does not move with wd)" if c[1] >= 0 else ("supported in direction; predicted size inside CI" if c[0] <= predicted <= c[1] else "supported in direction; size outside CI")
    else:
        out["verdict"] = "not estimable" if not np.isfinite(c[0]) else "invariant (CI contains 0)" if c[0] <= 0 <= c[1] else "n_hi moves with lr (invariance refuted)"
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", default="tables/runs.csv"); ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=1000); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--only", default="s5_std53,s5_p43,s5_ws,ws_vs_std,c11_wd,c11_lr"); ap.add_argument("--pass1_only", action="store_true", help="std53 restricted to seeds 3000-3005")
    ap.add_argument("--pred_wd", type=float, default=float("nan")); ap.add_argument("--c11_d", type=int, default=64)
    a = ap.parse_args(); R = pd.read_csv(a.runs); A = arms(R, WS_N_EXT); A_v2b = arms(R, WS_N_V2B); rng = np.random.default_rng(a.seed); os.makedirs(a.out, exist_ok=True); res = {}
    only = set(a.only.split(","))
    std = A["std53"][A["std53"].seed.isin(PAIR_SEEDS)] if a.pass1_only else A["std53"]
    for name, df in (("s5_std53", std), ("s5_p43", A["p43"]), ("s5_ws", A["ws"])):
        if name in only: res[name] = s5(df, a.reps, rng) if len(df) else "no data"
    if "ws_vs_std" in only:
        res["ws_vs_std_v2b_cells"] = ws_vs_std(A_v2b, WS_N_V2B, a.reps, rng); res["ws_vs_std_extended_cells"] = ws_vs_std(A, WS_N_EXT, a.reps, rng)
    if "c11_wd" in only: res["c11_wd"] = c11(R, "wd", (0.5, 1.0, 2.0), 1.0, a.c11_d, a.reps, rng, a.pred_wd)
    if "c11_lr" in only: res["c11_lr"] = c11(R, "lr", (1.5e-3, 3e-3, 6e-3), 3e-3, a.c11_d, a.reps, rng, 0.0)
    json.dump(res, open(f"{a.out}/claims_v2c.json", "w"), indent=1, default=float); print(json.dumps(res, indent=1, default=float))

if __name__ == "__main__":
    main()
