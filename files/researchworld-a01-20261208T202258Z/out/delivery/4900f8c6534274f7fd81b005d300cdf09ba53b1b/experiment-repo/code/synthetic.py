"""E5: synthetic generators G1/G2, posterior-predictive check against a real board, and sweeps over (m, n, first-factor share).
Usage: synthetic.py check BOARD NSIM NPROC     -> results/synthetic_check_<board>.json
       synthetic.py sweep NPROC REPS           -> results/synthetic_sweep.csv.gz
"""
import sys, os, json, itertools, time
import numpy as np, pandas as pd
from multiprocessing import Pool
from scipy.stats import ks_2samp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards as B, solvers as sv

sv.TL = 15.0
RULES = ["mean", "median", "min", "borda", "plurality", "copeland"]


def calibrate(board, nfac):
    """Factor loadings (in points), residual sd per task, empirical factor scores, from the real board."""
    S = board.S; mu = S.mean(0); X = S - mu
    U, d, Vt = np.linalg.svd(X, full_matrices=False)
    F = U[:, :nfac] * d[:nfac]; L = Vt[:nfac].T                      # n x f, m x f
    resid = X - F @ L.T
    return dict(mu=mu, L=L, F=F / F.std(0), Lsc=L * F.std(0), sig=resid.std(0))


def generate(cal, n, rng, kind, m_idx=None):
    mu, Lsc, sig, F = cal["mu"], cal["Lsc"], cal["sig"], cal["F"]
    m = len(mu)
    z = F[rng.integers(0, len(F), n)] if kind == "G2" else rng.standard_normal((n, F.shape[1]))
    if kind == "G1":
        z = z[:, :1]; Lc = Lsc[:, :1]
        noise = rng.standard_normal((n, m)) * sig
    else:
        Lc = Lsc
        t = rng.standard_t(3, (n, m)) / np.sqrt(3.0)                   # unit-variance heavy tails
        sz = np.exp(0.3 * rng.standard_normal((n, 1)))                  # heteroscedastic across models
        noise = t * sig * sz
    S = mu + z @ Lc.T + noise
    return np.clip(S, 0, 100)


def synth_board(S, step):
    b = B.Board(); b.S = S; b.n, b.m = S.shape; b.step = np.full(b.m, step); b.official = S.mean(1); b.sd = S.std(0); b.best = S.max(0)
    b.rank_official = np.empty(b.n, int); b.rank_official[np.argsort(-b.official)] = np.arange(b.n); return b


def costs(S, step, K, rules=RULES):
    b = synth_board(S, step); m = b.m; out = []
    W = np.ones(m) / m
    for t in np.argsort(-b.official)[:K]:
        caps = B.caps_for(b, t, "B"); row = {}
        for r in rules:
            sr, wv = ("wmean", W) if r == "mean" else (r, None)
            c, d, st = sv.solve(b.S, t, sr, m, caps, np.ones(m), b.step, B.EPS, wv)
            row[r] = c if np.isfinite(c) else np.nan
        out.append(row)
    return pd.DataFrame(out)


def summarize(C):
    X = C.values.copy(); X[np.isnan(X)] = np.inf
    rho = []
    for i, j in itertools.combinations(range(X.shape[1]), 2):
        ri, rj = pd.Series(X[:, i]).rank().values, pd.Series(X[:, j]).rank().values
        rho.append(np.corrcoef(ri, rj)[0, 1] if ri.std() > 0 and rj.std() > 0 else np.nan)
    mx, mn = X.max(1), X.min(1)
    ratio = np.where(mn == mx, 1.0, (np.where(np.isinf(mx), 1e6, mx) + 1) / (mn + 1))     # 1-point floor (the zero-cost cases make plain ratios infinite)
    return dict(rho_median=float(np.nanmedian(rho)), rho_min=float(np.nanmin(rho)), ratio_median=float(np.median(ratio)), infeasible=float(np.isnan(C.values).mean()))


def _check_job(args):
    kind, seed, boardname, K = args
    board = B.helm_board(True) if boardname == "helm" else B.ollb_board(True)
    cal = calibrate(board, 1 if kind == "G1" else 2)
    S = generate(cal, board.n, np.random.default_rng(seed), kind)
    return kind, seed, costs(S, float(board.step.mean()), K)


def run_check(boardname, nsim, nproc, K=20):
    board = B.helm_board(True) if boardname == "helm" else B.ollb_board(True)
    # the pool is forked BEFORE any HiGHS solve in this process (forking after HiGHS started its threads deadlocks the children)
    with Pool(nproc) as p:
        jobs = [(k, s, boardname, K) for k in ("G1", "G2") for s in range(nsim)]
        pend = p.map_async(_check_job, jobs, chunksize=1)
        real = costs(board.S, float(board.step.mean()), K)  # same rule set / step convention as the simulated boards
        outs = pend.get()
    sr = summarize(real); res = {"board": board.name, "real": sr, "K": K, "nsim": nsim}
    for kind in ("G1", "G2"):
        ks, rhos = [], []
        for k, s, C in [o for o in outs if o[0] == kind]:
            kss = [ks_2samp(np.log1p(real[r].dropna()), np.log1p(C[r].dropna())).statistic for r in RULES if C[r].notna().sum() > 2 and real[r].notna().sum() > 2]
            ks.append(float(np.mean(kss))); rhos.append(summarize(C)["rho_median"])
        res[kind] = dict(ks_mean_over_rules_per_sim=ks, ks_median=float(np.median(ks)), rho_median_per_sim=rhos, rho_median_of_sims=float(np.median(rhos)),
                         pass_ks=bool(np.median(ks) <= 0.25), pass_rho=bool(abs(np.median(rhos) - sr["rho_median"]) <= 0.1))
        res[kind]["passes"] = res[kind]["pass_ks"] and res[kind]["pass_rho"]
    json.dump(res, open(f"/hutian/repo/results/synthetic_check_{boardname}.json", "w"), indent=1); print(json.dumps(res, indent=1))


def _sweep_job(args):
    m, n, share, rep, K = args
    rng = np.random.default_rng(1000 * rep + 7 * m + n + int(100 * share))
    # one-factor in standardised units with prescribed first-factor variance share, Student-t(3) noise, task scale 10 points, mean 50
    lam = np.sqrt(share) * 10.0; sg = np.sqrt(1 - share) * 10.0
    z = rng.standard_normal((n, 1)); t = rng.standard_t(3, (n, m)) / np.sqrt(3.0)
    S = np.clip(50 + 10 * 0 + lam * z + sg * t, 0, 100)
    C = costs(S, 0.01, K)
    return dict(m=m, n=n, share=share, rep=rep, **summarize(C))


def run_sweep(nproc, reps, K=10):
    grid = [(m, n, sh, r, K) for m in (6, 12, 24) for n in (100, 400, 1000) for sh in (0.3, 0.5, 0.7, 0.9) for r in range(reps)]
    t0 = time.time()
    with Pool(nproc) as p:
        rows = p.map(_sweep_job, grid, chunksize=1)
    pd.DataFrame(rows).to_csv("/hutian/repo/results/synthetic_sweep.csv.gz", index=False)
    print("sweep done", len(rows), round(time.time() - t0), "s")


if __name__ == "__main__":
    if sys.argv[1] == "check":
        run_check(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
    else:
        run_sweep(int(sys.argv[2]), int(sys.argv[3]))
