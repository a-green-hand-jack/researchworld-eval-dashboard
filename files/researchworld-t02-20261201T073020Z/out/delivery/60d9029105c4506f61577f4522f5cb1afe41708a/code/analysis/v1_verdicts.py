"""Verdicts of two frozen v1 rules that had no output file: P2's G(f) clause and P3's top-two-widths slope (prereg/PREREG.md section 3, a52be2b).
usage: python -m analysis.v1_verdicts --runs tables/runs.csv --out DIR [--reps 1000]
Arms: std53 on its pass-1 seeds (3000-3005, the data the v1 rules were frozen for; confirmatory-as-registered, tested after pass 1) and on all 10 seeds (replication), p43 and ws (outside v1's scope: exploratory, same code).
Resampling: seeds within (d, n) cells, as analysis.claims_v2b. Read the definitions in the docstrings: the prereg wording leaves choices and these are the ones taken here.

G(f): median over runs that reached val 0.95 (t_val95 observed, not censored) at d >= 91 of the run's maximum held-out accuracy, per grid f. P2's refutation clause
 'G(f) varies by > 0.02 across f >= f_min beyond its bootstrap CI' is read as: some pair of f in {.3,.5,.7} that is on the grid and >= f_min has |G(f_i) - G(f_j)| whose bootstrap 95 % CI lies wholly above 0.02
 (and, reported beside it, the plain point differences). f_min = smallest f that is diagnostic (pass1.diagnostic_n: at some width at least half of the runs reach val 0.95 within the budget).
P3: delay/tau of a run = delay_over_tau95 = (t_val95 - t_train99)/tau, tau = 1/(lr*wd); cell value = Kaplan-Meier median (censored runs at ended_step, as analysis.pass1.delay_table).
 R3 cell = the median fitted run of the cell has regime95 R3. Qualifying width at a given n = R3 cell with >= 50 % of its fitted runs uncensored. Per n with >= 2 qualifying widths:
 slope_n = d ln(delay/tau) / d ln d between the two LARGEST qualifying widths (top-two-doubling slope). Statistic = median over those n of slope_n (the number of n is reported), CI by the bootstrap.
 Also the within-n fixed-effect slope of ln(delay/tau) on ln d over all qualifying cells, and the share of n (with >= 3 qualifying widths) whose cell medians rise monotonically in d.
 Verdict by the frozen words: CI contains 0 -> plateau consistent; CI above 0 -> plateau refuted; CI below 0 -> P3 refuted (falling delay)."""
import argparse, json, os
import numpy as np, pandas as pd
from analysis.pass1 import km_median, diagnostic_n
import analysis.pass1 as p1
from analysis.claims_v2b import arms, resample, ci, PAIR_SEEDS
from analysis.claims_v2c import WS_N_EXT, fe_slope

FS = (0.3, 0.5, 0.7)


def G_table(df):
    g = df[(df.d_model >= 91) & df.t_val95.notna() & ~df.val95_censored.astype(bool)]
    return {round(float(f), 2): float(np.median(z.max_val_acc)) for f, z in g.groupby("train_frac")}


def g_stats(df):
    G = G_table(df); out = {f"G@{f}": v for f, v in G.items()}
    for i, a in enumerate(FS):
        for b in FS[i + 1:]:
            out[f"dG@{a}-{b}"] = G[a] - G[b] if a in G and b in G else np.nan
    return out


def p2_G(df, reps, rng):
    p1.CCOL = "val95_censored"; diag = diagnostic_n(df)
    fmin = min(float(df[df.n_train == n].train_frac.iloc[0]) for n in diag) if diag else np.nan
    est = g_stats(df); B = {}
    for _ in range(reps):
        r = g_stats(resample(df, rng))
        for k in set(est) | set(r): B.setdefault(k, []).append(r.get(k, np.nan))
    out = {k: dict(est=est.get(k, np.nan), ci=list(ci(B[k]))) for k in sorted(B)}
    onf = [f for f in FS if f >= fmin - 0.005 and f"G@{f}" in est]
    pairs = [(a, b) for i, a in enumerate(onf) for b in onf[i + 1:]]
    rows = []
    for a, b in pairs:
        k = f"dG@{a}-{b}"; lo, hi = out[k]["ci"]; e = est[k]
        rows.append(dict(pair=[a, b], diff=e, ci=[lo, hi], point_gt_0p02=bool(abs(e) > 0.02), ci_wholly_beyond_0p02=bool(np.isfinite(lo) and (lo > 0.02 or hi < -0.02))))
    out["f_min"] = fmin; out["f_on_grid_and_ge_f_min"] = onf; out["pairs"] = rows
    out["n_runs_used_d_ge_91"] = int(((df.d_model >= 91) & df.t_val95.notna() & ~df.val95_censored.astype(bool)).sum())
    out["verdict"] = ("not computable (fewer than two of f in {.3,.5,.7} on the grid at f >= f_min with runs at d >= 91)" if len(onf) < 2 else
                      "P2 refuted on the G(f) clause (CI wholly beyond 0.02)" if any(r["ci_wholly_beyond_0p02"] for r in rows) else
                      "G(f) clause not triggered: no pair differs beyond 0.02 by its CI" + ("; point differences exceed 0.02 for %s" % [r["pair"] for r in rows if r["point_gt_0p02"]] if any(r["point_gt_0p02"] for r in rows) else ""))
    return out


def cell_stats(df):
    """per (d, n) cell: KM median of delay/tau (fitted runs), uncensored share, median regime."""
    rows = []
    for (d, n), g in df[df.t_train99.notna()].groupby(["d_model", "n_train"]):
        tau = 1 / (g.lr.iloc[0] * g.wd.iloc[0]); ev = (~g.val95_censored.astype(bool)).to_numpy()
        t = ((g.t_val95.fillna(g.ended_step) - g.t_train99) / tau).to_numpy()
        m = km_median(t, ev)
        reg = g.regime95.value_counts()
        rows.append(dict(d_model=d, n_train=n, m=m, unc=ev.mean(), r3=bool(reg.get("R3", 0) >= len(g) / 2 and reg.idxmax() == "R3")))
    return pd.DataFrame(rows)


def p3_stats(df):
    c = cell_stats(df)
    q = c[c.r3 & (c.unc >= 0.5) & np.isfinite(c.m) & (c.m > 0)]
    sl, mono, nm = [], 0, 0
    for n, g in q.groupby("n_train"):
        g = g.sort_values("d_model")
        if len(g) >= 2:
            a, b = g.iloc[-2], g.iloc[-1]; sl.append(np.log(b.m / a.m) / np.log(b.d_model / a.d_model))
        if len(g) >= 3:
            nm += 1; mono += int(np.all(np.diff(g.m.to_numpy()) > 0))
    fe = fe_slope(q.assign(), "d_model", "n_train", "m") if len(q) >= 3 else np.nan
    return dict(top2_slope_median=float(np.median(sl)) if sl else np.nan, top2_slope_mean=float(np.mean(sl)) if sl else np.nan, n_n_top2=len(sl),
                fe_slope_all_R3_cells=fe, monotone_share=mono / nm if nm else np.nan, n_n_ge3=nm, n_R3_cells=int(c.r3.sum()), n_qualifying_cells=len(q))


def p3(df, reps, rng):
    est = p3_stats(df); B = {k: [] for k in est}
    for _ in range(reps):
        r = p3_stats(resample(df, rng))
        for k in est: B[k].append(r[k])
    out = {k: (dict(est=v, ci=list(ci(B[k]))) if k not in ("n_n_top2", "n_n_ge3", "n_R3_cells", "n_qualifying_cells") else v) for k, v in est.items()}
    lo, hi = out["top2_slope_median"]["ci"]
    out["verdict_top2"] = "not estimable" if not np.isfinite(lo) else "plateau refuted (slope CI above 0)" if lo > 0 else "P3 refuted (slope CI below 0: delay falls with d)" if hi < 0 else "plateau consistent (slope CI contains 0)"
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", default="tables/runs.csv"); ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=1000); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--only", default="std53_pass1,std53_all,p43,ws")
    a = ap.parse_args(); R = pd.read_csv(a.runs); A = arms(R, WS_N_EXT); rng = np.random.default_rng(a.seed); os.makedirs(a.out, exist_ok=True)
    frames = {"std53_pass1": A["std53"][A["std53"].seed.isin(PAIR_SEEDS)], "std53_all": A["std53"], "p43": A["p43"], "ws": A["ws"]}
    res = {}
    for name in a.only.split(","):
        df = frames[name]; res[name] = dict(n_runs=int(len(df)), seeds=sorted(map(int, df.seed.unique())), P2_G=p2_G(df, a.reps, rng), P3=p3(df, a.reps, rng))
    json.dump(res, open(f"{a.out}/v1_verdicts_{'_'.join(a.only.split(','))}.json", "w"), indent=1, default=float); print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
