"""Score-blind outer and inner split assignments; deterministic train deletions."""
from collections import defaultdict
import hashlib

import numpy as np

SEED = 18497241


def rng_for(*keys):
    token = '|'.join(map(str, (SEED,)+keys)).encode()
    return np.random.default_rng(int.from_bytes(hashlib.sha256(token).digest()[:8], 'big'))


def group_folds(groups, n_folds, *seed):
    groups = np.asarray(groups)
    index = defaultdict(list)
    for i,g in enumerate(groups):
        index[g].append(i)
    if len(index) < n_folds:
        raise ValueError('Not enough groups for split')
    rs = rng_for('group-folds', *seed)
    permutation = rs.permutation(sorted(index))
    order = sorted(permutation, key=lambda g: -len(index[g]))
    loads = np.zeros(n_folds, dtype=int)
    assignment = np.empty(len(groups), dtype=np.int8)
    for g in order:
        fold = int(np.argmin(loads))
        assignment[index[g]] = fold
        loads[fold] += len(index[g])
    return assignment


def familiar_folds(groups, n_folds, *seed):
    groups = np.asarray(groups)
    assignment = np.empty(len(groups), dtype=np.int8)
    i = 0
    for g in np.unique(groups):
        ix = rng_for('familiar-folds', *seed, g).permutation(np.flatnonzero(groups == g))
        assignment[ix] = (np.arange(len(ix))+i) % n_folds
        i += len(ix)
    return assignment


def thinning(x, mode, target_blocks, random):
    """Independent nested deletions or a blocked visibility stress (training only)."""
    if mode == 'natural':
        return x.copy(), 0
    present = np.isfinite(x)
    u = np.where(present, random.random(x.shape), np.inf)
    if mode == 'block65':
        # Thirty percent of rows retain all their visible task blocks; each other row
        # keeps only one of two prespecified block halves, with equal probability.
        half = np.isin(target_blocks, ['classification','retrieval'])
        all_blocks = random.random(len(x)) < .3
        side = random.random(len(x)) < .5
        retain = present & (all_blocks[:, None] | (side[:, None] == half[None, :]))
    else:
        keep = {'iid65': .65, 'iid35': .35}[mode]
        retain = u < keep
    empty = np.flatnonzero(~retain.any(axis=0))
    retain[np.argmin(u[:, empty], axis=0), empty] = True
    return np.where(retain, x, np.nan), len(empty)
