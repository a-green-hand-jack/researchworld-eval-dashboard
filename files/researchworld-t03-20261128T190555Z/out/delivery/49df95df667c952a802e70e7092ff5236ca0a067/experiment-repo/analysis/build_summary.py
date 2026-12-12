"""Raw runs -> results/summary/{grid.csv, inst_stats.parquet, inst_stats.csv.gz}.

usage: python build_summary.py [--raw results/raw] [--out results/summary]
One row per (cell, explainer, budget, k, instance); see results/summary/README.md for the columns.
"""
import argparse, os, sys, math
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common import *


def build(raw, out):
    os.makedirs(out, exist_ok=True)
    rows, grid = [], []
    for name, path in cells(raw):
        meta = load_meta(path)
        ref, kind, se_ref, fx = load_ref(path, meta["d"])
        runs = load_runs(path, meta)
        d, n, R, m0 = meta["d"], meta["n_inst"], meta["R"], meta["m_default"]
        tag = name.split("_s%d" % meta["mseed"])[-1]
        ds = meta["dataset"]
        kinds = sorted(set(kind.tolist()))
        # reference quality (converged references): reference SE relative to the smallest gap-level noise
        refse = float(np.nanmedian(se_ref)) if np.isfinite(se_ref).any() else np.nan
        grid.append(dict(cell=name, dataset=ds, d=d, model=meta["model"], model_seed=meta["mseed"], tag=tag,
                         test_auc=meta["auc"], ref_kind="+".join(kinds), ref_se_median=refse, n_inst=n, R=R,
                         nb=meta["nb"], m_default=m0, budgets=" ".join(map(str, meta["grid"])),
                         arms=" ".join(sorted({f"{a}" for a, _ in runs})), n_files=len(runs), status="done"))
        for (arm, m), z in runs.items():
            phi = z["phi"].astype(float); se = z["se"].astype(float); ev = z["evals"]; sec = z["secs"]
            mult = (np.nanmean(ev) / meta["nb"]) / m0
            rl = rl2(phi, ref).mean(1)
            rb = rbo_runs(phi, ref).mean(1)
            for k in KS:
                if k >= d: continue
                rr = run_level(phi, ref, se, k)
                masks = rr.pop("_masks_run")
                gap = ref_gap(ref, k)
                pos_r, ord_r = ranks(ref)
                a, b = ord_r[:, k - 1], ord_r[:, k]                         # phi*'s k-th and (k+1)-th features
                ia = np.arange(n)
                dgap = np.abs(phi[ia, :, a]) - np.abs(phi[ia, :, b])         # [n,R] noisy margin of the *true* pair
                se_true = dgap.std(1, ddof=1)
                with np.errstate(divide="ignore", invalid="ignore"):
                    z_true = gap / se_true
                df = pd.DataFrame(dict(
                    dataset=ds, d=d, model=meta["model"], model_seed=meta["mseed"], cell=name,
                    explainer=arm, budget_m=-1 if m is None else m,
                    budget_mult=(m / m0) if m is not None else 1.0,
                    k=k, instance_id=np.asarray(meta["inst"]), R=R,
                    r_exact=rr["correct"].mean(1), r_eps=rr["correct_eps"].mean(1),
                    sign_agree=rr["sign"].mean(1), recovery=rr["recovery"].mean(1),
                    agree_pair=pair_agree(masks), nogueira=nogueira_inst(masks),
                    rbo=rb, rl2=rl, gap=gap, gap_rel=gap / (np.abs(ref).max(1) + 1e-12),
                    se_true=se_true, z_true=z_true,
                    z_plugin=np.nanmedian(rr["z_plug"], 1) if not np.all(np.isnan(rr["z_plug"])) else np.nan,
                    margin_raw=np.median(rr["margin_raw"], 1),
                    evals=np.nanmean(ev, 1) / meta["nb"], secs=np.nanmean(sec, 1)))
                rows.append(df)
        print("built", name, flush=True)
    G = pd.DataFrame(grid)
    G.to_csv(f"{out}/grid_done.csv", index=False)
    D = pd.concat(rows, ignore_index=True)
    D["explainer"] = D["explainer"].astype("category")
    D.to_parquet(f"{out}/inst_stats.parquet", index=False)
    return G, D


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=RAW); ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "results", "summary"))
    a = ap.parse_args()
    build(a.raw, a.out)
