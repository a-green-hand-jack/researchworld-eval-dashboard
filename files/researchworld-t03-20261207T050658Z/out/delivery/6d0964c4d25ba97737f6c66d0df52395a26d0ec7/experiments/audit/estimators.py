"""Official SHAP wrappers, pinned fixed-count Leverage SHAP, and exact references."""
import math
from functools import lru_cache
from time import perf_counter, process_time

import numpy as np
import shap
from shap.utils import MaskedModel

from ._vendor.leverageshap.estimators.leverage_shap import LeverageSHAP

METHODS = ('KERNEL', 'LEV', 'PERM')
CAPS = (64, 128, 512)
ATOL = 1e-7  # numerical parity/efficiency tolerance (logit, not the endpoint tolerance)


class Counted:
    def __init__(self, predictor):
        self.predictor = predictor
        self.reset()

    def reset(self):
        self.rows = self.calls = 0

    def __call__(self, x):
        self.rows += len(x)
        self.calls += 1
        return self.predictor(x)


class StrictKernel(shap.KernelExplainer):
    @staticmethod
    def not_equal(i, j):
        # Only dense finite numeric input reaches this adapter; no tolerance-based dummy players.
        return int(not np.equal(i, j).all())


class TracedIndependent(shap.maskers.Independent):
    def __init__(self, bg):
        super().__init__(bg, max_samples=len(bg))
        self.trace = []

    def invariants(self, x):
        if x.shape != self.data.shape[1:]:
            raise ValueError('masker input shape differs from background')
        return np.equal(x, self.data)

    def __call__(self, mask, x):
        self.trace.append(mask.copy())  # upstream reuses and mutates delta mask arrays
        return super().__call__(mask, x)


def mask_codes(masks):
    return np.asarray(masks, dtype=np.uint32) @ (1 << np.arange(masks.shape[1], dtype=np.uint32))


def perm_counts(trace):
    # Each native path begins at empty and emits one mask after each one-bit toggle.
    codes = []
    for seq in trace:
        assert np.all(seq >= 0) and seq.shape[0] > 0
        toggles = np.where(seq == MaskedModel.delta_mask_noop_value, 0,
                           np.left_shift(np.uint32(1), np.minimum(seq, 31).astype(np.uint32)))
        codes.append(np.bitwise_xor.accumulate(toggles))
    data = np.concatenate(codes)
    return len(data), len(np.unique(data))


class Game:
    def __init__(self, score, bg, x, v0=None):
        self.score, self.bg, self.x, self.v0 = score, bg, x, v0
        self.trace = None

    def evaluate(self, masks):
        data = np.where(masks[:, None, :], self.x[None, None, :], self.bg[None, :, :])
        return self.score(data.reshape(-1, len(self.x))).reshape(len(masks), len(self.bg)).mean(axis=1)

    def value(self, masks):
        self.trace = masks  # official Leverage solver supplies just distinct interior masks
        return self.evaluate(masks)

    def edge_cases(self):
        if self.v0 is None:
            self.v0 = float(self.score(self.bg).mean())
        return self.v0, float(self.score(self.x[None, :])[0])


@lru_cache(maxsize=4)
def enum_index(p):
    ids = np.arange(1 << p, dtype=np.uint32)
    bits = 1 << np.arange(p, dtype=np.uint32)
    masks = (ids[:, None] & bits) != 0
    aspect = masks.sum(axis=1)
    # w_k = k! (p-k-1)! / p! for coalitions of size k excluding the feature.
    weights = np.array([1/(p*math.comb(p-1,k)) for k in range(p)] + [0.])
    return masks, weights[aspect], bits


def enumerate_shap(game, block=1024):
    p = len(game.x)
    masks, weights, bits = enum_index(p)
    v = np.empty(len(masks))
    for a in range(0,len(masks),block):
        v[a:a+block] = game.evaluate(masks[a:a+block])
    phi = np.empty(p)
    for j, bit in enumerate(bits):
        before = np.flatnonzero(~masks[:, j])
        phi[j] = weights[before] @ (v[before | bit] - v[before])
    return phi, v[0], v[-1]


def leaf_paths(model):
    """Independent tree oracle: list each score-weighted leaf with its path."""
    def walk(tree, node, path):
        if tree.children_left[node] < 0:
            yield float(tree.value[node,0,0])*model.learning_rate, path
            return
        a = int(tree.feature[node]); q = tree.threshold[node]
        yield from walk(tree, tree.children_left[node], path + [(a,q,True)])
        yield from walk(tree, tree.children_right[node], path + [(a,q,False)])
    return [entry for t in model.estimators_[:,0] for entry in walk(t.tree_,0,[])]


def leaf_shap(paths, bg, x):
    """Average leaf-indicator SHAP. Require x-only features A and b-only features D.

    A contribution is +(a-1)! d!/(a+d)!; D contribution is -a! (d-1)!/(a+d)!.
    Conflicts on repeated features or impossible path tests discard the leaf for that b.
    """
    x = x.astype(np.float32).astype(np.float64)
    bg = bg.astype(np.float32).astype(np.float64)
    result = np.zeros_like(x)
    for w, path in paths:
        # Collapse repeated tests for each player by AND-ing availability from x and b.
        players = np.unique([j for j,q,l in path]).astype(int)
        xok = np.ones(len(players), dtype=bool)
        bok = np.ones((len(bg),len(players)), dtype=bool)
        for j,q,left in path:
            k = players.searchsorted(j)
            xok[k] &= bool(x[j] <= q) == left
            bok[:,k] &= (bg[:,j] <= q) == left
        valid = (xok | bok).all(axis=1)
        aa = xok & ~bok[valid]; dd = ~xok & bok[valid]
        a = aa.sum(axis=1); d = dd.sum(axis=1)
        total = a+d
        for i in np.flatnonzero(total):
            if a[i]:
                result[players[aa[i]]] += w/(total[i]*math.comb(total[i]-1,a[i]-1))
            if d[i]:
                result[players[dd[i]]] -= w/(total[i]*math.comb(total[i]-1,d[i]-1))
    return result/len(bg)


class Runner:
    """Fixed setup and warm per-case calls. Nothing cached across trials except train/background-only setup."""
    def __init__(self, predictor, bg, strict=True):
        self.predictor, self.bg = predictor, bg
        self.counted = Counted(predictor)
        self.setup = {}
        t, c = perf_counter(), process_time()
        self.kernel = (StrictKernel if strict else shap.KernelExplainer)(self.counted, bg, link='identity')
        self.v0 = float(self.kernel.expected_value)
        self.seg('KERNEL_plus_shared_baseline', t, c)
        t, c = perf_counter(), process_time()
        self.masker = TracedIndependent(bg)
        if not strict:  # pinned native equality used only in development parity fixture
            self.masker.invariants = lambda x: shap.maskers.Independent.invariants(self.masker, x)
        self.perm = shap.PermutationExplainer(self.counted, self.masker, seed=0)
        self.seg('PERM', t, c)
        t, c = perf_counter(), process_time()
        if predictor.name == 'GBT':
            # GBC evaluates splits on float32 input; match that exact cast for the tree oracle's
            # background as well as x (native TreeExplainer already casts x to model input_dtype).
            # Leaving continuous backgrounds as float64 can route them differently at a split.
            self.tree = shap.TreeExplainer(predictor.model, data=bg.astype(np.float32),
                                           feature_perturbation='interventional', model_output='raw')
        if predictor.name == 'LR':
            self.avg_part = predictor.linear_parts(bg).mean(0)
        self.seg('EXACT', t, c)

    def seg(self, name, start, cpu):
        self.setup[name] = {'wall_s':perf_counter()-start,'cpu_s':process_time()-cpu,
                            'model_rows':self.counted.rows,'model_calls':self.counted.calls}
        self.counted.reset()

    def run(self, x, method, cap, random_state, fx):
        p = len(x)
        self.counted.reset()
        self.masker.trace.clear()
        game = None
        t, c = perf_counter(), process_time()
        np.random.seed(random_state)
        if method in ('KERNEL','K10'):
            v = self.kernel.shap_values(x, nsamples=cap-2,
                                        l1_reg='num_features(10)' if method=='K10' else 0)
            base = self.v0
        elif method == 'LEV':
            game = Game(self.counted, self.bg, x, v0=self.v0)
            v = LeverageSHAP(p, game, paired_sampling=True, random_state=random_state).shap_values(cap)
            base = self.v0
        elif method == 'PERM':
            e = self.perm(x[None,:], max_evals=cap, silent=True)
            v, base = e.values[0], float(e.base_values[0])
        else:
            raise ValueError(method)
        elapsed, cpu = perf_counter()-t, process_time()-c
        if method in ('KERNEL','K10'):
            varying = self.kernel.M
            charged = self.kernel.nsamplesAdded+2 if varying>1 else varying+1
            unique = charged
        elif method=='LEV':
            unique = len(np.unique(mask_codes(game.trace))) + 2
            charged = len(game.trace) + 2
            varying = p  # no varying-feature reduction in the published solver
        else:
            varying = (len(self.masker.trace[0])-1)//2
            if varying == 0:  # native one-mask path: empty and full are equivalent
                charged, unique = 1, 1
            else:
                charged, unique = perm_counts(self.masker.trace)
        if not 1 <= unique <= charged <= cap:
            raise RuntimeError(f'cap_or_mask_violation:{method}:{unique}:{charged}:{cap}')
        stats = dict(wall_s=elapsed,cpu_s=cpu,model_rows=self.counted.rows,model_calls=self.counted.calls,
                     charged=charged,unique=unique,varying=varying,base=base,
                     saturated=(unique == 1 << varying),
                     effective_space=1 << varying)
        return validate(v, p, fx, base, self.v0, stats)

    def exact(self, x, fx, mode=None):
        mode = mode or ('analytic' if self.predictor.name=='LR' else
                        'tree' if len(x)>10 else 'enum')
        self.counted.reset()
        t, c = perf_counter(), process_time()
        if mode=='analytic':
            v = self.predictor.linear_parts(x[None,:])[0]-self.avg_part
            base = self.v0
        elif mode=='tree':
            v = self.tree.shap_values(x[None,:], check_additivity=False)[0]
            base = float(self.tree.expected_value)
        elif mode=='enum':
            v, base, full = enumerate_shap(Game(self.counted,self.bg,x))
            if abs(full-fx)>ATOL:
                raise RuntimeError(f'enumeration_full_score_mismatch:{abs(full-fx)}')
        elif mode=='leaf':
            if not hasattr(self,'paths'):
                self.paths = leaf_paths(self.predictor.model)
            v = leaf_shap(self.paths,self.bg,x)
            base = self.v0
        else:
            raise ValueError(mode)
        stats = dict(wall_s=perf_counter()-t,cpu_s=process_time()-c,
                     base=base,model_rows=self.counted.rows,model_calls=self.counted.calls,
                     charged=1<<len(x) if mode=='enum' else None, unique=1<<len(x) if mode=='enum' else None,
                     varying=len(x),saturated=None,oracle=mode)
        return validate(v,len(x),fx,base,self.v0,stats)


def validate(v, p, fx, base, v0, stats):
    a = np.asarray(v, dtype=float)
    if a.shape!=(p,) or not np.isfinite(a).all() or not np.isfinite(base):
        raise RuntimeError('invalid_vector_or_baseline')
    resid = float(abs(a.sum() - (fx-base)))
    if resid>ATOL or abs(base-v0)>ATOL:
        raise RuntimeError(f'score_or_background_mismatch:{resid}:{abs(base-v0)}')
    return {**stats, 'phi':list(a), 'eff_resid':resid}


def check_invariants(x,bg):
    if x.ndim != 1 or bg.ndim != 2 or x.shape != bg.shape[1:] or not (np.isfinite(x).all() and np.isfinite(bg).all()):
        raise RuntimeError('expected_dense_finite_game')
