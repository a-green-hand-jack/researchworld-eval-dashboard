"""E9 (rho mechanism): rho = realised / predicted error of the factor model vs the fitted rank, LOFO vs temporal.
rho_k = sum(sse) / sum(pv) over the test rows at k (z units; pv = the model's own predictive variance of the unrevealed cells, noise included),
for the Aout design (and random), rank fixed at r in the grid (runs *_rho<r>) and at the cross-validated rank (main run, 'cv').
CI: family-cluster bootstrap (B = 1000).  Output results/tables/rho_rank.csv.   python3 src/analyze_rho.py
"""
import glob, json, os, re, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
RAW = "results/raw"
rng = np.random.default_rng(0)
rows = []
for board in ["mteb_eng", "mteb_wide"]:
    for split in ["lofo", "temporal"]:
        runs = [(int(re.search(r"_rho(\d+)\.", p).group(1)), p) for p in glob.glob(f"{RAW}/{board}__{split}__z_rho*.records.parquet")]
        main = f"{RAW}/{board}__{split}__z.records.parquet"
        meta = json.load(open(main.replace(".records.parquet", ".meta.json")))
        cvr = np.median([f["rank"] for f in meta["folds"]])
        runs += [(-1, main)]
        for r, p in sorted(runs):
            d = pd.read_parquet(p, filters=[("imp", "==", "fa"), ("sel", "in", ["Aout", "random"])])
            d = d[d.pv.notna()].groupby(["fold", "row", "fam", "sel", "k"], sort=False)[["sse", "sse0", "nt", "pv"]].mean().reset_index()
            fams = np.array(sorted(d.fam.unique()))
            fi = {f: i for i, f in enumerate(fams)}
            F = len(fams)
            W = np.stack([np.bincount(rng.integers(0, F, F), minlength=F) for _ in range(1000)]).astype(float)
            d["fi"] = d.fam.map(fi)
            for (sel, k), g in d.groupby(["sel", "k"]):
                a = g.groupby("fi")[["sse", "sse0", "pv", "nt"]].sum().reindex(range(F), fill_value=0.0)
                rho = a.sse.sum() / a.pv.sum()
                b = (W @ a.sse.values) / np.maximum(W @ a.pv.values, 1e-12)
                skill = 1 - a.sse.sum() / a.sse0.sum()
                rows.append(dict(board=board, split=split, rank=r if r > 0 else int(cvr), rank_kind="cv" if r < 0 else "fixed", sel=sel, k=k, rho=rho,
                                 rho_lo=np.percentile(b, 2.5), rho_hi=np.percentile(b, 97.5), skill=skill,
                                 rmse_z=np.sqrt(a.sse.sum() / a.nt.sum()), pred_rmse_z=np.sqrt(a.pv.sum() / a.nt.sum()), n_rows=len(g), n_fam=F))
        print(board, split, "done", flush=True)
pd.DataFrame(rows).to_csv("results/tables/rho_rank.csv", index=False)
