"""H6 (Brief rev. 5): recency-weighted imputers under temporal shift.
The imputers fa, kernel, knn and ens are fitted on history rows with weights exp(-age/h), h = hl x (history rows), hl in 0.10, 0.25, 0.50 (hl = inf is the
unweighted fit of the earlier runs).  The selection (Aout order from the unweighted fit) and the mean baseline are unchanged, so the contrast is paired.
Blocks: B1 = headline temporal split, B2 = window (0.5, 0.75], B3 = window (0.25, 0.5].  Output results/tables/hl.csv (skill, RMSE_z, paired contrast vs hl = inf with
the family-cluster bootstrap, rho = realised/predicted error of the factor model by hl).  python3 src/analyze_hl.py [--B 2000]"""
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import load, Boot

ap = argparse.ArgumentParser(); ap.add_argument("--B", type=int, default=2000); a = ap.parse_args()
RAW = "results/raw"
BOARDS = ["mteb_eng", "mteb_wide", "olb_all62", "olb_mmlu57", "olb_head6", "olb2_head6"]
BLOCKS = {"B1": ("temporal", ""), "B2": ("window", "_w50"), "B3": ("window", "_w25")}
HL = {"10": 0.10, "25": 0.25, "50": 0.50}
rows = []
for board in BOARDS:
    ks_want = [2, 3, 4] if board.endswith("head6") else [3, 5, 10, 30]
    for blk, (sp, tg) in BLOCKS.items():
        pb = f"{RAW}/{board}__{sp}__z{tg}.records.parquet"
        parts = []
        g0 = load(pb); g0 = g0[(g0.sel == "Aout") & g0.imp.isin(["fa", "kernel", "knn", "ens"])]; g0 = g0.assign(sel="hinf"); parts.append(g0)
        for h in HL:
            p = f"{RAW}/{board}__{sp}__z{tg}_hl{h}.records.parquet"
            if not os.path.exists(p):
                continue
            g = load(p); g = g[g.sel == "Aout"].assign(sel=f"h{h}"); parts.append(g)
        for h in HL:           # ablation: recency-weighted column means only (fa imputer)
            p = f"{RAW}/{board}__{sp}__z{tg}_hlm{h}.records.parquet"
            if os.path.exists(p):
                g = load(p); g = g[(g.sel == "Aout") & (g.imp == "fa")].assign(sel=f"m{h}"); parts.append(g)
        G = pd.concat(parts)
        bt = Boot(G, a.B, seed=1)
        fi = {f: i for i, f in enumerate(bt.fams)}
        rt = G.assign(fi=G.fam.map(fi)).groupby(["sel", "imp", "k", "fi"])[["sse", "pv", "nt"]].sum()
        meank = G[G.sel == "hinf"].groupby("k").size()
        for imp in ["fa", "kernel", "knn", "ens"]:
            for k in ks_want:
                s0 = bt.skill(("hinf", imp, k))
                if s0 is None:
                    continue
                r0 = bt.rmse(("hinf", imp, k))
                for h in ["inf"] + list(HL) + (["m" + x for x in HL] if imp == "fa" else []):
                    key = (f"h{h}", imp, k) if not h.startswith("m") else (h, imp, k)
                    s1 = bt.skill(key)
                    if s1 is None:
                        continue
                    r1 = bt.rmse(key)
                    d = bt.diff(key, ("hinf", imp, k))
                    row = dict(board=board, block=blk, imp=imp, k=k, variant="mean" if h.startswith("m") else "full", hl=(np.inf if h == "inf" else HL[h.lstrip("m")]), skill=s1[0], skill_lo=np.percentile(s1[1], 2.5), skill_hi=np.percentile(s1[1], 97.5),
                               rmse=r1[0], rmse_inf=r0[0], diff=d[0], diff_lo=np.percentile(d[1], 2.5), diff_hi=np.percentile(d[1], 97.5), n_fam=bt.F,
                               n_rows=int(G[(G.sel == key[0]) & (G.imp == imp) & (G.k == k)].shape[0]))
                    if imp == "fa":
                        t = rt.loc[key]
                        s, pv = np.zeros(bt.F), np.zeros(bt.F)
                        s[t.index.values], pv[t.index.values] = t.sse.values, t.pv.values
                        row["rho"] = s.sum() / pv.sum()
                        rb = (bt.W @ s) / (bt.W @ pv)
                        row["rho_lo"], row["rho_hi"] = np.percentile(rb, [2.5, 97.5])
                    rows.append(row)
T = pd.DataFrame(rows); T.to_csv("results/tables/hl.csv", index=False)
pd.set_option("display.width", 250)
print(T[T.imp.isin(["fa", "ens"])][["board", "block", "imp", "k", "variant", "hl", "skill", "diff", "diff_lo", "diff_hi", "rho"]].round(3).to_string())
