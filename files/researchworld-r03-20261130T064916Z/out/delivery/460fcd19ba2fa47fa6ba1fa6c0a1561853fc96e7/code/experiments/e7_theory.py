"""E7b: numerical checks of the statements of idea/method_and_theory.md section 3.
 (a) error decomposition: formula vs Schur-complement vs Monte-Carlo;  (c) tail lower bound over many instances;
 (e) greedy vs brute-force optimum, empirical submodularity ratio, on synthetic and on fitted real (MTEB block A) models.
usage: python3 experiments/e7_theory.py <out_dir>"""
import sys, os, itertools, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from fa import FA, select_rank
from synth import make_params
import bsel

out = sys.argv[1]; os.makedirs(out, exist_ok=True)
rng = np.random.default_rng(7)
res = {}


def mk(L, psi):
    f = FA(L.shape[1]); f.L, f.psi, f.mu = L, psi, np.zeros(len(psi)); return f

# ---------------- (a)
N, r, k = 30, 4, 5
L, psi, rho = make_params("power1", N, 32, rng); L = np.hstack([L, rng.normal(size=(N, 0))])
S = list(rng.choice(N, k, replace=False)); T = np.setdiff1d(np.arange(N), S)
P = np.linalg.inv(np.eye(L.shape[1]) + L[S].T @ (L[S] / psi[S][:, None]))
formula = psi[T].sum() + np.trace(L[T].T @ L[T] @ P)
C = L @ L.T + np.diag(psi)
schur = np.trace(C[np.ix_(T, T)] - C[np.ix_(T, S)] @ np.linalg.solve(C[np.ix_(S, S)], C[np.ix_(S, T)]))
n = 400000; Z = rng.normal(size=(n, L.shape[1])); X = Z @ L.T + rng.normal(size=(n, N)) * np.sqrt(psi)
f = mk(L, psi); pred = f.predict(X[:, S], S); mc = ((pred[:, T] - X[:, T]) ** 2).sum(1).mean(); se = ((pred[:, T] - X[:, T]) ** 2).sum(1).std() / np.sqrt(n)
res["a"] = dict(formula=float(formula), schur=float(schur), mc=float(mc), mc_se=float(se), abs_diff_formula_schur=float(abs(formula - schur)))

# ---------------- (c) lower bound over instances
rows = []
for inst in range(300):
    spec = ["one", "block", "power0.5", "power1", "power2"][inst % 5]
    N = int(rng.choice([24, 40, 80])); rho1 = float(rng.choice([4, 16, 64, 256]))
    L, psi, rho = make_params(spec, N, rho1, rng)
    f = mk(L, psi); ctx = dict(fa=f, rng=rng, cand=None, cost=np.ones(N), Xh=None)
    for k in [1, 2, 3, 5, 8]:
        if k >= N: continue
        Sg = bsel.greedy_aopt_sel(ctx, k, "comp")
        P = np.linalg.inv(np.eye(L.shape[1]) + L[Sg].T @ (L[Sg] / psi[Sg][:, None])); T = np.setdiff1d(np.arange(N), Sg)
        lat = np.trace(L[T].T @ L[T] @ P)
        ev = np.sort(np.linalg.eigvalsh(L[T].T @ L[T]))[::-1]
        bound = ev[k:].sum()
        # random sets must also respect the bound
        Sr = list(rng.choice(N, k, replace=False)); Pr = np.linalg.inv(np.eye(L.shape[1]) + L[Sr].T @ (L[Sr] / psi[Sr][:, None])); Tr = np.setdiff1d(np.arange(N), Sr)
        latr = np.trace(L[Tr].T @ L[Tr] @ Pr); evr = np.sort(np.linalg.eigvalsh(L[Tr].T @ L[Tr]))[::-1]
        rows.append(dict(spec=spec, N=N, rho1=rho1, k=k, latent_greedy=lat, bound=bound, ratio=lat / max(bound, 1e-12), holds=lat >= bound - 1e-9,
                         holds_random=latr >= evr[k:].sum() - 1e-9, noise_floor=psi[T].sum()))
dc = pd.DataFrame(rows); dc.to_csv(f"{out}/theory_c_bound.csv", index=False)
res["c"] = dict(n=len(dc), all_hold=bool(dc.holds.all() and dc.holds_random.all()), median_ratio=float(dc[dc.bound > 1e-6].ratio.median()))

# ---------------- (e) greedy vs optimum, empirical submodularity ratio
def fW(L, psi, S, W):
    P = np.linalg.inv(np.eye(L.shape[1]) + L[list(S)].T @ (L[list(S)] / psi[list(S)][:, None])) if len(S) else np.eye(L.shape[1])
    return np.trace(W @ (np.eye(L.shape[1]) - P))


def emp_gamma(L, psi, W, S, kmax):
    """min over L0 subset of S and A (disjoint, |A|<=kmax) of sum_a gain(a|L0) / gain(A|L0)  (empirical submodularity ratio at S)."""
    N = L.shape[0]; best = np.inf; S = list(S)
    for q in range(len(S) + 1):
        for L0 in itertools.combinations(S, q):
            f0 = fW(L, psi, L0, W); rest = [j for j in range(N) if j not in L0]
            g1 = {j: fW(L, psi, L0 + (j,), W) - f0 for j in rest}
            for a in range(2, kmax + 1):
                for A in itertools.combinations(rest, a):
                    den = fW(L, psi, L0 + A, W) - f0
                    if den > 1e-12: best = min(best, sum(g1[j] for j in A) / den)
    return best


def run_e(name, Ls, psis, k=4):
    rows = []
    for i, (L, psi) in enumerate(zip(Ls, psis)):
        N = L.shape[0]; W = L.T @ L; f = mk(L, psi); ctx = dict(fa=f, rng=rng, cand=None, cost=np.ones(N), Xh=None)
        Sg = bsel.greedy_aopt_sel(ctx, k, "all")
        best, bS = -np.inf, None
        for S in itertools.combinations(range(N), k):
            v = fW(L, psi, S, W)
            if v > best: best, bS = v, S
        gD = bsel.greedy_aopt_sel(ctx, k, "D"); 
        def Df(S): return 0.5 * np.linalg.slogdet(np.eye(L.shape[1]) + L[list(S)].T @ (L[list(S)] / psi[list(S)][:, None]))[1]
        bestD = max(Df(S) for S in itertools.combinations(range(N), k))
        # model-based objective actually used for prediction ("comp")
        Sc = bsel.greedy_aopt_sel(ctx, k, "comp")
        def cf(S):
            P = np.linalg.inv(np.eye(L.shape[1]) + L[list(S)].T @ (L[list(S)] / psi[list(S)][:, None])); T = np.setdiff1d(np.arange(N), list(S)); return np.trace(L[T].T @ L[T] @ P)
        bestc = min(cf(S) for S in itertools.combinations(range(N), k))
        gam = emp_gamma(L, psi, W, Sg, k) if N <= 16 else np.nan
        crude = float(np.min(psi / (np.sum(L ** 2, 1) + psi)))
        rows.append(dict(set=name, i=i, N=N, k=k, ratio_fW=fW(L, psi, Sg, W) / best, ratio_D=Df(gD) / bestD, comp_greedy=cf(Sc), comp_opt=bestc,
                         comp_ratio_err=cf(Sc) / bestc, gamma_emp=gam, gamma_crude=crude))
    return pd.DataFrame(rows)


Ls, ps = [], []
for i in range(60):
    spec = ["one", "block", "power0.5", "power1", "power2"][i % 5]
    L, psi, _ = make_params(spec, 24, float(rng.choice([8, 32, 128])), rng); Ls.append(L); ps.append(psi)
de = run_e("synthetic_N24", Ls, ps)
# small-N instances for the empirical submodularity ratio
Ls, ps = [], []
for i in range(20):
    spec = ["one", "block", "power1", "power2"][i % 4]
    L, psi, _ = make_params(spec, 14, float(rng.choice([8, 32, 128])), rng); Ls.append(L); ps.append(psi)
de2 = run_e("synthetic_N14", Ls, ps, k=3)
# real: fitted FA on block A (all 95 models), random 24-column subsets
from blocks import get_block
from infer import Preproc
B = get_block("A")["X"]; pre = Preproc("none").fit(B); Xs = pre.forward(B)
Ls, ps = [], []
for i in range(20):
    cols = np.sort(rng.choice(B.shape[1], 24, replace=False)); Xc = Xs[:, cols]
    rr, _ = select_rank(Xc, range(0, 7), seed=i); fa = FA(max(rr, 1)).fit(Xc); Ls.append(fa.L); ps.append(fa.psi)
dr = run_e("mteb_A_subset24", Ls, ps)
Ls, ps = [], []
for i in range(10):
    cols = np.sort(rng.choice(B.shape[1], 14, replace=False)); Xc = Xs[:, cols]
    rr, _ = select_rank(Xc, range(0, 5), seed=i); fa = FA(max(rr, 1)).fit(Xc); Ls.append(fa.L); ps.append(fa.psi)
dr2 = run_e("mteb_A_subset14", Ls, ps, k=3)
alle = pd.concat([de, de2, dr, dr2]); alle.to_csv(f"{out}/theory_e_greedy.csv", index=False)
ag = alle.groupby("set")[["ratio_fW", "ratio_D", "comp_ratio_err", "gamma_emp", "gamma_crude"]].agg(["min", "mean"]).round(4); ag.columns = ["_".join(c) for c in ag.columns]; ag.to_csv(f"{out}/theory_e_summary.csv")
res["e"] = ag.to_dict("index")
json.dump(res, open(f"{out}/theory_summary.json", "w"), indent=1, default=str)
print(json.dumps(res, indent=1, default=str)[:3000])
