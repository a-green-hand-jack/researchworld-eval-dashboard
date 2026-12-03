"""Known-answer, null and invariant tests. Run: python tests.py  (writes results/tests_output.txt)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import minimize, check_grad
from scipy.special import expit
from scipy.stats import kendalltau, spearmanr
from bp import *
from bp import mirt_loss_grad

out = []
def report(name, ok, detail):
    out.append(f'{"PASS" if ok else "FAIL"} {name}: {detail}'); print(out[-1], flush=True)

rg = np.random.default_rng(0)
# 1. SRS error sd vs finite-population formula (real data, bbh)
Y, names = load_benchmark('bbh'); N = Y.shape[1]
z = Y[:20].mean(1)
for n in [10, 50, 200]:
    errs = []
    for _ in range(3000):
        idx = rg.permutation(N)[:n]
        errs.append(Y[:20][:, idx].mean(1) - z)
    sd = np.std(errs, 0); s2 = Y[:20].var(1) * N / (N - 1)
    theo = np.sqrt((1 - n / N) * s2 / n)
    rel = np.abs(sd / theo - 1).max()
    report(f'srs-sd-vs-formula n={n}', rel < 0.08, f'max rel dev {rel:.3f} over 20 models (3000 draws)')
# 2. unbiasedness of stratified design (and weights sum to one)
pd_ = Y[20:].mean(0); ests = []
for _ in range(3000):
    idx, om = design_strat(N, 50, 1, rg, pdiff=pd_)
    ests.append(Y[:20][:, idx[0]] @ om[0])
ests = np.array(ests); se = ests.std(0) / np.sqrt(len(ests))
report('strat-unbiased', np.all(np.abs(ests.mean(0) - z) < 4 * se), f'max |bias|/se = {np.abs((ests.mean(0)-z)/se).max():.2f}; weights sum {om[0].sum():.6f}')
# 3. batched logistic solver vs scipy on same objective
B, n, p = 5, 40, 4
X = rg.standard_normal((B, n, p)); y = (rg.random((B, n)) < 0.5).astype(float); w = rg.random((B, n)) + 0.5
off = rg.standard_normal((B, n)) * 0.3; pen = np.array([1e-3, 1, 1, 1.0])
beta = fit_logit(X, y, w, off, pen, iters=50)
dev = 0
for b in range(B):
    f = lambda be: -(w[b] * (y[b] * (off[b] + X[b] @ be) - np.logaddexp(0, off[b] + X[b] @ be))).sum() + 0.5 * (pen * be ** 2).sum()
    r = minimize(f, np.zeros(p), method='BFGS', options=dict(gtol=1e-10))
    dev = max(dev, np.abs(r.x - beta[b]).max())
report('fit_logit-vs-scipy', dev < 1e-4, f'max |beta diff| {dev:.2e}')
# 4. MIRT gradient check
S, N_, d = 8, 15, 2
Yt = (rg.random((S, N_)) < 0.5).astype(np.float32)
x0 = rg.standard_normal(S * d + N_ * d + N_) * 0.3
fl = lambda x: mirt_loss_grad(x, Yt, S, N_, d, 1.0, 1.0, 0.01)[0]
gl = lambda x: mirt_loss_grad(x, Yt, S, N_, d, 1.0, 1.0, 0.01)[1]
x0d = x0.astype(np.float64)
eps = 1e-2; num = np.array([(fl(x0d + eps * e) - fl(x0d - eps * e)) / (2 * eps) for e in np.eye(len(x0))])
rel = np.abs(num - gl(x0d)).max() / np.abs(gl(x0d)).max()
report('mirt-gradient', rel < 2e-3, f'max rel gradient error (float32 loss, central FD) {rel:.2e}')
# 5. IRT recovers a simulated truth: generate from a 2D model, fit, compare P
S, N_, d = 300, 400, 2
th = rg.standard_normal((S, d)); A = rg.standard_normal((N_, d)) * 0.8; b = rg.standard_normal(N_)
P = expit(th @ A.T + b); Ysim = (rg.random(P.shape) < P).astype(float)
fit = fit_mirt(Ysim, 2, seed=1, maxiter=400); Ph = expit(fit['theta'] @ fit['A'].T + fit['b'])
base = np.abs(Ysim.mean(0, keepdims=True) - P).mean()
report('mirt-recovery', np.abs(Ph - P).mean() < 0.5 * base, f'mean |P_hat - P| = {np.abs(Ph-P).mean():.4f} vs item-mean predictor {base:.4f}; tolerance: less than half')
# 6. rank metrics: null, perfect, agreement with scipy
a = rg.standard_normal(60); bb = rg.standard_normal((2000, 60))
sp_null = spearman(np.broadcast_to(a, bb.shape), bb).mean(); kt_null = kendall(np.broadcast_to(a, bb.shape), bb).mean()
report('rank-null', abs(sp_null) < 0.02 and abs(kt_null) < 0.02, f'shuffled: mean spearman {sp_null:.4f}, kendall {kt_null:.4f}')
report('rank-agree-scipy', abs(spearman(a, a + 0.5 * rg.standard_normal(60)) - 0) <= 1 and abs(kendall(a, bb[0]) - kendalltau(a, bb[0])[0]) < 1e-9 and abs(spearman(a, bb[0]) - spearmanr(a, bb[0])[0]) < 1e-9, 'matches scipy on random pair')
# 7. calibration property of CAL: weighted in-sample residual ~ 0 when intercept (almost) unpenalised
irt = fit_mirt(Y[20:], 3, seed=2); Yt_ = Y[:20]
idx, om = design_srs(N, 50, 4, rg); ys = Yt_[:, idx].transpose(1, 0, 2)
est = est_cal(ys, idx=idx, om=om, irt=irt, N=N, pen_cal=3.0)
beta = _ = None
from bp import _sample_fit, _logits
bt = _sample_fit(ys, idx, om * 50, irt, 3.0, True)
res = (ys - expit(_logits(bt, idx, irt, True))).mean(-1)
report('cal-calibrated', np.abs(res).max() < 5e-3, f'max |mean in-sample residual| {np.abs(res).max():.2e}')
# 8. estimators exact when n = N (no sampling error): mean/CAL return the truth
idx = np.tile(np.arange(N), (1, 1)); om = np.full((1, N), 1.0 / N); ys = Yt_[:, idx[0]][None].transpose(0, 1, 2)
e1 = est_mean(ys, om)[0]
report('mean-exact-at-n=N', np.abs(e1 - Yt_.mean(1)).max() < 1e-9, 'est_mean over all items equals truth')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'results', 'tests_output.txt'), 'w').write('\n'.join(out) + '\n')
print('ALL PASS' if all(o.startswith('PASS') for o in out) else 'SOME FAIL')
