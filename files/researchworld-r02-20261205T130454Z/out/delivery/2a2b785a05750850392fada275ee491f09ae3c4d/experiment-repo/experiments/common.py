"""Shared constants, item-population confidence, and deterministic I/O."""
import csv
import gzip
import io
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.stats import beta, binom

DELTAS = np.array([.005, .01, .025, .05])
ETA = .05
NOMINAL = .90
E = ETA / (2 * len(DELTAS))
TOL = 2e-14
N_FIXED = 500
N_FITS = 256
N_CAL = N_AUDIT = 2000
N_REF = 65536
GROUPS = ('all', 's0', 's1', 'face', 'off_face')
CAL_DEPTHS = (20, 100, 400)
AUDIT_DEPTHS = (20, 100, 1600)
REF_DEPTHS = tuple(sorted(set(CAL_DEPTHS + AUDIT_DEPTHS)))
FIX_DEPTHS = (20, 50, 100, 200, 400, 800, 1600)
FIX_CASES = {'strong': .15, 'weak': .30, 'boundary': .35, 'interior': .50}


def rng(namespace, *key):
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence([20261205, namespace, *key])))


def lower(k, n, e):
    k, n = np.asarray(k), np.asarray(n)
    return np.where(k == 0, 0., beta.ppf(e, k, n - k + 1))


def cp(k, n, eta=ETA):
    # Beta symmetry avoids cancellation in the significance level passed to ppf.
    return lower(k, n, eta / 2), 1 - lower(np.asarray(n)-k, n, eta / 2)


@lru_cache(maxsize=128)
def population_table(n):
    return lower(np.arange(n+1), n, E)


def flags_to_interval(inside, outside, n):
    if not n:
        return 0., 1., False
    tab = population_table(n) if n in (2000, 32000, 160000) else None
    a = lower(inside, n, E) if tab is None else tab[inside]
    b = lower(outside, n, E) if tab is None else tab[outside]
    lo = float(max(0., ((a-DELTAS)/(1-DELTAS)).max()))
    hi = float(min(1., ((1-b)/(1-DELTAS)).min()))
    failed = lo > hi
    return (0., 1., True) if failed else (lo, hi, False)


def decision(lo, hi):
    return 'under' if hi < NOMINAL else 'above' if lo > NOMINAL else 'unresolved'


def audit_row(lo, hi, failed=False, inside=None, outside=None):
    row = dict(lo=float(lo), hi=float(hi), call=decision(lo, hi), failed=int(failed))
    for i in range(len(DELTAS)):
        row[f'in{i}'] = '' if inside is None else int(inside[i])
        row[f'out{i}'] = '' if outside is None else int(outside[i])
    return row


def flag_row(inside, outside, n):
    return audit_row(*flags_to_interval(inside, outside, n), inside, outside)


def binomial_row(k, n):
    return audit_row(*(cp(k, n) if n else (0., 1.)))


def binary_flags(m, lo, hi):
    """Boolean tables [delta, count]. K=2 box is one CP interval + complement."""
    z = np.arange(m+1)
    holds, fails = [], []
    if lo > 0:
        holds.append(binom.sf(z-1, m, lo))
        fails.append(binom.cdf(z, m, lo))
    if hi < 1:
        holds.append(binom.cdf(z, m, hi))
        fails.append(binom.sf(z-1, m, hi))
    if not holds:
        full = np.ones((len(DELTAS), m+1), dtype=bool)
        return (full, ~full), (full, ~full)
    pin, pout = np.max(holds, axis=0), np.min(fails, axis=0)
    d = DELTAS[:, None]
    # Tail inversion for closed CP interval (strict rejection for disjointness).
    return (pin <= d, pout*len(holds) <= d), (pin <= d/2, pout < d/2)


def write_csv(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    iterator = iter(rows)
    header = next(iterator)
    tmp = path.with_name(path.name + '.tmp')
    def emit(iofile):
        writer = csv.DictWriter(iofile, list(header), lineterminator='\n')
        writer.writeheader()
        writer.writerow(header)
        writer.writerows(iterator)
    if str(path).endswith('.gz'):
        with tmp.open('wb') as raw, gzip.GzipFile(filename='', fileobj=raw, mtime=0, mode='wb') as gz:
            with io.TextIOWrapper(gz, encoding='utf-8', newline='') as txt:
                emit(txt)
    else:
        with tmp.open('w', encoding='utf-8', newline='') as txt:
            emit(txt)
    tmp.replace(path)


def read_csv(path):
    path = Path(path)
    opener = gzip.open if path.suffix == '.gz' else open
    with opener(path, 'rt', newline='', encoding='utf-8') as f:
        yield from csv.DictReader(f)
