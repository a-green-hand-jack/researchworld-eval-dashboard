"""Interaction content kappa(x) of the explained game, one value per instance.

kappa(x) = sqrt(RSS / TSS): the relative residual of the best additive fit to the value function
v(S) = mean_j f(x_S, b_j) over a sample of coalitions, fitted by least squares as c + sum_{i in S} beta_i.
It is 0 when the game is additive (LR in log-odds) and grows with the interactions the model carries.
The sample is N_COAL coalitions drawn uniformly over the 2^d subsets (the empty and the full coalition
included), seeded per instance, so it depends on neither the explainer nor its runs.
"""
import numpy as np

N_COAL = 1024
KAPPA_SEED = 7919  # fixed stream for the coalition sample; the instance index is appended


def kappa(f, x, bg, inst_index, n_coal=N_COAL):
    d = len(x)
    rng = np.random.default_rng([KAPPA_SEED, int(inst_index)])
    Z = rng.random((n_coal, d)) < 0.5
    Z[0], Z[1] = False, True
    rows = np.where(Z[:, None, :], x[None, None, :], bg[None, :, :])
    v = f(rows.reshape(-1, d)).reshape(n_coal, -1).mean(axis=1)
    X = np.column_stack([np.ones(n_coal), Z.astype(float)])
    beta = np.linalg.lstsq(X, v, rcond=None)[0]
    rss = np.sum((v - X @ beta) ** 2)
    tss = np.sum((v - v.mean()) ** 2)
    return float(np.sqrt(rss / tss)) if tss > 0 else 0.0
