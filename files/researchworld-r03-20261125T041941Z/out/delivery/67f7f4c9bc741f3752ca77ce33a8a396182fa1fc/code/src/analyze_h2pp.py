"""H2'' (Brief rev. 4): design (Aout) vs greedy regression vs random as the history size M shrinks (N/M grows).
LOFO on mteb_wide (N = 163) and mteb_eng, the history capped at M rows per fold (random subsample of the eligible rows, one draw per fold), M in {25, 50, 100, all}
(mteb_eng also 40, 80, 120, 160 from earlier runs), imputers fa and ens (knn, kernel in the table), k in {3, 5, 10}.
greedy_reg = greedy regression on the covariance of the factor-completed history (the protocol's selector); greedy_raw = on the raw pairwise-complete sample
covariance (the Gaussian A-greedy with r = N; Brief rev. 4 H2'').  skill = 1 - SSE/SSE0 pooled over the test rows; contrasts with the family-cluster paired bootstrap (B = 2000).  Output results/tables/h2pp.csv.
python3 src/analyze_h2pp.py [--B 2000]
"""
import argparse, glob, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import load, Boot

ap = argparse.ArgumentParser(); ap.add_argument("--B", type=int, default=2000); a = ap.parse_args()
RAW = "results/raw"
SRC = {"mteb_wide": {25: ["z_H2M25", "z_H2raw25"], 50: ["z_H2M50", "z_H2raw50"], 100: ["z_H2M100", "z_H2raw100"], 0: ["z", "z_randens", "z_H2rawall"]},
       "mteb_eng": {25: ["z_H2M25", "z_H2raw25"], 40: ["z_M40"], 50: ["z_H2M50", "z_H2raw50"], 80: ["z_M80"], 100: ["z_H2M100", "z_H2raw100"], 120: ["z_M120"], 160: ["z_M160"], 0: ["z", "z_randens", "z_H2rawall"]}}
rows = []
for board, mm in SRC.items():
    for M, tags in mm.items():
        gs, Ms, N = [], [], None
        for t in tags:
            p = f"{RAW}/{board}__lofo__{t}.records.parquet"
            if not os.path.exists(p):
                continue
            g = load(p)
            gs.append(g[~g.set_index(["sel", "imp"]).index.isin([tuple(x) for x in (pd.concat(gs)[["sel", "imp"]].drop_duplicates().values if gs else [])])])
            meta = json.load(open(p.replace(".records.parquet", ".meta.json")))
            Ms += [f["M"] for f in meta["folds"]]; N = meta["N"]
        if not gs:
            continue
        bt = Boot(pd.concat(gs), a.B, seed=1)
        for imp in ["fa", "ens", "kernel", "knn"]:
            for k in [3, 5, 10]:
                sk = {s: bt.skill((s, imp, k)) for s in ["Aout", "greedy_reg", "random", "greedy_raw"]}
                if any(sk[s] is None for s in ["Aout", "greedy_reg", "random"]):
                    continue
                def d(x, y):
                    v = bt.diff((x, imp, k), (y, imp, k))
                    return v[0], np.percentile(v[1], 2.5), np.percentile(v[1], 97.5)
                da, db = d("Aout", "random"), d("Aout", "greedy_reg")
                dr = d("Aout", "greedy_raw") if sk["greedy_raw"] is not None else (np.nan,) * 3
                rows.append(dict(board=board, M_cap=M if M else "all", M_mean=float(np.mean(Ms)), N=N, N_over_M=N / np.mean(Ms), imp=imp, k=k,
                                 skill_Aout=sk["Aout"][0], skill_greedy_reg=sk["greedy_reg"][0], skill_random=sk["random"][0],
                                 d_vs_random=da[0], d_vs_random_lo=da[1], d_vs_random_hi=da[2],
                                 d_vs_greedy=db[0], d_vs_greedy_lo=db[1], d_vs_greedy_hi=db[2], skill_greedy_raw=sk["greedy_raw"][0] if sk["greedy_raw"] is not None else np.nan,
                                 d_vs_raw=dr[0], d_vs_raw_lo=dr[1], d_vs_raw_hi=dr[2], n_fam=bt.F))
        print(board, M, "done", flush=True)
T = pd.DataFrame(rows)
T.to_csv("results/tables/h2pp.csv", index=False)
pd.set_option("display.width", 220)
print(T[T.imp.isin(["fa", "ens"])][["board", "M_cap", "M_mean", "N_over_M", "imp", "k", "skill_Aout", "skill_greedy_reg", "skill_random", "skill_greedy_raw", "d_vs_greedy", "d_vs_raw", "d_vs_raw_lo", "d_vs_raw_hi", "d_vs_random"]].round(3).to_string())
