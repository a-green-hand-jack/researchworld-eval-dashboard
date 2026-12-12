"""C5a diagnostics (definitions fixed in design.md amendment 3): extrapolation-CV and in-distribution CV scores of a linear-in-features
model class, from one experiment's data (Phi, y, exposure x). Corner disagreement is computed in the analysis from the per-replicate estimates."""
import numpy as np

def _val_mse(Phi, y, tr, va):
    A = Phi[tr]; b = np.linalg.lstsq(A, y[tr], rcond=None)[0]
    return float(np.mean((y[va] - Phi[va] @ b) ** 2))

def cv_scores(Phi, y, x, rng, frac=0.2, folds=5):
    """extrapolation CV: rank units by x (random tie-breaking); train on the lower 80%, validate on the top 20%, mirrored; score = mean of the two
    validation MSEs.  In-distribution CV: random `folds`-fold MSE."""
    n = len(y); order = np.lexsort((rng.random(n), x)); k = int(round(frac * n))
    try:
        ex = 0.5 * (_val_mse(Phi, y, order[:-k], order[-k:]) + _val_mse(Phi, y, order[k:], order[:k]))
        perm = rng.permutation(n); parts = np.array_split(perm, folds)
        ind = float(np.mean([_val_mse(Phi, y, np.concatenate([parts[j] for j in range(folds) if j != i]), parts[i]) for i in range(folds)]))
    except np.linalg.LinAlgError:
        return np.nan, np.nan
    return ex, ind
