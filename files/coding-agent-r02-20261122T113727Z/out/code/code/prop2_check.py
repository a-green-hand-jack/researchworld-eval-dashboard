"""E8: numerical validation of Prop. 2 (Aitchison-measure Jacobian): lambda_u = sqrt(D) prod(y_j) dA, u=(y_1..y_{D-1}).
(a) Lebesgue fraction of Aitchison balls from (i) importance sampling on the simplex and (ii) integration in ilr coordinates.
(b) Aitchison volume of a Euclidean ball: finite iff the ball does not touch the boundary (IS estimate vs M)."""
import sys, numpy as np, pandas as pd
from scipy.special import gammaln
from cpcomp import *
from run_synth import leb_proposals, leb_fraction
rng = np.random.default_rng(20261125)
rows = []
# (0) finite-difference check of the Jacobian |det d z / d u| = 1/(sqrt(D) prod y)
for D in (3, 4, 5, 8):
    V = ilr_basis(D); errs = []
    for _ in range(50):
        y = rng.dirichlet(np.ones(D) * 2); u = y[:-1]
        def zf(u):
            yy = np.append(u, 1 - u.sum()); return ilr(yy[None], V)[0]
        J = np.stack([(zf(u + 1e-6 * e) - zf(u - 1e-6 * e)) / 2e-6 for e in np.eye(D - 1)], 1)
        errs.append(abs(abs(np.linalg.det(J)) * np.sqrt(D) * y.prod() - 1))
    rows.append(dict(part='jacobian', D=D, r=np.nan, stat='max_abs_err', value=max(errs)))
# (a)
for D in (3, 4, 5):
    V = ilr_basis(D)
    for r in (0.3, 0.6, 1.0, 1.5):
        rel = []
        for _ in range(40):
            c = rng.dirichlet(np.ones(D) * 3); cz = ilr(c[None], V)[0]
            # (ii): lambda(C)/lambda(simplex) = (D-1)! * sqrt(D) * int_ball prod softmax(V(cz+z)) dz ; MC with uniform points in the ball
            m = 100000
            g = rng.normal(size=(m, D - 1)); g /= np.linalg.norm(g, axis=1, keepdims=True)
            z = g * (r * rng.uniform(size=(m, 1)) ** (1.0 / (D - 1)))
            vol = np.exp((D - 1) / 2 * np.log(np.pi) - gammaln((D - 1) / 2 + 1) + (D - 1) * np.log(r))
            f2 = np.exp(gammaln(D)) * np.sqrt(D) * vol * softmax((cz + z) @ V.T).prod(1).mean()
            props = leb_proposals(c[None], rng, M=35000)
            f1 = leb_fraction('ait', 0.0, c[None], np.array([r]), props)[0]
            rel.append(abs(f1 - f2) / f2 if f1 == f1 else np.nan)
        rows.append(dict(part='leb_ait_ball', D=D, r=r, stat='median_rel_err', value=np.nanmedian(rel)))
# (b) Aitchison volume of Euclidean balls: interior centre vs boundary-touching centre
D = 3
for label, c, rad in (('interior', np.array([1 / 3, 1 / 3, 1 / 3]), 0.1), ('touches_edge', np.array([0.5, 0.5, 0.0]) * 0.99 + 0.0033, 0.1), ('touches_vertex', np.array([0.98, 0.01, 0.01]), 0.1)):
    for M in (10**4, 10**5, 10**6):
        est = []
        for _ in range(10):
            props = leb_proposals(c[None], rng, M=M // 10)
            ys, lmix = props
            inside = dist('euc', c[None, None, :], ys) <= rad
            w = np.where(inside[0], np.exp(-lmix[0]) / (np.sqrt(D) * ys[0].prod(1)), 0).sum() / ys.shape[1]
            est.append(w)
        rows.append(dict(part='aitvol_euc_ball_' + label, D=D, r=M, stat='mean_IS_estimate', value=np.mean(est)))
pd.DataFrame(rows).to_csv(sys.argv[1], index=False)
