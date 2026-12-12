"""Finite whole-row kernel, counted score API, and exact grouped references."""
from dataclasses import dataclass
from math import comb
import time

import numpy as np

B = 16
CHUNK = 256  # Interior coalitions per API batch; endpoints scored separately.
D_FLOOR = 1e-8


def bits(d):
    return np.left_shift(np.uint32(1), np.arange(d, dtype=np.uint32))


def design(masks, d):
    return (np.asarray(masks, dtype=np.uint32)[:, None] & bits(d)) != 0


@dataclass
class Spend:
    calls: int = 0
    rows: int = 0
    build_s: float = 0.
    score_s: float = 0.


class ScoreAPI:
    """Estimator-facing callable: frozen classifier output; no tree access."""
    def __init__(self, model, channel):
        self.model = model
        self.channel = channel

    def __call__(self, matrix):
        if self.channel == 'raw':
            return self.model.decision_function(matrix)
        return self.model.predict_proba(matrix)[:, 1]


class Game:
    def __init__(self, score, x, z, groups):
        self.score, self.x, self.z = score, x, z
        self.d = int(max(groups)) + 1
        self.full = (1 << self.d) - 1
        self.group_bits = bits(self.d)[groups]
        self.spend = Spend()

    def _call(self, a):
        start = time.perf_counter()
        s = np.asarray(self.score(a), dtype=np.float64)
        self.spend.score_s += time.perf_counter() - start
        self.spend.calls += 1
        self.spend.rows += len(a)
        if s.shape != (len(a),) or not np.isfinite(s).all():
            raise ValueError('Malformed/nonfinite prediction score')
        return s

    def endpoints(self):
        return self._call(self.z).mean(), self._call(self.x[None, :])[0]

    def interior(self, masks):
        masks = np.asarray(masks, dtype=np.uint32)
        values = np.empty(len(masks))
        for start in range(0, len(masks), CHUNK):
            t = time.perf_counter()
            batch = masks[start:start + CHUNK]
            pick = (batch[:, None, None] & self.group_bits[None, None, :]) != 0
            hybrid = np.where(pick, self.x[None, None, :], self.z[None, :, :])
            flat = hybrid.reshape(-1, self.x.shape[0])
            self.spend.build_s += time.perf_counter() - t
            scores = self._call(flat).reshape(len(batch), len(self.z)).mean(axis=1)
            values[start:start + len(batch)] = scores
        return values


class RequestCache:
    """Deduplicate by coalition within one request, not across separately timed requests."""
    def __init__(self, game):
        self.game = game
        self.values = {}

    def evaluate(self, masks):
        if not self.values:
            self.values[0], self.values[self.game.full] = self.game.endpoints()
        masks = np.asarray(masks, dtype=np.uint32)
        missing = np.array(list(dict.fromkeys(int(m) for m in masks.flat if int(m) not in self.values)), dtype=np.uint32)
        self.values.update(zip(map(int, missing), self.game.interior(missing), strict=True))
        return np.fromiter((self.values[int(m)] for m in masks.flat), dtype=float, count=masks.size).reshape(masks.shape)

    def endpoints(self):
        if not self.values:
            self.evaluate([])
        return self.values[0], self.values[self.game.full]


def exhaustive_values(game):
    out = np.empty(game.full + 1)
    out[0], out[-1] = game.endpoints()
    out[1:-1] = game.interior(np.arange(1, game.full, dtype=np.uint32))
    return out


def exact_from_values(values):
    """Direct paired marginal contributions, no WLS estimator used as reference."""
    n = len(values)
    d = n.bit_length() - 1
    if 1 << d != n:
        raise ValueError('Oracle expects all 2**d coalition values')
    masks = np.arange(n, dtype=np.uint32)
    size = np.bitwise_count(masks)
    coeff = np.array([1 / (d * comb(d - 1, k)) for k in range(d)] + [0.])
    out = []
    for b in bits(d):
        absent = (masks & b) == 0
        m = masks[absent]
        out.append(np.dot(coeff[size[absent]], values[m | b] - values[m]))
    return np.array(out)


class GroupedTrees:
    """Exact leaf-indicator integration with group intersections.

    A leaf's failed rules yield a bit mask of groups each row would violate.
    For (x,z), C = bad(x) forces z, A = bad(z) forces x, A&C makes the leaf
    unreachable; groups absent from A|C are dummies for that leaf.
    """
    def __init__(self, model, model_name, groups, z):
        self.d = int(max(groups)) + 1
        self.z = z
        self.bg_n = len(z)
        paths, weight = [], []
        if model_name == 'rf':
            trees = model.estimators_
            self.offset = 0.
        elif model_name == 'gb':
            if model.estimators_.shape[1] != 1 or model.init != None:  # default constant binary init
                raise ValueError('Grouped raw GB needs default constant binary init')
            trees = model.estimators_[:, 0]
            # Pin default constant init semantics independently of fitted trees.
            p = np.clip(model.init_.class_prior_[1], np.finfo(np.float32).eps, 1 - np.finfo(np.float32).eps)
            self.offset = float(np.log(p / (1 - p)))
        else:
            raise ValueError('Grouped exact only for supported additive scores')
        for estimator in trees:
            tree = estimator.tree_
            queue = [(0, [])]
            while queue:
                node, path = queue.pop()
                left, right = tree.children_left[node], tree.children_right[node]
                if left < 0:
                    if model_name == 'rf':
                        p = tree.value[node, 0, :]
                        val = p[1] / p.sum() / len(trees)
                    else:
                        val = model.learning_rate * tree.value[node, 0, 0]
                    if val != 0:
                        weight.append(val)
                        paths.append(path)
                else:
                    f, t = tree.feature[node], tree.threshold[node]
                    queue.append((right, path + [(f, t, False)]))
                    queue.append((left, path + [(f, t, True)]))
        depth = max(map(len, paths), default=0)
        self.col = np.zeros((len(paths), depth), dtype=np.int32)
        self.thresh = np.zeros_like(self.col, dtype=float)
        self.left = np.zeros_like(self.col, dtype=bool)
        self.group_bit = np.zeros_like(self.col, dtype=np.uint32)
        bs = bits(self.d)
        for j, path in enumerate(paths):
            for k, (f, t, left) in enumerate(path):
                self.col[j, k], self.thresh[j, k], self.left[j, k] = f, t, left
                self.group_bit[j, k] = bs[groups[f]]
        self.weight = np.array(weight)
        self.z_bad = self.bad(z).T
        self.z_empty = self.offset + (self.weight @ (self.z_bad == 0)).mean()
        self.plus, self.minus = np.zeros((2, self.d + 1, self.d + 1))
        for a in range(self.d + 1):
            for c in range(self.d + 1 - a):
                if a:
                    self.plus[a, c] = 1 / ((a + c) * comb(a + c - 1, c))
                if c:
                    self.minus[a, c] = -1 / ((a + c) * comb(a + c - 1, a))

    def bad(self, x):
        x = np.atleast_2d(x).astype(np.float32, copy=False)  # sklearn tree traversal casts this way
        sat = (x[:, self.col] <= self.thresh[None, :, :]) == self.left[None, :, :]
        return np.bitwise_or.reduce(np.where(sat, np.uint32(0), self.group_bit), axis=2)

    def predict(self, x):
        return self.offset + (self.bad(x) == 0) @ self.weight

    def coalition_values(self, x, masks):
        """Independent of coefficient formula; to verify path and score accounting."""
        cbad = self.bad(x)[0]
        out = []
        for m in masks:
            pass_x = (cbad & m) == 0
            pass_z = (self.z_bad & (m ^ ((1 << self.d) - 1))) == 0
            out.append(self.offset + (self.weight @ (pass_x[:, None] & pass_z)).mean())
        return np.array(out)

    def explain(self, x):
        cbad = self.bad(x)[0]
        leaf, bg = np.nonzero((cbad[:, None] & self.z_bad) == 0)
        a_mask, c_mask = self.z_bad[leaf, bg], cbad[leaf]
        a, c = np.bitwise_count(a_mask), np.bitwise_count(c_mask)
        part = self.weight[leaf] / self.bg_n
        pos, neg = self.plus[a, c] * part, self.minus[a, c] * part
        phi = np.array([pos[(a_mask & b) != 0].sum() + neg[(c_mask & b) != 0].sum() for b in bits(self.d)])
        return phi, self.z_empty, self.offset + self.weight[cbad == 0].sum()


def display(phi):
    """Sorted by raw group index for identity; codes 3*j + (sign + 1)."""
    if phi is None or not np.isfinite(phi).all():
        return None
    selected = np.argsort(-np.abs(phi), kind='stable')[:3]
    return tuple(sorted((3 * selected + (np.sign(phi[selected]) + 1).astype(int)).tolist()))


def oracle_diagnostics(phi):
    mag = np.sort(np.abs(phi))[::-1]
    norm = max(float(mag.sum()), D_FLOOR)
    gap = float(mag[2] - mag[3])
    near_zero = bool(mag[2] <= .01 * norm)
    return {'norm': norm, 'oracle_gap': gap, 'relative_gap': gap / norm,
            'exact_tie': gap == 0, 'tol_tie': gap <= 1e-10 * norm,
            'zero_selected': bool(mag[2] == 0), 'near_zero_selected': near_zero,
            'separated': gap > .01 * norm and not near_zero,
            'gap_stratum': 'le_01' if gap <= .01 * norm else 'le_05' if gap <= .05 * norm else 'gt_05'}


def fidelity(phi, oracle):
    truth, label = display(oracle), display(phi)
    if label is None:
        return {'valid': False, 'wrong': False, 'label': None, 'overlap': None, 'regret': None,
                'relative_linf': None, 'relative_l2': None, 'linf': None, 'linf_sufficient': False}
    absolute = np.abs(phi - oracle)
    oracle_info = oracle_diagnostics(oracle)
    norm = oracle_info['norm']
    oracle_value = sum(abs(oracle[i // 3]) for i in truth)
    display_value = sum((i % 3 - 1) * oracle[i // 3] for i in label)
    return {'valid': True, 'wrong': label != truth, 'label': '.'.join(map(str, label)),
            'overlap': len(set(truth) & set(label)), 'regret': max(0., float(oracle_value - display_value)) / norm,
            'relative_linf': float(absolute.max() / norm), 'relative_l2': float(np.linalg.norm(absolute) / norm),
            'linf': float(absolute.max()), 'linf_sufficient': bool(absolute.max() < oracle_info['oracle_gap'] / 2)}
