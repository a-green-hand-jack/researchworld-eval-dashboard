"""H3' (Brief rev. 5): design-level prediction of the strict / relaxed Hajek estimator under Bernoulli(p), computed from the degree sequence and the
potential outcomes alone (no estimator is run, nothing is fitted).
  N_e^1(kappa) = sum_i P(i in the 'full' exposure), N_e^0(kappa) likewise for 'none'   (kappa = 0: n E_i[p^(d_i+1)], n E_i[(1-p)^(d_i+1)])
  P_def(kappa) = (1 - exp(-N_e^1)) (1 - exp(-N_e^0))   Poisson approximation of 'at least one exposed unit in each arm'
  V_brief      = s1^2 / N_e^1 + s0^2 / N_e^0           s_a^2 = variance over units of y_i(a) (frozen noise included); the Brief's formula
  V_pois       = sum_a (1/n^2) sum_{i: pi_i^a >= PI_MIN} (1 - pi_i^a) (y_i(a) - mu_a)^2 / pi_i^a   Horvitz-Thompson linearisation of the
                 Hajek ratio with independent unit inclusions (secondary; reflects the degree-dependent weights).  Units that a cell of R = 900
                 replicates essentially never sees (pi < PI_MIN = 1/900) are left out, because their 1/pi weights make the untrimmed
                 expectation diverge on heavy-tailed degree distributions; `Mrare` is the expected number of such units selected per replicate."""
from __future__ import annotations
import numpy as np
from . import estimators as E

KAPPAS = (0.0, 0.10, 0.25, 0.40)
PI_MIN = 1.0 / 900


def stats(deg, p, om, kappas=KAPPAS):
    n = len(deg)
    y1 = om.mu(np.ones(n)) + om.eps
    y0 = om.mu(np.zeros(n)) + om.eps
    out = dict(s1sq=float(y1.var(ddof=1)), s0sq=float(y0.var(ddof=1)), p_design=float(p))
    for kp in kappas:
        pi1, pi0 = E.exact_bernoulli_probs(deg, p, kp)
        N1, N0 = float(pi1.sum()), float(pi0.sum())
        t = f"k{int(round(kp * 100))}"
        out[f"Ne1_{t}"], out[f"Ne0_{t}"] = N1, N0
        out[f"Pdef_{t}"] = (1 - np.exp(-N1)) * (1 - np.exp(-N0))
        out[f"Vbrief_{t}"] = out["s1sq"] / max(N1, 1e-12) + out["s0sq"] / max(N0, 1e-12)
        k1, k0 = pi1 >= PI_MIN, pi0 >= PI_MIN
        v1 = np.sum((1 - pi1[k1]) * (y1[k1] - y1.mean()) ** 2 / pi1[k1]) / n ** 2
        v0 = np.sum((1 - pi0[k0]) * (y0[k0] - y0.mean()) ** 2 / pi0[k0]) / n ** 2
        out[f"Vpois_{t}"] = float(v1 + v0)
        out[f"Mrare_{t}"] = float(pi1[~k1].sum() + pi0[~k0].sum())
    return out
