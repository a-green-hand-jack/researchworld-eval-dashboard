"""Design-sensitivity simulation, not additional leaderboard outcomes."""
from pathlib import Path
import argparse
import itertools

import numpy as np
from scipy.stats import norm

from .extract import dump, read
from .splits import token


def wilson(x, n):
    a = x/n
    z = norm.ppf(.975)
    m = (a+z*z/(2*n))/(1+z*z/n)
    h = z*np.sqrt(a*(1-a)/n+z*z/(4*n*n))/(1+z*z/n)
    return [float(m-h), float(m+h)]


def simulate(n_families, scale, cv, rho, effect, n_sim, nboot):
    # Nonnegative, correlated paired family MSE; analytical population sqrt mean
    # targets are scale and scale+effect, on a pp scale. This is a precision
    # worksheet conditional on fits and group independence, not a calibration claim.
    rng = np.random.default_rng(token('precision-design', n_families, scale, cv, rho, effect))
    sigma = np.sqrt(np.log1p(cv*cv))
    a = rng.standard_normal((n_families, n_sim))
    b = rho*a + np.sqrt(1-rho*rho)*rng.standard_normal((n_families, n_sim))
    xa, xb = scale**2 * np.exp(sigma*a-sigma**2/2), (scale+effect)**2 * np.exp(sigma*b-sigma**2/2)
    w = rng.multinomial(n_families, np.full(n_families, 1/n_families), size=nboot)/n_families
    draw = np.sqrt(w@xb)-np.sqrt(w@xa)
    lo,hi = np.quantile(draw, [.025,.975], axis=0)
    p = int((lo>.5).sum())
    cov = int(((lo<=effect)&(hi>=effect)).sum())
    return {'families': n_families, 'scenario_base_pp': scale, 'scenario_family_mse_cv': cv,
            'scenario_log_loss_rho': rho, 'scenario_population_delta_pp': effect,
            'n_sim': n_sim, 'bootstrap_draws': nboot, 'support_margin_fraction': p/n_sim,
            'support_margin_mc_wilson': wilson(p,n_sim), 'percentile_ci_coverage': cov/n_sim,
            'coverage_mc_wilson': wilson(cov,n_sim), 'median_ci_halfwidth_pp': float(np.median((hi-lo)/2))}


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--design', type=Path, default=Path('data/design'))
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    counts = sorted({read(a.design / f'{s}_splits.json')['history_support']['complete_families'] for s in ('mteb','oll')})
    cells = [simulate(n, v, w, rho, effect, 1024, 999) for n,v,w,rho,effect in
             itertools.product(counts, (3,6,10), (.3,.8), (.5,.9), (.5,1.0))]
    dump(a.out, {'representation': 'constructed paired correlated lognormal family-level squared-error scenarios',
                 'conditioning': 'fixed realised number of proxy groups, no shared-history refit variation', 'cells': cells})


if __name__ == '__main__':
    main()
