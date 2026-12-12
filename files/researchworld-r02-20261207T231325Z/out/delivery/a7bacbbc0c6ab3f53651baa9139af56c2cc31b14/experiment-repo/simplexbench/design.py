"""Versioned cell roster and isolated stochastic namespaces."""
import hashlib
import itertools
import math
import re

import numpy as np

IDEA_REVISION = 'cb3ea8957aecc039285f11f8551ff4d0df935cda'
ALPHA = 0.10
N_FIT = N_TEST_GROUP = 1000
N_DIRECT = 2000
N_X = 128
PROBES_I = PROBES_B_MIN = 512
CHOICE_FAR = 'D10-P03-N1599-FAR'
CHOICE_OVERLAP = 'D10-P03-N1599-OVERLAP'
COVER = 'D10-P03-N399-FAR'
BLIND = 'D10-P03-N099-FAR'
NEAR = 'D10-P03-N1599-NEAR'
OVERLAP_SMALL = 'D10-P03-N399-OVERLAP'
CHOICE = (CHOICE_FAR, CHOICE_OVERLAP)
DIRECT = (COVER, BLIND, *CHOICE)
CIFAR_NUMBERS = (99, 399, 1599, 2499)
SYNTHETIC = tuple(sorted(
    [f'D{d}-P{p:02d}-N{n:03d}-{g}' for d, p, n, g in itertools.product(
        (3, 10), (3, 20), (99, 399, 1599), ('FAR', 'NEAR'))]
    + ['D3-P00-N399-INT', 'D10-P00-N399-INT', OVERLAP_SMALL, CHOICE_OVERLAP]
))
CIFAR = tuple(f'CIFAR10H-N{n:03d}' for n in CIFAR_NUMBERS)
METHODS = ('L1-P', 'H-P', 'HX-P', 'MX-P', 'HX-X', 'HX-F', 'H-S', 'HX-S', 'HX-B', 'HX-F2')
BITS = {m: 1 << i for i, m in enumerate(METHODS)}
PROBE_PAIRS = (('HX-B', 'HX-P'), ('HX-S', 'HX-P'), ('HX-S', 'HX-F'), ('HX-F2', 'HX-F'))
PILOT_BLOCKS = tuple(range(12))
PILOT_RESOLUTION = (BLIND, COVER, *CHOICE)
PILOT_REAL_NUMBERS = (99, 399, 699)
PHASES = {'pilot': 'PILOT', 'confirm': 'EVAL', 'fixture': 'FIXTURE', 'pilot2': 'PILOT2'}
SEED_SCHEME = 'simplex-bench/v1/pinned-PCG64'


def methods(cell):
    return tuple(m for m in METHODS if not (m == 'HX-B' and cell.startswith('CIFAR'))
                 and not (m == 'HX-F2' and cell not in CHOICE))


def decode(cell):
    d, pi, budget, geom = re.fullmatch(r'D(\d+)-P(\d+)-N(\d+)-([A-Z]+)', cell).groups()
    return int(d), int(pi) / 100, int(budget), geom


def block_id(phase, b):
    return f'SYN-{PHASES[phase]}-{b:03d}'


def seed(phase, cell, b, stream):
    key = '/'.join((SEED_SCHEME, cell, block_id(phase, b), stream))
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:16], 'little')


def rng(phase, cell, b, stream):
    return np.random.Generator(np.random.PCG64(seed(phase, cell, b, stream)))


def probe_n(k, d, factor=1):
    return factor * (PROBES_I if k == d else math.ceil(PROBES_B_MIN / (d - 1)))


def bit(mask, method):
    return (mask & BITS[method]) != 0


def real_splits():
    perm = np.random.default_rng(20261027).permutation(10_000)
    pilot, fit, score, cal, test = np.split(perm, (1500, 4000, 5000, 7500))
    # Do not call a row part of the final test when simulating the development path.
    return {'pilot': dict(zip(('fit', 'score', 'cal', 'test'), np.split(pilot, (400, 600, 1300)))),
            'confirm': {'fit': fit, 'score': score, 'cal': cal, 'test': test}}
