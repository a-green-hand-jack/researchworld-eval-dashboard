"""Fold-local tuning and shared-portfolio acquisition. Inputs are historical rows only."""
from dataclasses import dataclass
from itertools import combinations
import math
from time import perf_counter

import numpy as np

from .splits import split_indices, token, matched_scope, INNER
from .decoders import (SHRINK, RANKS, SOFT, RIDGE, moments, covariance, Gaussian, LowRank,
                       family_weights, softimpute, loss_masks, score_clipped)

BASELINES = ('AOPT-GAUSS', 'AOPT-PORT', 'CV-PORTFOLIO', 'LR-QR')
DETERMINISTIC = (*BASELINES, 'XF-RISK', 'XF-ROW')
METHODS = (*DETERMINISTIC, 'RANDOM-GAUSS', 'TRAIN-REF')
MTEB_DRAWS = 32
N_PORT = 128
DEFAULT_SHRINK = .2


def opt(a, minimize=True):
    x = np.asarray(a, dtype=float)
    if not np.all(np.isfinite(x)) or not len(x):
        raise ValueError('nonfinite or empty selector/tuning objective')
    b = np.min(x) if minimize else np.max(x)
    # Relative machine-level tie, followed by caller order (canonical before each choice).
    return int(np.flatnonzero(np.abs(x - b) <= 16*np.finfo(float).eps * max(abs(b), 1e-8))[0])


def tuning_masks(n, primary):
    ts = tuple(range(n))
    ret = []
    for k in sorted({1, primary, min(n-1, primary*2)}):
        rng = np.random.default_rng(token('decoder-masks', n, k))
        for s in subsets(ts, k, 6, rng):
            ret.append((s, tuple(t for t in ts if t not in s)))
    return ret


def subsets(candidates, k, count, rng):
    cand = tuple(candidates)
    if math.comb(len(cand), k) <= count:
        return list(combinations(cand, k))
    seen = set()
    while len(seen) < count:
        seen.add(tuple(sorted(map(int, rng.choice(cand, k, replace=False)))))
    return sorted(seen)


def downdate(h, b):
    gain = h[:, b] / h[b, b]
    h1 = h - h[:, [b]] * gain
    h1[b, :] = 0.
    h1[:, b] = 0.
    return h1, gain


def greedy_nominal(fit, candidates, fixed_targets, max_k):
    h = fit.cov.copy()
    pool, ret, log = list(candidates), [()], []
    target = slice(None) if fixed_targets is None else list(fixed_targets)
    for _ in range(max_k):
        values = np.sum(h[target, :][:, pool]**2, axis=0) / h[pool, pool]
        j = opt(values, minimize=False)
        log.append({'candidates': pool.copy(), 'trace_drop': values.tolist()})
        b = pool.pop(j)
        h, _ = downdate(h, b)
        ret.append(ret[-1] + (b,))
    return ret, log


def greedy_risk(inner, candidates, fixed_targets, n, max_k):
    pool, ret, log = list(candidates), [()], []
    # Private validation scorer owns y; forecasts use the last forecasts and the newly
    # revealed (candidate) score only. Accumulator keeps family weights over all folds.
    vals = [[y, w, fit.cov.copy(), np.broadcast_to(fit.mu, y.shape).copy()]
            for fit, y, w in inner]
    for k in range(1, max_k + 1):
        values = np.zeros(len(pool))
        target = (tuple(t for t in range(n) if t not in ret[-1])
                  if fixed_targets is None else tuple(fixed_targets))
        denom = len(target) - (fixed_targets is None)
        for y, w, h, pred in vals:
            # (validation rows, candidate probes, current target tasks)
            gains = h[np.ix_(pool, target)] / h[pool, pool][:, None]
            next_pred = pred[:, None, target] + ((y[:, pool] - pred[:, pool])[:, :, None] * gains[None, :, :])
            diff2 = (np.clip(next_pred, 0., 1.) - y[:, None, target])**2
            values += w @ diff2.sum(axis=2) / denom
        j = opt(values)
        log.append({'candidates': pool.copy(), 'clipped_mse': values.tolist(),
                    'targets_per_candidate': denom, 'validation_rows': sum(len(y) for _, y, _ in inner)})
        b = pool.pop(j)
        ret.append(ret[-1] + (b,))
        for d in vals:
            y, w, h, pred = d
            d[2], gain = downdate(h, b)
            d[3] = pred + (y[:, b] - pred[:, b])[:, None] * gain
            d[3][:, b] = y[:, b]
    return ret, log


def comparable_portfolio(n, fit, inner, pool, target, aopt, xf, max_k, suite, scope):
    a, b, logs = [()], [()], []
    for k in range(1, max_k + 1):
        seed = token('portfolio', suite, '/'.join(scope.split('/')[:2]), k, *pool)
        possible = math.comb(len(pool), k)
        trial = subsets(pool, k, N_PORT, np.random.default_rng(seed))
        ss = sorted(set(trial) | {tuple(sorted(aopt[k])), tuple(sorted(xf[k]))})
        s = np.asarray(ss, dtype=int)
        targets = np.asarray([[t for t in range(n) if t not in sel] for sel in ss] if target is None
                             else [target] * len(ss), dtype=int)

        def coeff(g):
            return np.linalg.solve(g.cov[s[:, :, None], s[:, None, :]], g.cov[s[:, :, None], targets[:, None, :]])

        nominal = (np.diag(fit.cov)[targets] - np.sum(coeff(fit) * fit.cov[s[:, :, None], targets[:, None, :]], axis=1)).mean(axis=1)
        losses = np.zeros(len(s))
        for g, y, w in inner:
            acquired = y[:, s] - g.mu[s]
            forecasts = np.einsum('rak,kat->rat', acquired, coeff(g).transpose(1, 0, 2), optimize=True) + g.mu[targets]
            d = ((np.clip(forecasts, 0., 1.) - y[:, targets])**2).mean(axis=2)
            losses += w @ d
        ja, jb = opt(nominal), opt(losses)
        a.append(ss[ja])
        b.append(ss[jb])
        aidx = ss.index(tuple(sorted(aopt[k])))
        logs.append({'k': k, 'portfolio_seed': seed, 'exact': possible == len(ss), 'possible': possible,
                     'subsets': ss, 'nominal_mse': nominal.tolist(), 'crossfit_clipped_mse': losses.tolist(),
                     'nominal_greedy_trace_regret': float((nominal[aidx] - nominal[ja])*targets.shape[1]),
                     'nominal_selected': ja, 'crossfit_selected': jb})
    return a, b, logs


def random_subsets(candidates, max_k, suite, scope):
    if suite == 'oll':
        return [list(combinations(candidates, k)) for k in range(max_k + 1)]
    paths = [tuple(map(int, np.random.default_rng(token('random-gauss', suite, scope, i, *candidates)).permutation(candidates)))
             for i in range(MTEB_DRAWS)]
    return [[q[:k] for q in paths] if k else [()] for k in range(max_k + 1)]


@dataclass
class Panel:
    method: str
    subsets: list
    decoder: object
    nominal: object


class Engine:
    """Caches exact history-local fits. No held-out outer scores enter this object.

    `x` is a copy of the permitted *root* history matrix. Internal fit functions
    obtain arrays through `read()` and are restricted to declared split-local
    memberships. Validation targets are supplied to private scorers only.
    """
    def __init__(self, scope, suite, all_ids, x, families, primary, ledger, validation_ids=None):
        self.root, self.suite, self.ids, self.fams = scope, suite, tuple(all_ids), np.asarray(families)
        self.matrix = np.asarray(x, dtype=float).copy()
        self.complete = np.isfinite(self.matrix).all(1)
        if validation_ids is not None:
            anchors = np.array([i in validation_ids for i in self.ids], dtype=bool)
            if (anchors & ~self.complete).any():
                raise ValueError('protected complete-validation row was masked')
            self.complete &= anchors
        self.primary, self.n = primary, self.matrix.shape[1]
        self.log = {'decoders': {}, 'selection': {}, 'reference': {}}
        self.cache = {}
        self.ledger = ledger
        self.tune_masks = tuning_masks(self.n, primary)

    def declare(self, scope, parent, h, v, isolation):
        self.ledger.declare(scope, parent, [self.ids[i] for i in h], [self.ids[i] for i in v], isolation)

    def read(self, ids, scope, role):
        self.ledger.access(scope, role, [self.ids[i] for i in ids])
        return self.matrix[ids]

    def partitions(self, h, scope, rowwise=False):
        for j, ids in enumerate(split_indices(h, self.fams, self.complete, INNER, matched_scope(scope), rowwise, self.ids)):
            yield j, np.setdiff1d(h, ids), ids, ids[self.complete[ids]]

    def decoder(self, h, usage, scope, low_rank):
        # Include all tuning dependencies. The learner never accesses input outside h.
        # `usage` is the parent split relative to which the full refit is permitted.
        start = perf_counter()
        x, fam = self.read(h, usage, 'fit'), self.fams[h]
        key = (tuple(h), scope, low_rank)
        if key in self.cache:
            return self.cache[key]
        ca = [[s, t] for s, t in self.tune_masks]
        part = list(self.partitions(h, scope + '/tune')) if len(np.unique(fam)) >= INNER else []
        enough = bool(part and all(len(v) for _, _, _, v in part) and
                      all(np.isfinite(self.matrix[f]).any(0).all() for _, f, _, _ in part))
        state = {'history': [self.ids[i] for i in h], 'tuning_masks': ca, 'tuning_supported': enough}
        mu, c, overlap = moments(x, fam)
        fit_g, fit_l = None, None
        trials_g = np.zeros(len(SHRINK))
        ranks = tuple(r for r in RANKS if r <= min(self.n, len(x)-1) and all(r <= len(f)-1 for _, f, _, _ in part))
        trials_l = np.zeros((len(ranks), len(SOFT), len(RIDGE)))
        effective_rank = np.zeros((len(ranks), len(SOFT), len(part)), dtype=int)
        n_iter_cap = 0
        if enough:
            nf = len(np.unique(self.fams[h[self.complete[h]]]))
            state['tuning_validation_family_count'] = nf
            for j, f, held, v in part:
                fold = f'{scope}/tune{j}'
                self.declare(fold, usage, f, held, 'group')
                xx, yy = self.read(f, fold, 'fit'), self.read(v, fold, 'score')
                w = family_weights(self.fams[v]) * len(np.unique(self.fams[v])) / nf
                mu_f, c_f, _ = moments(xx, self.fams[f])
                for a, alpha in enumerate(SHRINK):
                    cov, _ = covariance(c_f, alpha)
                    trials_g[a] += w @ loss_masks(Gaussian(mu_f, cov, alpha), yy, self.tune_masks)
                if low_rank:
                    for a, rank in enumerate(ranks):
                        for b, frac in enumerate(SOFT):
                            basis, diag = softimpute(xx, mu_f, self.fams[f], rank, frac)
                            effective_rank[a, b, j] = basis.shape[1]
                            n_iter_cap += not diag['converged']
                            for d, lam in enumerate(RIDGE):
                                trials_l[a,b,d] += w @ loss_masks(LowRank(mu_f, basis, lam, rank, frac), yy, self.tune_masks)
            alpha = SHRINK[opt(trials_g)]
        else:
            alpha = DEFAULT_SHRINK
            state['tuning_fallback'] = 'at_least_one_tuning_fold_has_no_complete_validation_or_task_support'
        cov, eig = covariance(c, alpha)
        fit_g = Gaussian(mu, cov, alpha)
        state.update(gauss_shrink=alpha, gauss_tune=[list(SHRINK), trials_g.tolist()] if enough else None,
                     minimum_pair_overlap=int(overlap.min()), raw_min_eig=eig[0], floor_count=eig[1], eigen_floor=eig[2])
        if low_rank:
            if not enough or not ranks:
                raise ValueError(f'{scope}: LowRank has no viable decoder-tuning folds')
            a,b,d = np.unravel_index(opt(trials_l.ravel()), trials_l.shape)
            rank, frac, lam = ranks[a], SOFT[b], RIDGE[d]
            basis, diag = softimpute(x, mu, fam, rank, frac)
            fit_l = LowRank(mu, basis, lam, rank, frac)
            state.update(softimpute=diag, rank_cap=rank, fraction=frac, ridge=lam,
                         lr_tune=[list(ranks), list(SOFT), list(RIDGE), trials_l.tolist()],
                         lr_tune_completed_ranks=effective_rank.tolist(), lr_tune_cap_hits=n_iter_cap)
        state['elapsed_sec'] = perf_counter() - start
        self.log['decoders'][scope] = state
        self.cache[key] = (fit_g, fit_l)
        return self.cache[key]

    def crossfit(self, h, outer, scope, rowwise):
        key = (tuple(h), scope, rowwise, 'selector')
        if key in self.cache:
            return self.cache[key]
        fold_scope = scope + ('/row' if rowwise else '/group')
        parts = list(self.partitions(h, fold_scope, rowwise=rowwise))
        if any(len(v) == 0 for _, _, _, v in parts):
            raise ValueError(f'{fold_scope}: empty complete validation fold')
        vfams = np.concatenate([self.fams[v] for _, _, _, v in parts])
        weights = family_weights(vfams)
        ret, off = [], 0
        for j, f, all_v, v in parts:
            ID = fold_scope + str(j)
            self.declare(ID, outer, f, all_v, 'row' if rowwise else 'group')
            gf, _ = self.decoder(f, ID, ID, False)
            val = self.read(v, ID, 'score')
            ret.append((gf, val, weights[off:off+len(v)]))
            off += len(v)
        self.cache[key] = ret
        return ret

    def plan(self, h, outer, scope, fixed_targets, max_k, use_row):
        start = perf_counter()
        region = 'complement' if fixed_targets is None else 'audit-' + '-'.join(map(str, fixed_targets))
        cand = tuple(i for i in range(self.n) if fixed_targets is None or i not in fixed_targets)
        kmax = min(max_k, len(cand), self.n - 1)
        gf, lr = self.decoder(h, outer, scope, True)
        inner = self.crossfit(h, outer, scope, False)
        ga, ga_log = greedy_nominal(gf, cand, fixed_targets, kmax)
        xf, xf_log = greedy_risk(inner, cand, fixed_targets, self.n, kmax)
        at, cv, port = comparable_portfolio(self.n, gf, inner, cand, fixed_targets, ga, xf, kmax, self.suite, scope)
        ll, lr_log = lr.probes(cand, kmax)
        paths = {'AOPT-GAUSS': ga, 'AOPT-PORT': at, 'CV-PORTFOLIO': cv, 'LR-QR': ll, 'XF-RISK': xf}
        info = {'region': region, 'candidates': cand, 'fixed_targets': fixed_targets, 'gauss': ga_log,
                'xf': xf_log, 'portfolios': port, 'lr_placement': lr_log, 'paths': paths,
                'history_rows': len(h), 'history_families': len(np.unique(self.fams[h]))}
        if use_row:
            xr, xr_log = greedy_risk(self.crossfit(h, outer, scope, True), cand, fixed_targets, self.n, kmax)
            paths['XF-ROW'] = xr
            info['xf_row'] = xr_log
        self.log['selection'][scope + '/' + region] = info
        panels = {m: Panel(m, [[s] for s in seq], lr if m == 'LR-QR' else gf, gf) for m, seq in paths.items()}
        if use_row:
            rr = random_subsets(cand, kmax, self.suite, '/'.join(scope.split('/')[:2]))
            panels['RANDOM-GAUSS'] = Panel('RANDOM-GAUSS', rr, gf, gf)
            info['random_subsets'] = rr
        info['elapsed_sec'] = perf_counter() - start
        return panels

    def select_reference(self, h, outer, scope):
        start = perf_counter()
        primary = self.primary
        cells = {m: [] for m in BASELINES}
        fam = []
        info = {'primary_k': primary, 'contenders': list(BASELINES), 'validation_rows': []}
        for j, fit, held, val in self.partitions(h, scope + '/ref'):
            part = f'{scope}/ref{j}'
            if not len(val):
                raise ValueError(f'{part}: reference validation has no complete rows')
            self.declare(part, outer, fit, held, 'group')
            panels = self.plan(fit, part, part, None, primary, False)
            x = self.read(val, part, 'score')
            fam.extend(self.fams[val].tolist())
            info['validation_rows'].extend(self.ids[i] for i in val)
            for m in BASELINES:
                policy = panels[m]
                s = policy.subsets[primary][0]
                t = tuple(i for i in range(self.n) if i not in s)
                cells[m].extend(score_clipped(x[:, t], policy.decoder.predict(s, x[:, s])[:, t]))
        w = family_weights(fam)
        scores = [float(w @ cells[m]) for m in BASELINES]
        winner = BASELINES[opt(scores)]
        info.update(chosen=winner, cv_mse=dict(zip(BASELINES, scores)), paired_families=len(np.unique(fam)),
                    per_case_clipped_mse={m: list(map(float, v)) for m, v in cells.items()},
                    elapsed_sec=perf_counter() - start)
        self.log['reference'][scope] = info
        return winner
