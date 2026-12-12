"""Frozen study design and pseudorandom stream contract."""
from dataclasses import dataclass

import numpy as np

ROOT = 64928313
SIGMA = 1.0
CURVATURE = 4.0
KNOT = 0.73
PILOT = 200
MIN_PRIMARY = 1000
MAX_PRIMARY = 5000
N_BOOT = 2000
N_BINS = 40
SENSITIVITY = (0., .125, .25, .5, 1., 2., 4., 8., 16., 32.)
DESIGNS = ('node', 'aligned', 'shuffled')
METHODS = ('dim', 'affine', 'quadratic', 'boost', 'ht', 'hajek', 'snipe1', 'snipe3',
           'map_oracle', 'slope_oracle')
CORE = ('affine', 'quadratic', 'cubic')
STRESS = ('wrong_map', 'heterogeneous')
# A distinct stream family for each phase. Substreams: graph, partition, assignment,
# test assignment, offset, summary bootstrap. Coin streams shared for aligned/shuffled.
PHASE = {'pilot': 85792, 'primary': 920761, 'smoke': 222100, 'bootstrap': 310517}


@dataclass(frozen=True)
class Spec:
    name: str
    idx: int
    family: str
    n: int
    d: int
    locality: float
    graph_rep: int
    full: bool
    stress: bool


def panel():
    out = []
    for n, d, loc in ((2048, 16, .8), (2048, 64, .8), (4096, 16, .8),
                      (4096, 64, .8), (4096, 64, .3)):
        for g in range(1, 4):
            name = f'sbm_n{n}_d{d}_{"hi" if loc == .8 else "lo"}_g{g}'
            out.append(Spec(name, len(out)+1, 'sbm', n, d, loc, g, n == 4096 and d == 64, False))
    for g in range(1, 4):
        out.append(Spec(f'ba_g{g}', len(out)+1, 'ba', 4096, 16, np.nan, g, True, True))
    out.append(Spec('snap', 19, 'snap', 4039, 0, np.nan, 1, True, True))
    out.append(Spec('linked', 20, 'linked', 4096, 0, np.nan, 1, False, False))
    return out


def rng(*key):
    return np.random.default_rng(np.random.SeedSequence([ROOT, *key]))


def responses(spec, extra=()):
    if spec.family == 'linked':
        return ('bump_minus', 'bump_plus')
    return CORE + (('flat',) if spec.full else ()) + (STRESS if spec.stress else ()) + tuple(extra)


def m_bound(response):
    return float(response.split('_m')[1]) if response.startswith('quadratic_m') else CURVATURE


def methods_for(spec, response):
    if spec.family == 'linked' or response.startswith('quadratic_m'):
        return ('affine',)
    base = ('dim', 'affine', 'ht', 'hajek', 'snipe1', 'snipe3')
    return base + (('quadratic', 'boost') if spec.full else ()) + {
        'wrong_map': ('map_oracle',), 'heterogeneous': ('slope_oracle',),
    }.get(response, ())


def factual_for(spec, response):
    return spec.stress and response in ('cubic', 'wrong_map')


def truth(response):
    if response.startswith('bump_'):
        return (1 if response == 'bump_plus' else -1) * CURVATURE * (1-KNOT)**2
    return 1.


def ht_reference_status(spec, response):
    """Applicability of the exact total HT risk for (c1,c0)=(1,0)."""
    if 'ht' not in methods_for(spec, response):
        return 'ht_not_run'
    if response in CORE + ('flat', 'heterogeneous'):
        return 'eligible'
    if response == 'wrong_map':
        return 'one_hop_not_sufficient'
    return 'unsupported_response'


def truth_function(response, z, q, q_blend, score):
    a = 2*z.astype(float)-1.
    x = q-1.
    intercept = z.astype(float)
    if response == 'flat':
        return intercept
    if response.startswith('bump_'):
        return a * np.maximum(q-KNOT, 0.)**2 * (CURVATURE / 2) * (1 if response == 'bump_plus' else -1)
    if response == 'wrong_map':
        return intercept + a * (q_blend-1.)
    if response == 'heterogeneous':
        return intercept + a * (1. + 1.5*score) * x
    curve = 0.
    if response.startswith('quadratic'):
        curve = (m_bound(response)/2.) * x**2
    elif response == 'cubic':
        curve = (CURVATURE/6.) * x**3
    return intercept + a * (x + curve)
