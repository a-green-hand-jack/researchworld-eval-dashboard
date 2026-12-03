"""E2: price of first place as the number of tasks m varies, on the same models.
  helm_subsets : random subsets of m of the 57 HELM subjects (same subset for every rule -> paired across rules)
  olb_levels   : Open LLM Leaderboard `results`: benchmark level (m=6, bundled) vs sub-task level (m=40, free), same models
  olb_subsets  : random subsets of m of the 40 OLB sub-tasks (same subset for every rule); separates min's m-slope from the HELM subject mix
Usage: run_e2.py MODE OUTDIR [rules...]"""
import sys, os, time
import numpy as np, pandas as pd
from multiprocessing import Pool
import boards, prices, invest as iv, data

mode, outdir = sys.argv[1], sys.argv[2]
rules = sys.argv[3:] or ["mean", "zmean", "median", "min", "borda", "plural", "copeland"]
NDRAW = int(os.environ.get("NDRAW", 30)); NTARGET = int(os.environ.get("NTARGET", 10)); SEED = 20261129
M_GRID = [3, 6, 10, 20, 40, 57]
os.makedirs(outdir, exist_ok=True)
BGRID = [int(x) for x in os.environ.get("BGRID", "2,5,10,20").split(",")]

def light(S, t, name, Sfull):
    r = prices.price_row(S, t, name, Sfull=Sfull, Bgrid=BGRID, frontier=False, tl=60)
    m = S.shape[1]
    sig = float(np.mean(Sfull.std(0, ddof=1))) * 100        # mean task sigma in points
    r.update(m=m, K_frac=r["K_free"] / m, depth_per_task=r["depth_free"] / m, Bstar_sigma=r["Bstar"] / sig, sigma_pts=sig)
    for B in BGRID: r[f"Kfrac@{B}"] = r[f"K@{B}"] / m
    return r

def job(a):
    name, key, S, t, extra = a
    t0 = time.time(); r = light(S, t, name, S); r.update(extra); r.update(rule=name, secs=time.time() - t0); return r

def helm_jobs():
    B = boards.helm(); S = B["S"]; rng = np.random.default_rng(SEED); out = []
    for m in M_GRID:
        for d in range(NDRAW if m < 57 else 1):
            cols = np.sort(rng.choice(S.shape[1], m, replace=False)) if m < 57 else np.arange(57)
            Ssub = S[:, cols]; off = Ssub.mean(1); order = np.argsort(-off, kind="stable")
            for t in order[:NTARGET]:
                for name in rules:
                    out.append((name, None, Ssub, int(t), dict(board="helm_subsets", draw=d, target=B["models"][t],
                                                              official_rank=int(np.flatnonzero(order == t)[0]) + 1)))
    return out

def olb_jobs():
    sub = pd.read_parquet(os.path.join(data.DATA, "olb_subtasks.parquet"))
    c = pd.read_parquet(os.path.join(data.DATA, "olb/contents.parquet"))
    m = c.merge(sub, on="eval_name", suffixes=("", "_r"))
    m = m[(~m["Flagged"]) & (~m["Merged"]) & m["Available on the hub"]]
    cols = [x for x in sub.columns if "/" in x and not x.startswith(("se:", "n:", "agg/"))]
    m = m.dropna(subset=cols).drop_duplicates("eval_name").reset_index(drop=True)
    F = m[cols].values
    groups = pd.Series([x.split("/")[0] for x in cols])
    # benchmark level: IFEval = mean of its two scores, others = unweighted mean of their sub-tasks
    bench = np.stack([F[:, np.flatnonzero(groups.values == g)].mean(1) for g in ["ifeval", "bbh", "math", "gpqa", "musr", "mmlu_pro"]], 1)
    order = np.argsort(-bench.mean(1), kind="stable")
    out = []
    for level, S in (("benchmark_m6", bench), ("subtask_m40", F)):
        for t in order[:30]:
            for name in rules:
                out.append((name, None, S, int(t), dict(board="olb_levels", level=level, target=m["eval_name"][t],
                                                       official_rank=int(np.flatnonzero(order == t)[0]) + 1)))
    return out

def olb_subset_jobs():
    sub = pd.read_parquet(os.path.join(data.DATA, "olb_subtasks.parquet"))
    c = pd.read_parquet(os.path.join(data.DATA, "olb/contents.parquet"))
    m = c.merge(sub, on="eval_name", suffixes=("", "_r"))
    m = m[(~m["Flagged"]) & (~m["Merged"]) & m["Available on the hub"]]
    cols = [x for x in sub.columns if "/" in x and not x.startswith(("se:", "n:", "agg/"))]
    m = m.dropna(subset=cols).drop_duplicates("eval_name").reset_index(drop=True)
    F = m[cols].values; rng = np.random.default_rng(SEED + 1); out = []
    for mm in [3, 6, 10, 20, 40]:
        for d in range(NDRAW if mm < 40 else 1):
            idx = np.sort(rng.choice(len(cols), mm, replace=False)) if mm < 40 else np.arange(40)
            Ssub = F[:, idx]; order = np.argsort(-Ssub.mean(1), kind="stable")
            for t in order[:NTARGET]:
                for name in rules:
                    out.append((name, None, Ssub, int(t), dict(board="olb_subsets", draw=d, target=m["eval_name"][t],
                                                              official_rank=int(np.flatnonzero(order == t)[0]) + 1)))
    return out

if __name__ == "__main__":
    jobs = {"helm_subsets": helm_jobs, "olb_levels": olb_jobs, "olb_subsets": olb_subset_jobs}[mode]()
    print(mode, len(jobs), "jobs", flush=True)
    with Pool(int(os.environ.get("NPROC", 2))) as pool:
        rows = []
        for i, r in enumerate(pool.imap_unordered(job, jobs, chunksize=4)):
            rows.append(r)
            if (i + 1) % 200 == 0: print(i + 1, "/", len(jobs), flush=True)
    pd.DataFrame(rows).to_csv(f"{outdir}/e2_{mode}.csv", index=False)
    print("done")
