"""Summaries of E1 (per-target prices): price tables, paired rule comparisons, Kendall tau, R2 dominance, R3 gap sufficiency.
Usage: analyze_e1.py E1DIR OUTDIR.  Targets: official rank 2..30 on every board (rank-stratified lower ranks are excluded here)."""
import sys, os, glob, itertools
import numpy as np, pandas as pd
from scipy.stats import kendalltau
import boards, prices, invest as iv
from stats_utils import cluster_boot, family_of

e1dir, outdir = sys.argv[1], sys.argv[2]
MODE = sys.argv[3] if len(sys.argv) > 3 else "own"     # own: rivals = all other models; common: fixed incumbent set (top-10 HELM / top-30 OLB)
os.makedirs(outdir, exist_ok=True)
D = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{e1dir}/e1_*_{MODE}.csv"))], ignore_index=True)
D = D[(D.official_rank >= 2) & (D.official_rank <= 30)].copy()
if MODE == "common": D = D[(D.board != "helm") | (D.official_rank > 10)].copy()    # HELM incumbents are the top 10: targets are ranks 11..30
SUF = "" if MODE == "own" else "_common"
D["family"] = [family_of(b, t) for b, t in zip(D.board, D.target)]
BOARDS = [b for b in ["helm", "olb_norm", "olb_sub", "olb_raw", "olb_norm_all"] if b in set(D.board)]
RULES = [r for r in ["mean", "zmean", "geo", "median", "min", "borda", "plural", "copeland"] if r in set(D.rule)]
fin = lambda x: x[np.isfinite(x)]

# ---- 1. price table (medians with cluster-bootstrap CI)
rows = []
for b in BOARDS:
    for r in RULES:
        d = D[(D.board == b) & (D.rule == r)]
        if not len(d): continue
        m = np.median
        def ci(col, f=m):
            x = d[col].values.astype(float); ok = np.isfinite(x)
            return cluster_boot(x[ok], d.family.values[ok], f) if ok.sum() > 2 else (np.nan,) * 3
        S = {"helm": 57, "olb_norm": 6, "olb_raw": 6, "olb_norm_all": 6, "olb_sub": 40}[b]
        row = dict(board=b, rule=r, n=len(d), m=S, share_infeasible_free=float((~np.isfinite(d.K_free)).mean()),
                   share_gap_not_optimal=float((d.status != "opt").mean()), share_first_now=float(d.first_now.mean()))
        for col in ("K_free", "depth_free", "Bstar", "depth_uniform"):
            e, lo, hi = ci(col); row[f"{col}_med"], row[f"{col}_lo"], row[f"{col}_hi"] = e, lo, hi
        row["Kfrac_med"] = row["K_free_med"] / S
        tm = (d.depth_uniform / d.depth_free).replace([np.inf, -np.inf], np.nan)
        row["targeting_mult_med"] = float(np.nanmedian(tm)) if tm.notna().any() else np.nan
        for B in (2, 5, 10, 20):
            c = f"K@{B}"
            if c in d: row[f"share_infeasible@{B}"] = float((~np.isfinite(d[c])).mean())
        rows.append(row)
pd.DataFrame(rows).to_csv(f"{outdir}/e1_price_table{SUF}.csv", index=False)

# ---- 2. paired comparisons across rules (log depth ratio, share A cheaper) and Kendall tau of the price ordering
cmp_rows = []; tau_rows = []
for b in BOARDS:
    W = D[D.board == b].pivot_table(index="target", columns="rule", values="depth_free", aggfunc="first")
    fam = D[D.board == b].drop_duplicates("target").set_index("target").family.reindex(W.index)
    for a, c in itertools.combinations([r for r in RULES if r in W], 2):
        x = W[[a, c]].replace([np.inf, 0], np.nan).dropna()
        if len(x) < 5: continue
        lr = np.log(x[a] / x[c]).values; f = fam.reindex(x.index).values
        e, lo, hi = cluster_boot(lr, f, np.mean)
        sh = cluster_boot((x[a] < x[c]).values.astype(float), f, np.mean)
        tau, _ = kendalltau(x[a], x[c])
        cmp_rows.append(dict(board=b, A=a, B=c, n=len(x), n_targets=len(W), n_inf_or_zero=int(len(W) - len(x)), mean_log_ratio=e, lo=lo, hi=hi, share_A_cheaper=sh[0], sh_lo=sh[1], sh_hi=sh[2], kendall_tau=tau))
pd.DataFrame(cmp_rows).to_csv(f"{outdir}/e1_pairwise_rules{SUF}.csv", index=False)

# ---- 3. R2: share of targets for which each rule has the lowest depth (ties shared)
r2 = []
for b in BOARDS:
    W = D[D.board == b].pivot_table(index="target", columns="rule", values="depth_free", aggfunc="first")
    W = W[[r for r in RULES if r in W]].dropna(axis=1, how="all")
    W = W.dropna()
    if not len(W): continue
    best = W.min(1)
    for r in W:
        r2.append(dict(board=b, rule=r, n=len(W), share_lowest=float((W[r] <= best + 1e-9).mean())))
pd.DataFrame(r2).to_csv(f"{outdir}/r2_dominance{SUF}.csv", index=False)

if MODE == "common": print("done (common)"); sys.exit(0)
# ---- 4. R3: gap sufficiency, rule-specific gap to the best rival; scale-free (both sides in mean-task-sigma units)
from analyze_e1_boards import board_matrix
gap_rows = []
for b in BOARDS:
    Bd = board_matrix(b); S = Bd["S"]; sig = float(np.mean(S.std(0, ddof=1))) * 100
    for r in RULES:
        d = D[(D.board == b) & (D.rule == r)]
        rule, w = prices.rule_spec(r, S); sc = iv.scores(S, rule, w)
        for _, x in d.iterrows():
            t = int(x.target_idx); best = np.max(np.delete(sc, t))
            gap_rows.append(dict(board=b, rule=r, target=x.target, family=x.family, gap=float(best - sc[t]), gap_rel=float((best - sc[t]) / sc.std()), depth=x.depth_free, depth_sigma=x.depth_free / sig / S.shape[1], sigma=sig, m=S.shape[1]))
G = pd.DataFrame(gap_rows); G.to_csv(f"{outdir}/r3_gap_data.csv", index=False)
r3 = []
for r in RULES:
    for tr in BOARDS:
        for te in BOARDS:
            a = G[(G.board == tr) & (G.rule == r) & (G.gap > 0) & (G.depth > 0) & np.isfinite(G.depth) & np.isfinite(G.gap)]
            c = G[(G.board == te) & (G.rule == r) & (G.gap > 0) & (G.depth > 0) & np.isfinite(G.depth) & np.isfinite(G.gap)]
            if len(a) < 8 or len(c) < 8: continue
            X = np.log(a.gap_rel.values); Y = np.log(a.depth_sigma.values)
            if np.ptp(X) < 1e-9:    # degenerate gap (e.g. plurality: the incumbent leads by one win everywhere): gap explains nothing
                r3.append(dict(rule=r, fit_board=tr, eval_board=te, n_fit=len(a), n_eval=len(c), slope=np.nan, r2=0.0, note='constant gap')); continue
            sl, ic = np.polyfit(X, Y, 1)
            Xc = np.log(c.gap_rel.values); Yc = np.log(c.depth_sigma.values)
            pred = ic + sl * Xc
            r2_out = 1 - np.sum((Yc - pred) ** 2) / np.sum((Yc - Yc.mean()) ** 2)
            # same-board R2 when tr == te (in sample)
            r3.append(dict(rule=r, fit_board=tr, eval_board=te, n_fit=len(a), n_eval=len(c), slope=sl, r2=r2_out))
pd.DataFrame(r3).to_csv(f"{outdir}/r3_gap_sufficiency.csv", index=False)
print("done")
