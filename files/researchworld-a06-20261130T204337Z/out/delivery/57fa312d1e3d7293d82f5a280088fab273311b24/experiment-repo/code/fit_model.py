"""Latent-difficulty model fitted to the confirmation matrix, for the device calibration (C0) on a synthetic matrix
that looks like the real one.   usage: fit_model.py MATRIX.npz OUT.npz

Model (synth.py): Y_ik ~ Bernoulli(sigmoid(a_k + b_k z_i + w eta_ik)).  z_i = standardised logit of the item's mean accuracy over
the configurations (circular: the same matrix defines z; stated in the paper), a_k, b_k from a logistic fit per configuration,
then the slopes are scaled by one factor so that the mean correlation between configurations equals the real one (z is a noisy
proxy of the latent difficulty, which attenuates the fitted slopes) and the intercepts are re-solved so that every configuration
keeps its real accuracy.  Prints the real-vs-synthetic comparison of statistics that were not fitted (idiosyncratic noise scale
s, spread of accuracies, share of items solved by no config, item-level SD) (spread of accuracies, mean correlation between configurations, share of items solved by no / every config)."""
import sys, numpy as np
sys.path.insert(0, "/hutian/repo/code")
from replay import noise_scale
from synth import Model, fit_from_matrix
from data import load_split


def stats(Y):
    acc = Y.mean(0)
    C = np.corrcoef(Y.T.astype(float))
    off = C[np.triu_indices_from(C, 1)]
    im = Y.mean(1)
    return dict(acc_mean=acc.mean(), acc_sd=acc.std(ddof=1), s=noise_scale(Y), corr_mean=off.mean(), corr_sd=off.std(),
                none=float((im == 0).mean()), every=float((im == 1).mean()), item_sd=im.std())


def solve_a(model, target, iters=40):
    a = model.a.copy()
    for k in range(model.K):
        lo, hi = -10.0, 10.0
        for _ in range(iters):
            mid = 0.5 * (lo + hi)
            t = Model(np.array([mid]), model.b[k], model.w, model.z_support).theta()[0]
            lo, hi = (mid, hi) if t < target[k] else (lo, mid)
        a[k] = 0.5 * (lo + hi)
    return a


if __name__ == "__main__":
    Y, cols = load_split(sys.argv[1], "confirm")
    base = fit_from_matrix(Y)
    sup = base.z_support[:2 * len(Y)]
    acc = Y.mean(0)
    real = stats(Y)
    rng = np.random.default_rng(0)

    def build(lam):
        m = Model(base.a, base.b * lam, 0.0, sup)
        return Model(solve_a(m, acc), base.b * lam, 0.0, sup)

    # the item difficulty z is a noisy proxy of the latent difficulty, so b is attenuated: scale it (lam) to match the real
    # mean correlation between configurations; the idiosyncratic noise scale s is then compared, not fitted
    lo, hi = 0.7, 3.0
    for _ in range(9):
        lam = 0.5 * (lo + hi)
        c = np.mean([stats(build(lam).draw(len(Y), rng))["corr_mean"] for _ in range(2)])
        print(f"lam={lam:.3f}: corr_mean {c:.4f} (real {real['corr_mean']:.4f})", flush=True)
        lo, hi = (lam, hi) if c < real["corr_mean"] else (lo, lam)
    lam = 0.5 * (lo + hi)
    m = build(lam)
    np.savez(sys.argv[2], a=m.a, b=m.b, w=0.0, z_support=m.z_support, lam=lam)
    syn = stats(m.draw(len(Y), rng))
    print("chosen lam", lam)
    for k in real:
        print(f"{k:10s} real {real[k]:.4f}  synthetic {syn[k]:.4f}")
