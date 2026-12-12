"""E4 (claim C5): R independent runs per instance at a ladder of budgets, with the within-run diagnostics computed from each
single run. Output results/e4/<dataset>__<model>.npz. One run = one deployed explanation; diagnostics use only that run.

Diagnostics per run, for the top-1 conclusion (feature ranked 1 vs 2 by |phi_hat|) and the top-3 conclusion (3rd vs 4th):
  gap      Delta_hat / S_hat                (gap-only: the run's own estimate of the normalised gap)
  z_cl     Delta_hat / SE, SE from the robust (HC0 sandwich) covariance of the weighted-least-squares fit (Covert-Lee style)
  z_boot   Delta_hat / SD of Delta over B coalition-bootstrap refits (resample the evaluated coalitions)
  z_perm   (arm D only) Delta_hat / SE over the antithetic permutation pairs
  margin   prediction margin |f(x)| (logit models) or |f(x)-0.5| (RF, probability scale)
"""
import argparse, json, os, time
import numpy as np
from common import Pipeline
from explain import Game, kernel_shap_paired, _solve_efficient
from grid import pick_instances, run_seed

BOOT = 50
FIELDS = ["gap1", "z_cl1", "z_boot1", "gap3", "z_cl3", "z_boot3"]


def _wls(M, W, y, total):
    d = M.shape[1]
    y2 = y - M[:, -1] * total
    X = M[:, :-1] - M[:, [-1]]
    WX = W[:, None] * X
    A = X.T @ WX
    try:
        Ainv = np.linalg.inv(A)
    except np.linalg.LinAlgError:
        Ainv = np.linalg.pinv(A)
    w = Ainv @ (WX.T @ y2)
    return w, X, y2, Ainv


def _cov_phi(M, W, y, total):
    """Robust covariance of phi_hat (d,d) from the HC0 sandwich of the efficient-constrained WLS."""
    d = M.shape[1]
    w, X, y2, Ainv = _wls(M, W, y, total)
    r = y2 - X @ w
    Xw = X * (W * r)[:, None]
    V = Ainv @ (Xw.T @ Xw) @ Ainv
    T = np.vstack([np.eye(d - 1), -np.ones((1, d - 1))])
    return T @ V @ T.T


def _boot_phi(M, W, y, total, rng, B=BOOT):
    n = len(M); out = np.empty((B, M.shape[1]))
    for b in range(B):
        ix = rng.integers(0, n, n)
        out[b] = _solve_efficient(M[ix].astype(float), W[ix], y[ix], total)
    return out


def _delta(phi, u, v):
    return abs(phi[u]) - abs(phi[v])


def diag_kernel(game, s, rng):
    phi, ex = kernel_shap_paired(game, s, rng, return_extra=True)
    M, W, y = ex["M"].astype(float), ex["W"], ex["y"]; total = game.fx - game.v0
    order = np.argsort(-np.abs(phi), kind="stable"); S = np.abs(phi).sum()
    V = _cov_phi(M, W, y, total); bp = _boot_phi(M, W, y, total, rng)
    out = {}
    for k in (1, 3):
        u, v = order[k - 1], order[k]; dl = _delta(phi, u, v)
        su, sv = np.sign(phi[u]), np.sign(phi[v])
        var = V[u, u] + V[v, v] - 2 * su * sv * V[u, v]
        sd = np.std(np.abs(bp[:, u]) - np.abs(bp[:, v]), ddof=1)
        out[f"gap{k}"] = dl / S; out[f"z_cl{k}"] = dl / np.sqrt(max(var, 1e-30)); out[f"z_boot{k}"] = dl / max(sd, 1e-15)
    return phi, np.array([out[f] for f in FIELDS])


def diag_perm(game, s, rng):
    """Antithetic permutation sampling returning phi_hat and the per-pair increments for the permutation-spread diagnostic."""
    d = game.d
    npairs = max(1, int(s // (2 * (d - 1))))
    perms = np.array([rng.permutation(d) for _ in range(npairs)])
    allp = np.concatenate([perms, perms[:, ::-1]])
    masks = np.zeros((len(allp), d - 1, d), bool)
    for r, pm in enumerate(allp):
        c = np.zeros(d, bool)
        for j in range(d - 1):
            c[pm[j]] = True; masks[r, j] = c
    vals = game.v(masks.reshape(-1, d)).reshape(len(allp), d - 1)
    chain = np.concatenate([np.full((len(allp), 1), game.v0), vals, np.full((len(allp), 1), game.fx)], axis=1)
    inc = np.diff(chain, axis=1)
    contrib = np.zeros((len(allp), d))
    for r, pm in enumerate(allp): contrib[r, pm] = inc[r]
    pair = (contrib[:npairs] + contrib[npairs:]) / 2
    phi = pair.mean(0)
    order = np.argsort(-np.abs(phi), kind="stable"); S = np.abs(phi).sum()
    out = []
    for k in (1, 3):
        u, v = order[k - 1], order[k]; dl = _delta(phi, u, v)
        su, sv = np.sign(phi[u]), np.sign(phi[v])
        per = su * pair[:, u] - sv * pair[:, v]
        se = np.std(per, ddof=1) / np.sqrt(npairs) if npairs > 1 else np.nan
        out += [dl / S, dl / se if (se and se > 0) else np.inf]
    return phi, np.array(out)   # gap1, z_perm1, gap3, z_perm3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset"); ap.add_argument("--model"); ap.add_argument("--N", type=int, default=60)
    ap.add_argument("--R", type=int, default=50); ap.add_argument("--mults", default="4,8,16,32"); ap.add_argument("--perm-mult", type=int, default=8)
    ap.add_argument("--out", default="results/e4"); ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    t0 = time.time()
    P = Pipeline(a.dataset, a.model, seed=a.seed)
    inst = pick_instances(P, a.N); X = P.Zte[inst]; d = P.d
    games = [Game(P, x) for x in X]
    res = {"inst": inst, "fx": np.array([g.fx for g in games]), "v0": np.array([g.v0 for g in games]), "d": d,
           "margin": np.array([abs(g.fx - 0.5) if a.model == "rf" else abs(g.fx) for g in games])}
    meta = dict(dataset=a.dataset, model=a.model, d=d, N=len(inst), R=a.R, acc=P.acc, auc=P.auc, budgets={}, boot=BOOT)
    from explain import exact_phi
    if a.model in ("lr", "rf", "gbdt") or d <= 11:
        res["exact"] = exact_phi(P, X).astype(np.float64)
    for m in [int(x) for x in a.mults.split(",")]:
        s = m * d; ts = time.time()
        phis = np.zeros((len(inst), a.R, d), np.float32); dg = np.zeros((len(inst), a.R, len(FIELDS)), np.float32)
        for i in range(len(inst)):
            for r in range(a.R):
                g = Game(P, X[i]); rng = np.random.default_rng(run_seed(a.dataset, a.model, a.seed, inst[i], "E4B", s, r))
                phi, dd = diag_kernel(g, s, rng); phis[i, r] = phi; dg[i, r] = dd
        res[f"phi__B__{s}"] = phis; res[f"diag__B__{s}"] = dg; meta["budgets"][f"B__{s}"] = dict(sec=time.time() - ts, mult=m)
        print(f"[{a.dataset} {a.model}] B s={s} {time.time()-ts:.0f}s", flush=True)
    s = a.perm_mult * d; ts = time.time()
    phis = np.zeros((len(inst), a.R, d), np.float32); dg = np.zeros((len(inst), a.R, 4), np.float32)
    for i in range(len(inst)):
        for r in range(a.R):
            g = Game(P, X[i]); rng = np.random.default_rng(run_seed(a.dataset, a.model, a.seed, inst[i], "E4D", s, r))
            phi, dd = diag_perm(g, s, rng); phis[i, r] = phi; dg[i, r] = dd
    res[f"phi__D__{s}"] = phis; res[f"diag__D__{s}"] = dg; meta["budgets"][f"D__{s}"] = dict(sec=time.time() - ts, mult=a.perm_mult)
    meta["total_s"] = time.time() - t0
    os.makedirs(a.out, exist_ok=True)
    np.savez_compressed(f"{a.out}/{a.dataset}__{a.model}.npz", **res); json.dump(meta, open(f"{a.out}/{a.dataset}__{a.model}.json", "w"), indent=1)


if __name__ == "__main__":
    main()
