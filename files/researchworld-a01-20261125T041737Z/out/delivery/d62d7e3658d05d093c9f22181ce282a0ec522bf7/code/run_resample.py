"""Resampling / null runs. Usage: run_resample.py {helm|oll} {noise|field|task|perm|factor|tasksub} REPS OUT.csv [nproc]
noise: binomial score noise (upper bound; independent across models);  field: 80% subsample of family clusters (target's family kept);
task: bootstrap of tasks (HELM only);  perm: each column permuted independently across models (null, kills cross-task correlation).
Targets: mean-rank <= 20 in the unperturbed field (perm: mean-rank <= 20 in the permuted matrix)."""
import sys, numpy as np, pandas as pd, multiprocessing as mp
from run_grid import setup, targets_for, OLL_T
from load_data import *
from cfp import *
from grid import lk_list
from stats import density_stat
LB, KIND, REPS, OUT = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
NPROC = int(sys.argv[5]) if len(sys.argv) > 5 else 2
SEEDBASE = 20261125
S0, names, _ = setup(LB, "all"); M0, n0 = S0.shape
TG = [(r, t) for r, t in targets_for(LB, S0) if r <= 20]
N_ITEMS = None
if LB == "helm":
    hd = load_helm(); N_ITEMS = hd["N"][0]; SLOPE = np.ones(n0)
else:
    N_ITEMS = np.array([541, 6511, 1324, 1192, 756, 12032.]); SLOPE = np.array([1, 1.33366, 1, 1.31086, 1.25929, 1.11111])
    RAW = load_oll()[[x + " Raw" for x in OLL_T]].values
def families():
    if LB == "helm": return np.array([n.split()[0] for n in names])
    return np.array(load_oll()["Base Model"].values)
FAM = families()

def one(S, t, rank0, rep):
    M, n = S.shape; c = np.ones(n); h = 100 - S[t]; rv = np.delete(np.arange(M), t)
    rows = []
    def add(rule, cost, d): rows.append(dict(rep=rep, rank0=rank0, rule=rule, cost=cost, breadth=int((d > 1e-12).sum()) if d is not None else -1))
    sig = S.std(0); cz = 1 / sig
    c1, d1 = linear_cfp(S, t, np.ones(n) / n, c, h); add("mean", c1, d1)
    cb, db, info = borda_cfp(S, t, c, h, time_limit=60); add("borda", cb, db)
    rows[-1]["optimal"] = info.get("optimal", True)
    c1z, d1z = linear_cfp(S, t, np.ones(n) / n, cz, h); add("mean_z", c1z, d1z)
    cbz, dbz, infoz = borda_cfp(S, t, cz, h, time_limit=60); add("borda_z", cbz, dbz)
    rows[-1]["optimal"] = infoz.get("optimal", True)
    for k in (1, (n + 1) // 2 if n % 2 else n // 2 + 1, n):
        ck, dk = lk_cfp(S, t, k, c, h); add(f"L{k}", ck, dk)
    st = density_stat(S, t)
    for r_ in rows: r_.update({k: v for k, v in st.items()})
    return rows

def job(rep):
    rng = np.random.default_rng(np.random.SeedSequence([SEEDBASE, 1 if LB == "helm" else 2, {"noise": 1, "field": 2, "task": 3, "perm": 4, "factor": 5, "tasksub": 6}[KIND], rep]))
    rows = []
    if KIND == "perm":
        S = S0.copy()
        for j in range(n0): S[:, j] = S[rng.permutation(M0), j]
        rk = np.argsort(-S.mean(1), kind="stable")
        for r, _ in TG: rows += one(S, int(rk[r - 1]), r, rep)
    elif KIND == "noise":
        if LB == "helm": P = S0 / 100; S = 100 * rng.binomial(N_ITEMS.astype(int), P) / N_ITEMS
        else: S = S0 + SLOPE * 100 * (rng.binomial(N_ITEMS.astype(int), RAW) / N_ITEMS - RAW)
        S = np.clip(S, 0, 100)
        for r, t in TG: rows += one(S, t, r, rep)
    elif KIND == "factor":  # rank-2 factor model matched to the leaderboard: S = mu + F L^T + eps, F rows resampled, eps ~ N(0, resid sd_j)
        mu = S0.mean(0); X = S0 - mu; U_, s_, Vt = np.linalg.svd(X, full_matrices=False); r = 2
        F = U_[:, :r] * s_[:r]; L = Vt[:r]; resid = X - F @ L; sd = resid.std(0)
        S = np.clip(mu + F[rng.integers(0, M0, M0)] @ L + rng.normal(size=(M0, n0)) * sd, 0, 100)
        rk = np.argsort(-S.mean(1), kind="stable")
        for r_, _ in TG: rows += one(S, int(rk[r_ - 1]), r_, rep)
    elif KIND == "tasksub":  # fixed targets, m tasks drawn without replacement (HELM n-dependence)
        for m in ([5, 10, 20, 30, 40] if LB == "helm" else [3, 4, 5]):
            cols = np.sort(rng.choice(n0, m, replace=False)); S = S0[:, cols]
            for r, t in TG:
                rr = one(S, t, r, rep)
                for x in rr: x["m"] = m
                rows += rr
    elif KIND == "task":
        cols = rng.integers(0, n0, n0); S = S0[:, cols]
        for r, t in TG: rows += one(S, t, r, rep)
    elif KIND == "field":
        fams = np.unique(FAM); keep_f = set(rng.choice(fams, int(0.8 * len(fams)), replace=False))
        for r, t in TG:
            keep = np.array([FAM[i] in keep_f or FAM[i] == FAM[t] or i == t for i in range(M0)])
            idx = np.where(keep)[0]; tt = int(np.where(idx == t)[0][0])
            rows += one(S0[idx], tt, r, rep)
    print(KIND, LB, rep, flush=True)
    return rows

if __name__ == "__main__":
    res = []
    with mp.Pool(NPROC) as p:
        for rr in p.imap_unordered(job, range(REPS), chunksize=1):  # partial output after every finished rep
            res.append(rr); df = pd.DataFrame([x for r_ in res for x in r_]); df["lb"] = LB; df["kind"] = KIND; df.to_csv(OUT + ".partial", index=False)
    df.to_csv(OUT, index=False)
