"""R6 analysis.  Usage: analyze_r6.py R6DIR E1DIR OUTDIR
(a) mean closed-form check, (b) breadth-vs-B curves with feasible shares, (c) B_x(t) (mean vs each count rule) exactly and on the grid, share of targets with B_x > B_plaus."""
import sys, os, glob, math
import numpy as np, pandas as pd
import boards
from stats_utils import cluster_boot, family_of

r6dir, e1dir, outdir = sys.argv[1:4]; os.makedirs(outdir, exist_ok=True)
COUNT = ["median", "min", "plural", "copeland"]
D = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{r6dir}/**/r6_*.csv", recursive=True))], ignore_index=True)
D = D[D.official_rank > 1].copy()                  # targets: official ranks 2..30 (HELM common 11..30), as in E1/R1; the rank-1 model is not a target
D["family"] = [family_of(b, t) for b, t in zip(D.board, D.target)]
BD = {"helm": boards.helm, "olb_norm": lambda: boards.restrict(boards.olb(True), boards.olb(True)["eligible"]), "olb_sub": boards.olb_sub}
r1 = {"helm": "r1_helm", "olb_norm": "r1_olb_norm", "olb_sub": "r1_olb_sub"}
B0 = {}      # median B* of the mean family over targets of rank 2..30 (as in run_r1.py; HELM common: ranks 11..30)
for b in r1:
    for mode in ("own", "common"):
        bs = []
        for r in ("mean", "zmean", "geo"):
            p = f"{e1dir}/e1_{b}_{r}_{mode}.csv"
            if not os.path.exists(p): break
            d = pd.read_csv(p); d = d[(d.official_rank > 1) & (d.official_rank <= 30)]
            if mode == "common" and b == "helm": d = d[d.official_rank > 10]
            bs += list(d.Bstar[np.isfinite(d.Bstar)])
        else: B0[(b, mode)] = float(np.median(bs))
D["B0"] = [B0.get((b, m), np.nan) for b, m in zip(D.board, D["mode"])]; D["B_over_B0"] = D.B / D.B0
M = {"helm": 57, "olb_norm": 6, "olb_sub": 40}
D["m"] = D.board.map(M); D["kfrac"] = D.K / D.m

# (a) closed-form check for the mean rule
a = D[(D.rule == "mean")]
a = a.assign(match=(a.K == a.k_cf_weak) | (a.K == a.k_cf_strict), boundary=a.k_cf_weak != a.k_cf_strict)
A = a.groupby(["board", "mode"]).agg(cells=("K", "size"), matched=("match", "sum"), mismatched=("match", lambda x: int((~x).sum())), boundary_cells=("boundary", "sum")).reset_index()
A.to_csv(f"{outdir}/r6a_closed_form_check.csv", index=False); print(A.to_string())

# (b) curves with feasible shares
def curve(g):
    f = np.isfinite(g.K); k = g.kfrac[f]
    return pd.Series(dict(n_targets=len(g), feasible_share=f.mean(), kfrac_median=k.median() if f.any() else np.nan,
                          kfrac_q25=k.quantile(.25) if f.any() else np.nan, kfrac_q75=k.quantile(.75) if f.any() else np.nan,
                          depth_median=g.depth[f].median() if g.depth.notna().any() else np.nan))
C = D.groupby(["board", "mode", "rule", "B", "B_over_B0"]).apply(curve, include_groups=False).reset_index()
C.to_csv(f"{outdir}/r6b_breadth_curves.csv", index=False)

# (c) B_x: smallest per-task budget at which the mean needs no more tasks than a count rule
def k_mean(Sx, tx, B):
    m = Sx.shape[1]; s = Sx[tx]; riv = np.delete(Sx, tx, axis=0)
    Dg = m * (riv.mean(1).max() - s.mean())
    if Dg < 0: return 0
    head = np.minimum(B / 100.0, 1.0 - s); cs = np.cumsum(np.sort(head)[::-1])
    k = int(np.searchsorted(cs, Dg + 1e-9, side="right")) + 1
    return k if k <= m else math.inf

def Bx_exact(Sx, tx, kref):
    if not math.isfinite(kref): return np.nan
    if k_mean(Sx, tx, 100.0) > kref: return math.inf
    lo, hi = 0.0, 100.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if k_mean(Sx, tx, mid) <= kref: hi = mid
        else: lo = mid
    return hi

BP = pd.read_csv("/hutian/repo/results/summary/calibration_bplaus.csv") if os.path.exists("/hutian/repo/results/summary/calibration_bplaus.csv") else None
rows = []
for b in D.board.unique():
    Bd = BD[b](); S = Bd["S"]; order = np.argsort(-Bd["official"], kind="stable"); name2idx = {n: i for i, n in enumerate(Bd["models"])}
    sig_pts = float(S.std(0, ddof=1).mean() * 100)
    INC = order[:10] if b == "helm" else order[:30]
    for mode in D[D.board == b]["mode"].unique():
        E = {r: pd.read_csv(f"{e1dir}/e1_{b}_{r}_{mode}.csv").set_index("target") for r in ["mean"] + COUNT if os.path.exists(f"{e1dir}/e1_{b}_{r}_{mode}.csv")}
        tg = D[(D.board == b) & (D["mode"] == mode)].drop_duplicates("target")
        for _, tr in tg.iterrows():
            t = int(tr.target_idx)
            if mode == "common": idx = np.r_[[i for i in INC if i != t], t].astype(int); Sx, tx = S[idx], len(idx) - 1
            else: Sx, tx = S, t
            for r in COUNT:
                if r not in E or tr.target not in E[r].index: continue
                kref = E[r].loc[tr.target, "K_free"]; bx = Bx_exact(Sx, tx, kref)
                # grid version: both feasible at the same B
                g = D[(D.board == b) & (D["mode"] == mode) & (D.target == tr.target) & D.rule.isin(["mean", r])].pivot_table(index="B", columns="rule", values="K", aggfunc="first")
                okg = g[np.isfinite(g["mean"]) & np.isfinite(g[r]) & (g["mean"] <= g[r])] if r in g and "mean" in g else g.iloc[0:0]
                rows.append(dict(board=b, mode=mode, target=tr.target, official_rank=tr.official_rank, family=tr.family, count_rule=r, k_count_free=kref,
                                 k_mean_free=E["mean"].loc[tr.target, "K_free"], Bstar_mean=E["mean"].loc[tr.target, "Bstar"], Bstar_count=E[r].loc[tr.target, "Bstar"],
                                 Bx=bx, Bx_over_B0=bx / B0.get((b, mode), np.nan), Bx_grid=(float(okg.index.min()) if len(okg) else np.nan), sigma_pts=sig_pts))
X = pd.DataFrame(rows); X.to_csv(f"{outdir}/r6_Bx_per_target.csv", index=False)

# B_plaus: OLB normalised points directly; other boards via sigma units x mean task sigma of that board (transfer by assumption)
out = []
def bplaus(board, bucket):
    if BP is None: return np.nan
    if board == "olb_norm": return float(BP[(BP.bucket == bucket) & (BP.unit == "points")].p90_base_weighted.iloc[0])
    return None
for (b, mode, r), g in X.groupby(["board", "mode", "count_rule"]):
    for bucket in ["all", ">30B"]:
        if BP is None: continue
        bs = BP[(BP.bucket == bucket) & (BP.unit == "sigma")]; bpt = BP[(BP.bucket == bucket) & (BP.unit == "points")]
        if len(bs) == 0: continue
        bp = float(bpt.p90_base_weighted.iloc[0]) if b == "olb_norm" else float(bs.p90_base_weighted.iloc[0]) * g.sigma_pts.iloc[0]
        f = g.Bx.replace(np.inf, 1e9)
        sh = (f > bp).mean(); lo, hi = np.nan, np.nan
        fam = g.family.values; samp = (f > bp).astype(float).values
        e, lo, hi = cluster_boot(samp, fam, np.mean, B=1000)
        out.append(dict(board=b, mode=mode, count_rule=r, bucket=bucket, B_plaus_points=bp, n_targets=len(g), share_Bx_gt_Bplaus=sh, ci_lo=lo, ci_hi=hi,
                        share_Bx_never=float(np.isinf(g.Bx).mean()), median_Bx=float(g.Bx.replace(np.inf, np.nan).median()),
                        median_Bx_over_B0=float(g.Bx_over_B0.replace(np.inf, np.nan).median()), share_Bx_gt_B0=float((g.Bx_over_B0.replace(np.inf, 1e9) > 1).mean()),
                        share_mean_infeasible_at_Bplaus=float((g.Bstar_mean > bp).mean())))
O = pd.DataFrame(out); O.to_csv(f"{outdir}/r6c_Bx_vs_Bplaus.csv", index=False)
pd.set_option("display.width", 250)
print(X.groupby(["board", "mode", "count_rule"]).agg(n=("Bx", "size"), Bx_med=("Bx", lambda x: x.replace(np.inf, np.nan).median()), never=("Bx", lambda x: float(np.isinf(x).mean()))).round(2).to_string())
print(O.round(2).to_string())

# (d) depth of every rule at B_plaus (r6_bplaus files: two budgets per board = all pairs, parent > 30B); is the mean the dearest in depth?
P = glob.glob(f"{r6dir}_bplaus/**/r6_*.csv", recursive=True)
if P:
    Q = pd.concat([pd.read_csv(f) for f in P], ignore_index=True); Q = Q[Q.official_rank > 1].copy(); Q["family"] = [family_of(b, t) for b, t in zip(Q.board, Q.target)]
    rows = []
    for (b, mode), g in Q.groupby(["board", "mode"]):
        Bs = sorted(g.B.unique())
        for bk, Bv in zip(["all", ">30B"], Bs):
            W = g[g.B == Bv].pivot_table(index=["target", "family"], columns="rule", values="depth", aggfunc="first")
            Kf = g[g.B == Bv].pivot_table(index=["target", "family"], columns="rule", values="K", aggfunc="first")
            fe = np.isfinite(Kf)
            dep = W.where(fe, np.inf)                      # infeasible = infinitely dear
            for ref in ["mean", "zmean", "geo"]:
                others = [r for r in dep.columns if r not in ("mean", "zmean", "geo")]
                dearest = (dep[ref] >= dep[others].max(axis=1)) & (dep[ref] > 0)
                fam = dep.index.get_level_values("family").values
                e, lo, hi = cluster_boot(dearest.astype(float).values, fam, np.mean, B=1000)
                oth = W[others].where(fe[others]); ok = (fe[ref] & oth.notna().any(axis=1)).values       # among feasible rules only
                dear2 = (W[ref].values >= oth.max(axis=1).values).astype(float)[ok]
                e2, lo2, hi2 = cluster_boot(dear2, fam[ok], np.mean, B=1000) if ok.sum() > 2 else (np.nan,) * 3
                rows.append(dict(board=b, mode=mode, bucket=bk, B_plaus_points=Bv, ref_rule=ref, n_targets=len(dep), share_ref_dearest_in_depth=e, ci_lo=lo, ci_hi=hi, share_ref_dearest_among_feasible=e2, ci2_lo=lo2, ci2_hi=hi2, n_ref_and_other_feasible=int(ok.sum()),
                                 feasible_share_ref=float(fe[ref].mean()), **{f"feas_{r}": float(fe[r].mean()) for r in others},
                                 **{f"depth_med_{r}": float(W[r].where(fe[r]).median()) for r in dep.columns}))
    R = pd.DataFrame(rows); R.to_csv(f"{outdir}/r6c_depth_at_Bplaus.csv", index=False)
    print(R[["board", "mode", "bucket", "B_plaus_points", "ref_rule", "n_targets", "share_ref_dearest_in_depth", "share_ref_dearest_among_feasible", "n_ref_and_other_feasible", "feasible_share_ref"]].round(2).to_string())
