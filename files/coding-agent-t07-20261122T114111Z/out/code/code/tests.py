"""Known-answer / null / invariant tests. Output saved to results/tests.txt"""
import os, sys
os.environ["OMP_NUM_THREADS"] = "4"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from bp import *
from scipy.special import expit
out = []
def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); out.append(s)

# 1. random-mean MAE vs finite-population theory (real data, ifeval, targets = all models)
Y, names, nrem = load_bench("ifeval")
M, N = Y.shape
log(f"[1] ifeval M={M} N={N} dedup_removed={nrem}")
truth = Y.mean(1)
for n in [10, 50, 100, 180]:
    rng = np.random.default_rng(0)
    errs = []
    for r in range(2000):
        S, w = select_random(N, n, rng)
        errs.append(np.abs(est_wmean(Y[:, S], w) - truth))
    emp = np.mean(errs)
    # exact for hypergeometric-ish: E|err| ~ sqrt(2/pi) * sqrt(p(1-p)/n * (N-n)/(N-1)) (normal approx)
    th = np.mean(np.sqrt(2 / np.pi) * np.sqrt(truth * (1 - truth) / n * (N - n) / (N - 1)))
    log(f"    n={n}: empirical MAE {emp:.4f} vs normal-approx theory {th:.4f} (ratio {emp/th:.3f})")
    assert abs(emp / th - 1) < 0.08

# 2. IRT recovery on synthetic data (d=2 truth)
rng = np.random.default_rng(1)
Ms, Ns, d = 300, 2000, 2
th_t = rng.standard_normal((Ms, d)); A_t = rng.standard_normal((Ns, d)) * 0.8; b_t = rng.standard_normal(Ns) * 1.0
P = expit(th_t @ A_t.T + b_t); Ysyn = (rng.random(P.shape) < P).astype(np.float32)
src, tgt = np.arange(240), np.arange(240, 300)
irt = fit_irt(Ysyn[src], 2, 0.5, 0.05, 1.0, seed=0)
truth_s = Ysyn[tgt].mean(1); expected = P[tgt].mean(1)
for n in [25, 100]:
    errs_irt, errs_mean = [], []
    for r in range(50):
        S, w = select_random(Ns, n, rng)
        th = map_theta(irt["A"][S], irt["b"][S], Ysyn[tgt][:, S], 1.0)
        errs_irt.append(np.abs(est_irt_obs_pred(Ysyn[tgt][:, S], S, th, irt) - truth_s).mean())
        errs_mean.append(np.abs(est_wmean(Ysyn[tgt][:, S], w) - truth_s).mean())
    log(f"[2] synthetic d=2 n={n}: MAE IRT {np.mean(errs_irt):.4f} vs mean {np.mean(errs_mean):.4f}")
    assert np.mean(errs_irt) < np.mean(errs_mean)
# correlation of fitted vs true probabilities on source models
Pfit = expit(irt["theta"] @ irt["A"].T + irt["b"])
log(f"[2] fitted-vs-true probability corr (source) = {np.corrcoef(Pfit.ravel(), P[src].ravel())[0,1]:.4f}")
assert np.corrcoef(Pfit.ravel(), P[src].ravel())[0,1] > 0.97

# 3. CV-IRT unbiasedness under a deliberately wrong predictor (A scaled, b shifted)
bad = dict(A=0.3 * A_t, b=b_t + 1.0)   # wrong model: strongly biased predictions
n = 40; e_diff, e_irt, e_mean, e_shr = [], [], [], []
for r in range(1500):
    S, w = select_random(Ns, n, rng)
    cv = est_cv(Ysyn[tgt][:, S], S, w, bad["A"], bad["b"], 1.0, 5, rng, ("diff", "reg", "shrink"))
    th = map_theta(bad["A"][S], bad["b"][S], Ysyn[tgt][:, S], 1.0)
    e_diff.append((cv["diff"] - truth_s).mean()); e_irt.append((est_irt_obs_pred(Ysyn[tgt][:, S], S, th, bad) - truth_s).mean())
    e_shr.append((cv['shrink'] - truth_s).mean())
    e_mean.append((est_wmean(Ysyn[tgt][:, S], w) - truth_s).mean())
se = np.std(e_diff) / np.sqrt(len(e_diff))
log(f"[3] bad predictor: mean signed error  IRT-only {np.mean(e_irt):+.4f} | CV-diff {np.mean(e_diff):+.4f} (se {se:.4f}) | mean {np.mean(e_mean):+.4f}")
log(f"[3] CV-shrink mean signed error {np.mean(e_shr):+.4f}"); assert abs(np.mean(e_shr)) < 0.02
assert abs(np.mean(e_diff)) < 4 * se + 0.003 and abs(np.mean(e_irt)) > 0.03

# 4. Spearman / Kendall null at all n (random predictions vs fixed truth, T=20 and T=100)
for T in [20, 100]:
    tr = rng.random(T); r1, r2 = [], []
    for _ in range(3000):
        m = metrics(rng.random(T), tr); r1.append(m[3]); r2.append(m[4])
    log(f"[4] null T={T}: mean rho {np.mean(r1):+.4f}, mean tau {np.mean(r2):+.4f}")
    assert abs(np.mean(r1)) < 0.03 and abs(np.mean(r2)) < 0.03
# null with real estimators: shuffled truth
Yt = Y[:100]
for n in [10, 50, 100]:
    rs = []
    for r in range(300):
        S, w = select_random(N, n, rng)
        rs.append(metrics(est_wmean(Yt[:, S], w), rng.permutation(Yt.mean(1)))[3])
    log(f"[4] shuffled-truth rho with random-mean n={n}: {np.mean(rs):+.4f}")
    assert abs(np.mean(rs)) < 0.03

# 5. selection invariants (real data)
Ysrc = Y[:300]
for n in [10, 50, 100]:
    S, w = select_random(N, n, rng); assert len(set(S)) == n and abs(w.sum() - N) < 1e-6
    S, w = select_strat(Ysrc, n, rng); assert len(set(S)) == n and abs(w.sum() - N) < 1e-6
    S, w = select_anchor(Ysrc, n, 0); assert len(set(S)) == len(S) <= n and abs(w.sum() - N) < 1e-6
    log(f"[5] n={n}: random/strat/anchor selections valid (anchor returned {len(S)} items)")
S, w = select_strat(Ysrc, 50, rng)
# stratified estimator should have lower variance than SRS on difficulty-correlated outcomes
e1, e2 = [], []
tg = Y[300:].mean(1)
for r in range(300):
    S, w = select_strat(Ysrc, 25, rng); e1.append(np.abs(est_wmean(Y[300:][:, S], w) - tg).mean())
    S, w = select_random(N, 25, rng); e2.append(np.abs(est_wmean(Y[300:][:, S], w) - tg).mean())
log(f"[5] n=25 MAE strat {np.mean(e1):.4f} vs random {np.mean(e2):.4f}")
open("/work/results/tests.txt", "w").write("\n".join(out) + "\nALL TESTS PASSED\n")
log("ALL TESTS PASSED")
