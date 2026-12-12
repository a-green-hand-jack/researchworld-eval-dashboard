"""Tests of the claims frozen in prereg/PREREG_v2b.md (C8 boundary exponent across arms, C9 delay slopes, C10 ws vs standard).
usage: python -m analysis.claims_v2b --runs tables/runs.csv --out results/claims_v2b [--reps 1000]
Arms (all real labels, D95/theta=10):  std53 = main1 standard (all seeds); p43 = tier1b p=43 standard; ws = tier1b ws p=53 plus main1 d=32 cells at the ws f (ws == standard at d=32);
std_ws_cells = main1 standard on the ws cells (d in ws widths, n in ws n), seeds 3000-3005 only (the paired comparison)."""
import argparse, json, os
import numpy as np, pandas as pd
from analysis.pass1 import km_median

WS_N = (1124, 1404, 1966); WS_D = (16, 23, 32, 45, 64, 91, 128); PAIR_SEEDS = tuple(range(3000, 3006))

def arms(R, ns=WS_N):
    real = R[R.label == "real"]
    std53 = real[(real.phase == "main1") & (real.p == 53) & (real.parametrization == "standard")]
    p43 = real[real.phase.isin(("tier1b", "tier1c")) & (real.p == 43) & (real.parametrization == "standard")]
    ws = pd.concat([real[real.phase.isin(("tier1b", "tier1c")) & (real.p == 53) & (real.parametrization == "width-stable")],
                    std53[(std53.d_model == 32) & std53.n_train.isin(ns)]])
    ws = ws[ws.seed.isin(PAIR_SEEDS) & ws.n_train.isin(ns)]
    sw = std53[std53.d_model.isin(WS_D) & std53.n_train.isin(ns) & std53.seed.isin(PAIR_SEEDS)]
    return dict(std53=std53, p43=p43, ws=ws, std_ws_cells=sw)

def slope_fe(df, y):
    """OLS slope of ln y on ln d with a fixed effect per n (within-n demeaning); nan if no n has two widths."""
    df = df[np.isfinite(df[y])]
    if len(df) < 3: return np.nan
    x = np.log(df.d_model.to_numpy(float)); z = np.log(df[y].to_numpy(float)); g = df.n_train.to_numpy()
    xs = x - pd.Series(x).groupby(g).transform("mean").to_numpy(); zs = z - pd.Series(z).groupby(g).transform("mean").to_numpy()
    den = (xs ** 2).sum()
    return float((xs * zs).sum() / den) if den > 0 else np.nan

def cellkm_slope(df):
    """slope of ln(KM median t_val95 of the cell) on ln d with n fixed effect (all fitted runs; censored runs count at ended_step as not-observed)."""
    rows = []
    for (d, n), g in df[df.t_train99.notna()].groupby(["d_model", "n_train"]):
        m = km_median(g.t_val95.fillna(g.ended_step).to_numpy(), (~g.val95_censored.astype(bool)).to_numpy())
        if np.isfinite(m): rows.append(dict(d_model=d, n_train=n, m=m))
    return slope_fe(pd.DataFrame(rows), "m") if rows else np.nan

STATS = {
    "C9a_s_t_train99": lambda df: slope_fe(df[df.t_train99.notna()], "t_train99"),
    "C9b_s_t_val95_nonD": lambda df: slope_fe(df[(df.D95_theta10 == 0) & df.t_val95.notna()], "t_val95"),
    "C9b_s_t_val95_cellKM": cellkm_slope,
}

def resample(df, rng, by_seed_map=None):
    out = []
    for _, g in df.groupby(["d_model", "n_train"]):
        out.append(g.iloc[rng.integers(0, len(g), len(g))])
    return pd.concat(out)

def resample_paired(dfs, rng):
    """same seed draw within each (d,n) cell applied to every arm in dfs (arms share the seeds)."""
    keys = sorted(set.intersection(*[set(map(tuple, d[["d_model", "n_train"]].drop_duplicates().to_numpy())) for d in dfs]))
    out = [[] for _ in dfs]
    for k in keys:
        gs = [d[(d.d_model == k[0]) & (d.n_train == k[1])].set_index("seed") for d in dfs]
        seeds = sorted(set.intersection(*[set(g.index) for g in gs]))
        draw = rng.choice(seeds, len(seeds))
        for i, g in enumerate(gs): out[i].append(g.loc[draw].reset_index())
    return [pd.concat(o) for o in out]

def label(lo, hi, neg="falls", pos="rises"):
    if not np.isfinite(lo): return "not estimable"
    return neg if hi < 0 else pos if lo > 0 else "flat (CI contains 0)"

def ci(x):
    x = np.asarray(x, float); x = x[np.isfinite(x)]
    return (float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))) if len(x) > 50 else (np.nan, np.nan)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", default="tables/runs.csv"); ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=1000); ap.add_argument("--seed", type=int, default=0); a = ap.parse_args()
    R = pd.read_csv(a.runs); A = arms(R); rng = np.random.default_rng(a.seed); os.makedirs(a.out, exist_ok=True); res = {}
    # C9: per arm slopes
    for name in ("std53", "p43", "ws", "std_ws_cells"):
        df = A[name]
        if len(df) == 0: res[name] = "not run / no data"; continue
        res[name] = {}
        boots = {k: [] for k in STATS}
        for _ in range(a.reps):
            b = resample(df, rng)
            for k, f in STATS.items(): boots[k].append(f(b))
        for k, f in STATS.items():
            lo, hi = ci(boots[k]); res[name][k] = dict(est=f(df), ci=[lo, hi], label=label(lo, hi), n_runs=int(len(df)))
    # C10: paired ws vs standard on the common cells
    if len(A["ws"]) and len(A["std_ws_cells"]):
        w, s = A["ws"], A["std_ws_cells"]; c10 = {}
        bd = {k: [] for k in ("a_ws", "a_std", "a_diff", "dP", "dPslope")}
        def dP_stats(w, s):
            Pw = w.groupby(["d_model", "n_train"]).D95_theta10.apply(lambda z: z.astype(float).mean()); Ps = s.groupby(["d_model", "n_train"]).D95_theta10.apply(lambda z: z.astype(float).mean())
            j = pd.concat([Pw.rename("w"), Ps.rename("s")], axis=1).dropna(); dP = (j.w - j.s).astype(float)
            sel = ((j.w > .05) & (j.w < .95)) | ((j.s > .05) & (j.s < .95)); m = dP[sel].mean() if sel.sum() >= 6 else dP.mean()
            ld = np.log(np.array([i[0] for i in j.index], float)); sl = np.polyfit(ld, dP.to_numpy(), 1)[0] if len(set(ld)) > 1 and len(j) > 2 else np.nan
            return m, sl, int(sel.sum()), len(j)
        sw0, ss0 = slope_fe(w[w.t_train99.notna()], "t_train99"), slope_fe(s[s.t_train99.notna()], "t_train99")
        m0, sl0, nsel, ncell = dP_stats(w, s)
        for _ in range(a.reps):
            bw, bs = resample_paired([w, s], rng)
            x, y = slope_fe(bw[bw.t_train99.notna()], "t_train99"), slope_fe(bs[bs.t_train99.notna()], "t_train99")
            bd["a_ws"].append(x); bd["a_std"].append(y); bd["a_diff"].append(x - y)
            m, sl, _, _ = dP_stats(bw, bs); bd["dP"].append(m); bd["dPslope"].append(sl)
        cws, cd = ci(bd["a_ws"]), ci(bd["a_diff"]); half = abs(ss0) / 2
        if not np.isfinite(cws[0]) or not np.isfinite(cd[0]): a10 = "not estimable"
        elif cws[0] <= 0 <= cws[1] and (cd[0] > 0 or cd[1] < 0) and abs(sw0) < half: a10 = "removed"
        elif (cws[0] > 0 or cws[1] < 0) and np.sign(sw0) == np.sign(ss0) and abs(sw0) >= half: a10 = "persists"
        else: a10 = "partly removed / inconclusive"
        cp = ci(bd["dP"]); b10 = "not estimable" if not np.isfinite(cp[0]) or not np.isfinite(sl0) else "unchanged" if (cp[0] >= -.10 and cp[1] <= .10) else "shifted" if ((cp[0] > 0 or cp[1] < 0) and abs(m0) >= .10) else "inconclusive"
        res["C10"] = dict(C10a=dict(s_ws=sw0, s_ws_ci=cws, s_std=ss0, s_std_ci=ci(bd["a_std"]), diff_ci=cd, verdict=a10),
                          C10b=dict(mean_dP=m0, ci=cp, n_unsaturated_cells=nsel, n_cells=ncell, dP_slope_on_lnd=sl0, dP_slope_ci=ci(bd["dPslope"]), verdict=b10))
    # C8: delta from boundary_delta.json of each arm's analysis.boundaries run, compared by draws (files written by analysis.boundaries): see results README.
    json.dump(res, open(f"{a.out}/claims_v2b.json", "w"), indent=1, default=float)
    print(json.dumps(res, indent=1, default=float))

if __name__ == "__main__":
    main()
