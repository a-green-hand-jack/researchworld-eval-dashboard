"""Per-claim sensitivity table: for every pair claim "i above j" of a dataset, the gap, SEs, N_eff and k (linear /
one-shot / greedy, exact-verified) per action family, plus random-change yardsticks at equal k.
usage: python run_claims.py DATASET OUT.csv [--claims adjacent|all|topK] [--families ...] [--R 100] [--procs 4]"""
import argparse, sys, time, os
import numpy as np, pandas as pd
from multiprocessing import Pool
from lbstab import data, bt, attacks as A, noise

SEED = 20261204
G = {}


def load(name):
    if name == "mtbench_human": return data.mtbench("human")
    if name == "mtbench_gpt4": return data.mtbench("gpt4")
    if name == "arena55k": return data.arena55k()
    if name.startswith("nba_"): return data.nba_season(int(name[4:]))
    raise ValueError(name)


def claim_list(V, beta, mode):
    order = np.argsort(-beta[:V.P])
    if mode.startswith("adjacent"):
        top = int(mode[8:] or V.P)
        return [(order[r], order[r + 1]) for r in range(min(top, V.P) - 1)]
    if mode.startswith("all") and mode != "all":
        top = int(mode[3:])
        return [(order[r], order[s]) for r in range(min(top, V.P)) for s in range(r + 1, min(top, V.P))]
    if mode == "all":
        return [(order[r], order[s]) for r in range(V.P) for s in range(r + 1, V.P)]
    raise ValueError(mode)


def one(args):
    ci, (i, j), families, R, units, B = args
    V, at, Bv, Bc = G["V"], G["at"], G["Bv"], G["Bc"]
    st, a, psi = A.claim_stats(V, at.beta_hat, i, j)
    gb_v = Bv @ a if Bv is not None else None
    gb_c = Bc @ a if Bc is not None else None
    touch = (V.i == i) | (V.j == i) | (V.i == j) | (V.j == j)
    st.update(se_boot_vote=float(np.std(gb_v, ddof=1)) if gb_v is not None else np.nan,
              se_boot_cluster=float(np.std(gb_c, ddof=1)) if gb_c is not None else np.nan,
              rms_psi_N=float(np.sqrt(np.mean(psi ** 2))),
              rms_psi_touch=float(np.sqrt(np.sum(psi[touch] ** 2) / max(1, touch.sum()))),
              psi_max_over_se=float(psi.max() / st["se_vote"]),
              psi_kurt_touch=float(np.mean(psi[touch] ** 4) / max(np.mean(psi[touch] ** 2), 1e-300) ** 2))
    rows = []
    kmax = V.N // 3
    for fam in families:
        for unit in units:
            if unit == "cluster" and fam != "remove":
                continue
            t0 = time.time()
            kl, gap = at.linear(a, fam, unit)
            kmx = kmax if unit == "vote" else int(V.cluster.max() + 1)
            ko = at.oneshot(a, fam, kmx, kl) if unit == "vote" else None
            kg, traj = at.greedy(a, fam, kmx, unit=unit)
            cands = [k for k in (ko, kg) if k is not None]
            kbest = min(cands) if cands else None
            row = dict(dataset=G["name"], i=V.names[i], j=V.names[j], rank_i=int(np.sum(at.beta_hat[:V.P] > at.beta_hat[i])),
                       rank_j=int(np.sum(at.beta_hat[:V.P] > at.beta_hat[j])), family=fam, unit=unit,
                       k_lin=kl, k_oneshot=ko, k_greedy=kg, k_best=kbest, kmax=kmx, secs=time.time() - t0, **st)
            if R and unit == "vote" and kbest is not None and fam in ("remove", "flip_swap", "flip_pooled"):
                g = noise.random_change(V, at.beta_hat, a, fam, kbest, R, SEED + ci)
                row.update(rand_gap_mean=float(g.mean()), rand_gap_sd=float(g.std(ddof=1)),
                           rand_p_reverse=float(np.mean(g <= 0)), rand_R=R,
                           rand_sd_analytic=float(st["se_vote"] * np.sqrt(kbest / max(V.N - kbest, 1))) if fam == "remove" else np.nan)
            rows.append(row)
    return rows


def run_dataset(name, claims_mode, families, units, R, B, procs=1, chunk=None):
    V = load(name)
    at = A.Attacker(V)
    G.update(name=name, V=V, at=at)
    G["Bv"] = bt.bootstrap_betas(V, B, SEED, cluster=False, beta0=at.beta_hat) if B else None
    G["Bc"] = bt.bootstrap_betas(V, B, SEED + 1, cluster=True, beta0=at.beta_hat) if (B and V.cluster is not None) else None
    claims = claim_list(V, at.beta_hat, claims_mode)
    if chunk:
        c, n = map(int, chunk.split("/")); claims = claims[c::n]
    jobs = [(ci, cl, families.split(","), R, [u for u in units.split(",") if u == "vote" or V.cluster is not None], B)
            for ci, cl in enumerate(claims)]
    if procs > 1:
        with Pool(procs) as p:
            res = p.map(one, jobs, chunksize=1)
    else:
        res = [one(j) for j in jobs]
    return pd.DataFrame([r for rr in res for r in rr])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset"); ap.add_argument("out")
    ap.add_argument("--claims", default="adjacent")
    ap.add_argument("--families", default=",".join(A.FAMILIES))
    ap.add_argument("--units", default="vote,cluster")
    ap.add_argument("--R", type=int, default=100)
    ap.add_argument("--B", type=int, default=200)
    ap.add_argument("--procs", type=int, default=1)
    ap.add_argument("--chunk", default=None, help="a/b: process the a-th of b chunks of the claim list")
    a = ap.parse_args()
    df = run_dataset(a.dataset, a.claims, a.families, a.units, a.R, a.B, a.procs, a.chunk)
    df.to_csv(a.out, index=False)
    print(a.dataset, len(df), "rows ->", a.out)


if __name__ == "__main__":
    main()
