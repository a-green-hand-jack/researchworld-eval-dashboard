"""Idea-role pilot (review round 4, point 2): the (d3) forecast on synthetic data that violate the Gaussian-FA model.
usage: E1_N=48 python3 e1_fpe_misspec.py FAMILY REPS OUT     FAMILY in gauss|heavy|hetero|nonlin
gauss   : the model itself (control).     heavy : idiosyncratic noise Student-t, 5 df, scaled to the same variance.
hetero  : noise sd multiplied by (0.4 + 0.6*|z_1|*sqrt(pi/2))-style factor with unit mean square (depends on the latent factor).
nonlin  : X = L z + sqrt(psi_nl)*a_j*(z_1^2-1)/sqrt2 + noise; a quadratic term (a_j = +-1) takes 25% of the idiosyncratic variance."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import e1_fpe_check as E

fam, reps, outdir = sys.argv[1], int(sys.argv[2]), sys.argv[3]

def sample(L, psi, n, rng):
    Z = rng.standard_normal((n, L.shape[1])); N = len(psi); e = rng.standard_normal((n, N))
    if fam == 'heavy':
        e = rng.standard_t(5, (n, N)) / np.sqrt(5 / 3)
        return Z @ L.T + np.sqrt(psi) * e
    if fam == 'hetero':
        g = 0.4 + 0.6 * np.abs(Z[:, :1]) * np.sqrt(np.pi / 2)            
        g = g / np.sqrt(0.16 + 0.48 + 0.36 * np.pi / 2)                 # unit mean square: E|z|=sqrt(2/pi), E z^2=1
        return Z @ L.T + np.sqrt(psi) * e * g
    if fam == 'nonlin':
        a = np.where(np.arange(N) % 2 == 0, 1.0, -1.0)
        q = (Z[:, :1] ** 2 - 1) / np.sqrt(2)
        return Z @ L.T + np.sqrt(0.25 * psi) * a * q + np.sqrt(0.75 * psi) * e
    return Z @ L.T + np.sqrt(psi) * e

E.sample = sample
os.makedirs(outdir, exist_ok=True)
rows = []
for kind in ['one', 'block', 'power']:
    for h in [0.3, 0.6, 0.85]:
        for M in [30, 60, 125, 500]:
            for rep in range(reps):
                rng = np.random.default_rng([7, rep, M, int(h * 100), sum(map(ord, kind))])
                rows += E.run_cell(kind, h, M, rep, rng)
    pd.DataFrame(rows).to_parquet(f"{outdir}/{fam}.parquet")
    print(fam, kind, flush=True)
