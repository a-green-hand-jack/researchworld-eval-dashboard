"""N control for R1 (post hoc): R1 statistics at N in {80, 200, 500, full} models of the OLLB boards (m = 6 benchmarks, m = 39 sub-tasks).  usage: nsub.py RAWDIR TABLES_DIR
reads RAWDIR/nsub_<board>_N<N>_d<draw>.csv (scripts/run_nsub.py) and, for N = full, the R1 runs RAWDIR/r1_<board>*.csv and r1x_<board>*.csv (c in 1..5 only).
Per (board, N, rule, c): targets' paired breadth-fraction difference to the mean family (as in verdicts.py: infeasible counts as breadth fraction 1, targets already first under the rule or the reference dropped),
averaged over the random-model draws of that N (one value per target), share of targets needing strictly more breadth, and the cluster-bootstrap CI (family of the target, incumbent; union, MIN_CLUSTERS=5).
Writes TABLES_DIR/nsub_r1.csv (per N) and nsub_draws.csv (per draw: share, median B*).  Post hoc control; not part of the pre-specified verdicts."""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from stats import cluster_mean_ci
from families import fam_map
RAW, T = sys.argv[1], sys.argv[2]
NB = int(os.environ.get("NBOOT", 2000))
BOARD = {"m6raw": "ollb_bench_raw", "m39": "ollb_sub"}
CS = (1.0, 1.5, 2.0, 3.0, 5.0); MEDT = ["median", "plurality", "copeland"]
rows, drows = [], []
for name in ("m6raw", "m39"):
    ref = "meanh" if name == "m39" else "mean"
    parts = []
    for f in glob.glob(f"{RAW}/nsub_{name}_N*_d*.csv"): parts.append(pd.read_csv(f))
    full = pd.concat([pd.read_csv(f) for f in glob.glob(f"{RAW}/r1_{name}*.csv") + glob.glob(f"{RAW}/r1x_{name}*.csv")]); full = full[(full.objective == "breadth") & full.c.isin(CS)].copy()
    full["N"] = 99999; full["draw"] = 0; parts.append(full)
    d = pd.concat(parts, ignore_index=True)
    b, fam = fam_map(name)
    off = np.argsort(-b["official"], kind="stable"); names = b["names"]
    d["kf"] = np.where(d.feasible, d.k / d.m, 1.0)
    for (N, dr, c), g in d.groupby(["N", "draw", "c"]):
        K = g.pivot_table(index=["target"], columns="rule", values="kf"); G = g.pivot_table(index=["target"], columns="rule", values="gap0")
        for rule in MEDT + ["zmean"]:
            use = (G[[ref, rule]] > 0).all(axis=1); diff = (K[rule] - K[ref])[use]
            drows.append(dict(board=BOARD[name], N=int(N), draw=int(dr), c=c, rule=rule, n_targets=int(use.sum()), share_more_breadth=float((diff > 1e-12).mean()) if len(diff) else np.nan,
                              mean_diff_kfrac=float(diff.mean()) if len(diff) else np.nan, med_Bstar_meanfam=float(g.med_Bstar_meanfam.iloc[0]) if "med_Bstar_meanfam" in g else np.nan))
    dd = pd.DataFrame([r for r in drows if r["board"] == BOARD[name]])
    # per target, average over draws (a target dropped in some draw is averaged over the draws where it counts)
    for (N, c, rule), _ in dd.groupby(["N", "c", "rule"]):
        per = []
        for (dr,), g in d[(d.N == N) & (d.c == c)].groupby(["draw"]):
            K = g.pivot_table(index=["target"], columns="rule", values="kf"); G = g.pivot_table(index=["target"], columns="rule", values="gap0")
            use = (G[[ref, rule]] > 0).all(axis=1); per.append((K[rule] - K[ref])[use].rename(dr))
        P = pd.concat(per, axis=1); diff = P.mean(axis=1).dropna()
        fams = [fam[names[t]] for t in diff.index]
        lead = [names[off[0]] if t != off[0] else names[off[1]] for t in diff.index]
        est = cluster_mean_ci(diff.values, [fams, lead], nboot=NB, seed=33)
        sh = float(((P > 1e-12).sum(axis=1) / P.notna().sum(axis=1)).dropna().mean())
        rows.append(dict(board=BOARD[name], N=int(N), n_draws=int(P.shape[1]), rule=rule, c=c, n_targets=len(diff), share_more_breadth=sh, mean_diff_kfrac=est[0], ci_lo=est[1], ci_hi=est[2], n_clusters=est[3],
                         med_Bstar_meanfam=float(dd[(dd.N == N) & (dd.c == c)].med_Bstar_meanfam.mean())))
r = pd.DataFrame(rows).sort_values(["board", "rule", "c", "N"]); r["N_label"] = np.where(r.N == 99999, "full", r.N.astype(str))
r.to_csv(f"{T}/nsub_r1.csv", index=False); pd.DataFrame(drows).to_csv(f"{T}/nsub_draws.csv", index=False)
print(r[r.c.isin([1.0, 2.0, 5.0])].round(3).to_string())
