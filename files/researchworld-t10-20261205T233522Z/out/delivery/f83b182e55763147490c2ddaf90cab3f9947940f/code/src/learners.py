"""Low-capacity learners of E[Y|Z] and cross-fitting.  A learner is fit(Ztr, ytr, knots) -> predict(Z).
Z is a 2-D array whose first column is f; other columns are X.  `knots` are f-quantiles computed by the caller
from all n+N rows' f (no labels used)."""
import os
import numpy as np
from sklearn.isotonic import IsotonicRegression


def _basis_spline(f, knots, deg):
    cols = [np.ones_like(f)] + [f**p for p in range(1, deg + 1)] + [np.maximum(f - k, 0.0) ** deg for k in knots]
    return np.column_stack(cols)


class LinearBasis:
    """OLS on a fixed basis; ridge 1e-8 for stability.  coefficients can be averaged across folds."""

    def __init__(self, kind, nknots=3, deg=3):
        self.kind, self.nknots, self.deg = kind, nknots, deg

    def prepare(self, Zall):
        f = Zall[:, 0]
        # RC2: nonlinear bases clip f to its [0.5%, 99.5%] quantiles (label-free, from all n+N rows) so that cubic tails
        # cannot extrapolate wildly; `affine` is left unclipped.
        self.lo, self.hi = (-np.inf, np.inf) if self.kind == "affine" else tuple(np.quantile(f, [0.005, 0.995]))
        f = np.clip(f, self.lo, self.hi)
        self.mu, self.sd = f.mean(), f.std() + 1e-12
        qs = np.linspace(0, 1, self.nknots + 2)[1:-1]
        self.knots = (np.quantile(f, qs) - self.mu) / self.sd if self.kind in ("spline", "add") else []
        self.xcols = [j for j in range(1, Zall.shape[1]) if Zall[:, j].std() > 0] if self.kind == "add" else []
        self.xmu = Zall[:, self.xcols].mean(0) if self.xcols else None
        self.xsd = Zall[:, self.xcols].std(0) if self.xcols else None
        return self

    def B(self, Z):
        f = (np.clip(Z[:, 0], self.lo, self.hi) - self.mu) / self.sd
        if self.kind == "affine":
            M = _basis_spline(f, [], 1)
        elif self.kind == "quad":
            M = _basis_spline(f, [], 2)
        else:
            M = _basis_spline(f, self.knots, self.deg)
        if self.xcols:
            M = np.column_stack([M, (Z[:, self.xcols] - self.xmu) / self.xsd])
        return M

    def fit(self, Z, y):
        B = self.B(Z)
        A = B.T @ B + 1e-8 * np.eye(B.shape[1])
        try:
            self.coef = np.linalg.solve(A, B.T @ y)
        except np.linalg.LinAlgError:
            # RC5: exact singularity of the ridge-stabilised normal equations (seen once in the E4 grid run; the run aborted).
            # Minimum-norm least squares instead; only reps that would otherwise abort are affected. Logged per occurrence.
            self.coef = np.linalg.lstsq(A, B.T @ y, rcond=None)[0]
            with open(os.environ.get("FALLBACK_LOG", "/tmp/linalg_fallback.log"), "a") as fh:
                fh.write(f"{self.kind} B={B.shape} cond={np.linalg.cond(A):.3g} ny={len(y)}\n")
        return self.coef


def crossfit_linear(learner, Zl, yl, Zu, K, rng, Zall):
    """Cross-fitted OLS-basis learner: returns oof predictions on labeled rows, and prediction of the
    fold-averaged coefficient vector on unlabeled rows (linear => equals the average of fold models)."""
    learner.prepare(Zall)
    n = len(yl)
    perm = rng.permutation(n)
    folds = np.array_split(perm, K)
    oof = np.empty(n)
    coefs = []
    for te in folds:
        tr = np.setdiff1d(perm, te, assume_unique=True)
        c = learner.fit(Zl[tr], yl[tr])
        coefs.append(c)
        oof[te] = learner.B(Zl[te]) @ c
    return oof, learner.B(Zu) @ np.mean(coefs, axis=0), np.mean(coefs, axis=0)


def crossfit_generic(make, Zl, yl, Zu, K, rng):
    """Generic learner (isotonic, gradient boosting): make() -> object with fit(Z,y), predict(Z).
    Unlabeled prediction = average of the K fold models."""
    n = len(yl)
    perm = rng.permutation(n)
    folds = np.array_split(perm, K)
    oof = np.empty(n)
    pu = np.zeros(len(Zu))
    for te in folds:
        tr = np.setdiff1d(perm, te, assume_unique=True)
        m = make().fit(Zl[tr], yl[tr])
        oof[te] = m.predict(Zl[te])
        pu += m.predict(Zu) / K
    return oof, pu


class Iso:
    def fit(self, Z, y):
        self.m = IsotonicRegression(out_of_bounds="clip").fit(Z[:, 0], y)
        return self

    def predict(self, Z):
        return self.m.predict(Z[:, 0])
