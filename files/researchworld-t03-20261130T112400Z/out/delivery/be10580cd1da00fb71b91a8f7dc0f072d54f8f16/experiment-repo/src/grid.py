"""Run explainer arms on one (dataset, model, retrain seed) cell and save the raw attribution vectors.

Output: results/<tag>/<dataset>__<model>__s<seed>.npz with
  inst (N,)           test-set row indices explained
  fx, v0 (N,)         model output at x, mean background output
  exact (N,d)|absent  reference attribution (closed form / TreeSHAP / enumeration)
  phi__<arm>__<s> (N,R,d)  independent runs
  and a JSON of timings and settings in the same directory.
"""
import argparse, json, os, sys, time, zlib
import numpy as np
from common import Pipeline
from explain import (Game, exact_phi, kernel_shap_paired, permutation_antithetic, lib_kernel_default,
                     lib_permutation_default, mc_sampling_plain)

SEED_INST = 12345


def budgets(d):
    """Coalition budgets bracketing the library default 2d+2048 (cap 2^d-2)."""
    cap = 2 ** d - 2
    base = [2 * d, 4 * d, 8 * d, 16 * d, 2 * d + 2048, 4 * (2 * d + 2048)]
    out = []
    for s in base:
        s = min(s, cap)
        if s not in out: out.append(s)
    return out


def run_seed(*key):
    return zlib.crc32("|".join(map(str, key)).encode()) % (2 ** 31)


def pick_instances(P, N):
    rng = np.random.RandomState(SEED_INST)
    return rng.choice(len(P.Zte), min(N, len(P.Zte)), replace=False)


def explain_once(arm, game, s, seed):
    rng = np.random.default_rng(seed)
    if arm == "B":
        phi, extra = kernel_shap_paired(game, s, rng, return_extra=True)
        explain_once.singular = extra["singular"]
        return phi
    if arm == "D": return permutation_antithetic(game, s, rng)
    if arm == "E": return mc_sampling_plain(game, s, rng)
    if arm == "A_kernel": return lib_kernel_default(game, seed % (2 ** 31), nsamples="auto" if s == 0 else int(s))  # s=0: library default 2d+2048
    if arm == "A_kernel_l1off": return lib_kernel_default(game, seed % (2 ** 31), nsamples="auto" if s == 0 else int(s), l1_reg=0)  # shipped sampler, l1 selection switched off
    if arm == "A_perm": return lib_permutation_default(game, seed % (2 ** 31))
    raise ValueError(arm)


def run_cell(dataset, kind, seed, spec, tag="main", out="results", exact=True, N_exact=None, part="all", bg_seed=None, sampler_seed=None, m=100):
    """spec: {arm: {s: [N, R]}}; instances are the first N of a fixed random order, so smaller N is nested in larger."""
    t0 = time.time()
    P = Pipeline(dataset, kind, seed=seed, bg_seed=bg_seed, m=m)
    Nmax = max([n for a in spec.values() for n, _ in a.values()] + [N_exact or 0])
    inst = pick_instances(P, Nmax)
    X = P.Zte[inst]
    res = {"inst": inst}
    timing = {"dataset": dataset, "model": kind, "seed": seed, "bg_seed": bg_seed, "background_m": m, "sampler_seed": sampler_seed, "d": P.d, "acc": P.acc, "auc": P.auc, "arms": {}, "spec": spec}
    g0 = [Game(P, x) for x in X]
    res["fx"] = np.array([g.fx for g in g0]); res["v0"] = np.array([g.v0 for g in g0])
    if exact and (N_exact or 0) > 0:
        te = time.time()
        ne = min(N_exact or Nmax, Nmax)
        res["exact"] = exact_phi(P, X[:ne]).astype(np.float64)
        timing["exact_s"] = time.time() - te; timing["N_exact"] = ne
    for arm, bl in spec.items():
        for s, (Nn, Rn) in bl.items():
            s = int(s)
            ts = time.time(); ev = 0
            arr = np.zeros((Nn, Rn, P.d), np.float32)
            sing = np.zeros((Nn, Rn), bool)
            for i in range(Nn):
                for r in range(Rn):
                    g = Game(P, X[i])
                    arr[i, r] = explain_once(arm, g, s, run_seed(dataset, kind, seed if sampler_seed is None else sampler_seed, inst[i], arm, s, r))
                    ev += g.n_evals
                    if arm == "B": sing[i, r] = explain_once.singular
            el = time.time() - ts
            res[f"phi__{arm}__{s}"] = arr
            if arm == "B": res[f"sing__B__{s}"] = sing   # rank-deficient normal matrix (min-norm solution used)
            timing["arms"][f"{arm}__{s}"] = dict(N=Nn, R=Rn, sec=el, sec_per_run=el / (Nn * Rn), coalitions_per_run=ev / (Nn * Rn))
            print(f"[{dataset} {kind} s{seed}] {arm} s={s} N={Nn} R={Rn} {el:.1f}s ({el/(Nn*Rn):.3f}s/run)", flush=True)
    timing["total_s"] = time.time() - t0
    os.makedirs(f"{out}/{tag}", exist_ok=True)
    stem = f"{out}/{tag}/{dataset}__{kind}__s{seed}" + ("" if bg_seed is None else f"b{bg_seed}") + f"__{part}"
    np.savez_compressed(stem + ".npz", **res)
    json.dump(timing, open(stem + ".json", "w"), indent=1)
    return timing


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset"); ap.add_argument("--model"); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--spec", required=True, help="json {arm:{s:[N,R]}}"); ap.add_argument("--tag", default="main")
    ap.add_argument("--out", default="results"); ap.add_argument("--no-exact", action="store_true")
    ap.add_argument("--n-exact", type=int, default=None); ap.add_argument("--part", default="all"); ap.add_argument("--bg-seed", type=int, default=None)
    ap.add_argument("--sampler-seed", type=int, default=None, help="seed entering the explainer RNG streams (default: the model seed); common random numbers across retrains")
    ap.add_argument("--m", type=int, default=100, help="number of background rows (C4 robustness: 50 and 200)")
    a = ap.parse_args()
    run_cell(a.dataset, a.model, a.seed, json.loads(a.spec), a.tag, a.out, not a.no_exact, a.n_exact, a.part, a.bg_seed, a.sampler_seed, a.m)
