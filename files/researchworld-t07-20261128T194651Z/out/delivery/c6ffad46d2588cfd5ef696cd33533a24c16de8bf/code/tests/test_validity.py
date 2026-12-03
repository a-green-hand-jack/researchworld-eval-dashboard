"""Validity checks (study outline row V).  python -I code/tests/test_validity.py [OUT.txt]
 1. EXACT design-unbiasedness of the two-phase difference estimator given S1: the expectation of theta_hat over the whole
    design (all N2! random orders x the continuous start u, integrated exactly: the sample is piecewise constant in u) equals
    theta to machine precision, for arbitrary g, y and for uniform / Neyman / floored / certainty-item inclusion probabilities.
 2. Fixed sample size and exact marginal inclusion probabilities of the sampler.
 3. Monte-Carlo coverage of the Wald (Hajek), rescaled-bootstrap and empirical-Bernstein 90% intervals on a synthetic
    population (known theta), and approximate unbiasedness of the cross-fitted single-phase estimator.
"""
import sys, os, itertools
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from bpred import design as D, core, predict as P

log = []
def say(*a):
    s = " ".join(str(x) for x in a); print(s); log.append(s)

def exact_expectation(pi, f_of_sample):
    """E over (perm, u) of f(sample); integrates u exactly."""
    N = len(pi); n = int(round(pi.sum())); tot = 0.0; cnt = 0; incl = np.zeros(N); sizes = set()
    for perm in itertools.permutations(range(N)):
        perm = np.array(perm); cs = np.cumsum(pi[perm])
        frac = np.unique(np.concatenate([[0.0, 1.0], np.mod(cs, 1.0)]))
        for a, b in zip(frac[:-1], frac[1:]):
            if b - a < 1e-14: continue
            u = 0.5 * (a + b)
            S = D.systematic_pps(pi, None, perm=perm, u=u)
            sizes.add(len(set(S.tolist())))
            tot += (b - a) * f_of_sample(S); incl[S] += (b - a)
        cnt += 1
    return tot / cnt, incl / cnt, sizes

rng = np.random.default_rng(0)
worst = 0.0
for trial in range(6):
    N1, Np = 3, 6
    N = N1 + Np
    y = (rng.random(N) < 0.5).astype(float); g = rng.random(N)
    S1 = np.sort(rng.choice(N, N1, replace=False)); pool = np.setdiff1d(np.arange(N), S1)
    n2 = [2, 3, 3, 2, 4, 3][trial]
    w = [np.ones(Np), rng.random(Np) ** 2, np.abs(y[pool] - g[pool]), rng.random(Np), np.r_[50, np.ones(Np - 1)], rng.random(Np)][trial]
    fa = [0.0, 0.2, 0.5, 0.2, 0.2, 0.0][trial]
    pi = D.inclusion_probs(w, n2, fa)
    assert abs(pi.sum() - n2) < 1e-9 and pi.max() <= 1 + 1e-12
    def est(S):
        th, var, _ = core.two_phase(y, g, S1, pool[S], pi[S], N); return th
    E, incl, sizes = exact_expectation(pi, est)
    theta = y.mean()
    worst = max(worst, abs(E - theta))
    say(f"trial {trial}: n2={n2} floor={fa} pi=[{pi.min():.3f},{pi.max():.3f}] sizes={sizes} max|P(incl)-pi|={np.abs(incl-pi).max():.2e} E[theta_hat]-theta={E-theta:+.2e}")
    assert sizes == {n2} and np.abs(incl - pi).max() < 1e-9
say(f"EXACT-UNBIASEDNESS: max |E[theta_hat]-theta| over trials = {worst:.2e}")
assert worst < 1e-9

# --- Monte-Carlo: coverage on a synthetic population and cross-fit bias
N = 3000
rng = np.random.default_rng(1)
Ms = 60
ab = rng.normal(0, 1, Ms); b = rng.normal(0, 1.2, N); a = 0.5 + rng.random(N)
A = (rng.random((Ms, N)) < 1 / (1 + np.exp(-a * (ab[:, None] - b)))).astype(np.float32)
Y = (rng.random((8, N)) < 1 / (1 + np.exp(-a * (np.linspace(-1, 2.5, 8)[:, None] - b)))).astype(np.float32)
for n in (50, 100):
    o = core.run_cell(A, Y, n, 400, seed=5, pred="ridge")
    th = o["theta"]
    say(f"synthetic N={N} n={n} D=400 T=8 (coverage pooled over models x draws; per-model min in brackets)")
    for m in ["rand_mean", "crossfit_n", "tp_uniform", "tp_shared_a0.2", "tp_adapt_a0.2"]:
        e = o[m] - th
        cw = np.abs(e) <= core.Z90 * np.sqrt(o[m + "_var"]) if hasattr(core, "Z90") else np.abs(e) <= 1.6449 * np.sqrt(o[m + "_var"])
        cb = (e >= o[m + "_bslo"]) & (e <= o[m + "_bshi"]); ce = np.abs(e) <= o[m + "_eb"]
        z = e.mean(0) / (e.std(0) / np.sqrt(len(e)))
        say(f"  {m:16s} bias/MCse per model: max|z|={np.abs(z).max():.1f}  cov wald {cw.mean():.3f} [{cw.mean(0).min():.2f}] boot {cb.mean():.3f} [{cb.mean(0).min():.2f}] EB {ce.mean():.3f} [{ce.mean(0).min():.2f}]")
if len(sys.argv) > 1:
    open(sys.argv[1], "w").write("\n".join(log) + "\n")
