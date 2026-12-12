"""Shared deterministic split-conformal machinery. Context axis order: tight-in, tight-face,
 diffuse-in, diffuse-face (for the factorial). A rank fallback is not score saturation."""
from fractions import Fraction
from pathlib import Path
import json
import numpy as np

ROOT_SEED = 94107312
LEVELS = (80, 90, 95)
POLICIES = ('pooled', 'group')


def rng(*key):
    return np.random.default_rng(np.random.SeedSequence(ROOT_SEED, spawn_key=tuple(map(int, key))))


def rank(n, level):
    q = Fraction(str(level)) / 100
    return ((n + 1) * q.numerator + q.denominator - 1) // q.denominator


def cutoff(scores, level):
    n = len(scores)
    k = rank(n, level)
    return (np.inf, True) if k > n else (np.partition(scores, k - 1, axis=0)[k - 1], False)


def weights(p):
    return np.repeat([1-p, p], 2) / 2


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(obj, indent=2, allow_nan=False)+'\n')
    tmp.replace(path)


def jsonl(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix+'.tmp')
    with tmp.open('w') as f:
        for row in rows:
            f.write(json.dumps(row, allow_nan=False)+'\n')
    tmp.replace(path)
