"""Point estimates of the CFP grid for one leaderboard/field. Usage: run_grid.py {helm|oll} FIELD OUT.csv [nproc]
FIELD in all | nomerge | onefam | dedup (OLL), all (HELM)."""
import os, sys, time, json, multiprocessing as mp
import numpy as np, pandas as pd
from load_data import *
from grid import *
OLL_T = ['IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO']

def oll_field(df, field):
    if field == "all": return df
    if field == "nomerge": return df[~df.Merged & ~df.Flagged]
    if field == "dedup": return df.drop_duplicates(subset=OLL_T)
    if field == "onefam":  # best-by-average row per base family (Base Model), merges dropped
        d = df[~df.Merged & ~df.Flagged].sort_values("Average ⬆️", ascending=False)
        return d.drop_duplicates(subset="Base Model")
    raise ValueError(field)

def oll_pair_uplifts(df_all):
    bm = df_all.drop_duplicates("fullname").set_index("fullname")
    p = df_all[(df_all["Base Model"] != df_all.fullname) & df_all["Base Model"].isin(bm.index) & ~df_all.Merged]
    return p[OLL_T].values - bm.loc[p["Base Model"], OLL_T].values

def setup(lb, field):
    if lb == "helm":
        h = load_helm(); S = h["S"] * 100; names = h["models"]
        caps_fn = lambda S, t, bestcap: {"ceiling": 100 - S[t], "best_observed": np.maximum(bestcap - S[t], 0),
                                          **{f"uniform{u}": np.full(S.shape[1], float(u)) for u in (1, 2, 5, 10, 20)}}
        extra = {}
    else:
        dfa = load_oll(); df = oll_field(dfa, field).reset_index(drop=True)
        S = df[OLL_T].values; names = list(df.fullname)
        up = oll_pair_uplifts(dfa)
        qs = {q: np.maximum(np.nanquantile(up, q, axis=0), 0) for q in (0.5, 0.75, 0.9, 0.95)}
        caps_fn = lambda S, t, bestcap: {"ceiling": 100 - S[t], "best_observed": np.maximum(bestcap - S[t], 0),
                                          **{f"plaus{q}": np.minimum(v, 100 - S[t]) for q, v in qs.items()}}
    return S, names, caps_fn

def targets_for(lb, S):
    rk = np.argsort(-S.mean(1), kind="stable")
    ranks = list(range(1, 21)) + [25, 30, 40, 50, 60] if lb == "helm" else list(range(1, 51)) + [60, 70, 80, 100, 125, 150, 200]
    ranks = [r for r in ranks if r <= len(S) and r <= int(os.environ.get('MAXRANK', 10**9))]
    return [(r, int(rk[r - 1])) for r in ranks]

def work(a):
    lb, field, r, t = a
    S, names, caps_fn = setup(lb, field)
    t0 = time.time()
    caps = caps_fn(S, t, S.max(0))
    Kgrid = [1, 2, 3, 5, 8, 12, 20, 30, 45, 57] if lb == "helm" else [1, 2, 3, 4, 5, 6]
    recs = evaluate_target(S, t, caps, Kgrid=Kgrid if r in (1, 2, 3, 5, 10, 20) else None,
                           borda_caps=None if lb == 'helm' else ('ceiling', 'plaus0.5', 'plaus0.9', 'plaus0.95'))
    for x in recs: x.update(lb=lb, field=field, rank_mean=r, target=names[t], t=t)
    print(lb, field, r, "%.0fs" % (time.time() - t0), flush=True)
    return recs

if __name__ == "__main__":
    lb, field, out = sys.argv[1:4]; npr = int(sys.argv[4]) if len(sys.argv) > 4 else 2
    S, names, _ = setup(lb, field)
    tg = targets_for(lb, S)
    with mp.Pool(npr) as pool:
        res = pool.map(work, [(lb, field, r, t) for r, t in tg], chunksize=1)
    pd.DataFrame([x for rr in res for x in rr]).to_csv(out, index=False)
