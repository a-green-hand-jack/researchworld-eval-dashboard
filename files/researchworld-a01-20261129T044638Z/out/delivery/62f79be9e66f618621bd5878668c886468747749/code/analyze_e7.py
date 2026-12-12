"""E7 cap types: frontier caps C1 (best any other model) and C2 (best among models no larger than the target) vs free caps (E1).
Usage: analyze_e7.py E7DIR E1DIR OUTDIR.  Targets: official rank 2..30 (the E1 slice) with #Params > 0 for the C2 statements; the lower-rank targets (40..300) give feasibility by size bucket.
Writes e7_cap_table_<board>.csv (per rule, mode, cap: feasible share, median K and depth over feasible targets, cluster CI), e7_c2_vs_c1_<board>.csv (paired), e7_feasible_by_size_<board>.csv, e7_rule_order_<board>.csv."""
import sys, os, glob
import numpy as np, pandas as pd
from stats_utils import cluster_boot, family_of
e7, e1, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True)
RULES = ["mean", "zmean", "geo", "median", "min", "borda", "plural", "copeland"]
BUCK = [(0, 10), (10, 30), (30, 70), (70, 1e9)]; BN = ["<10B", "10-30B", "30-70B", ">70B"]
for f in sorted(glob.glob(f"{e7}/e7_caps_*.csv")):
    D = pd.read_csv(f); bd = D.board.iloc[0]
    if (D.status == "timeout").any(): print(bd, "timeouts (excluded from shares):", D[D.status == "timeout"][["mode", "rule", "cap", "target"]].to_string()); D = D[D.status != "timeout"]
    D["family"] = [family_of(bd, t) for t in D.target]
    D["feas"] = np.isfinite(D.K)
    main = D[(D.official_rank >= 2) & (D.official_rank <= 30) & (D.params_B > 0)]
    if bd in ("olb_norm", "olb_sub"):                       # free-cap baseline from E1 on the same targets
        E = pd.concat([pd.read_csv(g) for g in glob.glob(f"{e1}/e1_{bd}_*.csv")]); E = E[E.target.isin(main.target)]
        E["feas"] = np.isfinite(E.K_free); base = {(r.rule, r.mode): r for r in E.groupby(["rule", "mode"]).agg(feas=("feas", "mean"), K=("K_free", "median"), depth=("depth_free", "median")).reset_index().itertuples()}
    rows = []
    for m in ("own", "common"):
        for r in RULES:
            for c in ("C1", "C2"):
                d = main[(main["mode"] == m) & (main.rule == r) & (main.cap == c)]
                fe = d[d.feas]
                row = dict(board=bd, mode=m, rule=r, cap=c, n=len(d), feasible_share=d.feas.mean())
                if bd in ("olb_norm", "olb_sub"): row.update(free_feasible_share=base[(r, m)].feas, free_K_med=base[(r, m)].K, free_depth_med=base[(r, m)].depth)
                for col in ("K", "depth"):
                    if len(fe) > 2: e, lo, hi = cluster_boot(fe[col].values.astype(float), fe.family.values, np.median)
                    else: e = lo = hi = np.nan
                    row[f"{col}_med"], row[f"{col}_lo"], row[f"{col}_hi"] = e, lo, hi
                rows.append(row)
    pd.DataFrame(rows).to_csv(f"{out}/e7_cap_table_{bd}.csv", index=False)
    # paired C2 vs C1 on targets where both are feasible
    rows = []
    for m in ("own", "common"):
        for r in RULES:
            a = main[(main["mode"] == m) & (main.rule == r)].pivot_table(index="target", columns="cap", values=["K", "depth"], aggfunc="first")
            fam = pd.Series({t: family_of(bd, t) for t in a.index})
            ok = np.isfinite(a[("K", "C1")]) & np.isfinite(a[("K", "C2")]) & (a[("depth", "C1")] > 0)
            row = dict(board=bd, mode=m, rule=r, n_targets=len(a), n_both_feasible=int(ok.sum()),
                       feasible_C1=float(np.isfinite(a[("K", "C1")]).mean()), feasible_C2=float(np.isfinite(a[("K", "C2")]).mean()),
                       share_C2_infeasible_C1_feasible=float((np.isfinite(a[("K", "C1")]) & ~np.isfinite(a[("K", "C2")])).mean()))
            if ok.sum() > 2:
                x = a[ok]; f = fam[ok].values
                row["K_ratio_med"], row["K_ratio_lo"], row["K_ratio_hi"] = cluster_boot((x[("K", "C2")] / x[("K", "C1")]).values, f, np.median)
                row["depth_ratio_med"], row["depth_ratio_lo"], row["depth_ratio_hi"] = cluster_boot((x[("depth", "C2")] / x[("depth", "C1")]).values, f, np.median)
            rows.append(row)
    pd.DataFrame(rows).to_csv(f"{out}/e7_c2_vs_c1_{bd}.csv", index=False)
    # feasibility by size bucket, all 57 targets with known size
    A = D[(D.params_B > 0) & (D.cap == "C2")].copy(); A["bucket"] = pd.cut(A.params_B, [b[0] for b in BUCK] + [1e9], labels=BN, right=False)
    g = A.groupby(["mode", "rule", "bucket"], observed=True).agg(n=("feas", "size"), feasible_share=("feas", "mean"), K_med=("K", lambda x: np.nanmedian(x[np.isfinite(x)]) if np.isfinite(x).any() else np.nan)).reset_index()
    g.to_csv(f"{out}/e7_feasible_by_size_{bd}.csv", index=False)
    # rule ordering of median depth under each cap vs free
    t = pd.DataFrame(rows[:0])
    T = pd.read_csv(f"{out}/e7_cap_table_{bd}.csv")
    P = T.pivot_table(index=["mode", "rule"], columns="cap", values=["feasible_share", "K_med", "depth_med"])
    P.columns = [f"{a}_{b}" for a, b in P.columns]; P.reset_index().to_csv(f"{out}/e7_rule_order_{bd}.csv", index=False)
    pd.set_option("display.width", 250)
    print(bd); print(T.drop(columns=["board", "K_lo", "K_hi", "depth_lo", "depth_hi"]).round(2).to_string())
