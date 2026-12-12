#!/usr/bin/env python3
"""Fit categorical hidden-state models with exact, scaled NumPy recursions."""
from __future__ import annotations

import os
# Many small operations; parallelize over restarts, not inside BLAS.
for var in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[var] = '1'

import csv
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import NamedTuple

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.special import xlogy

ROOT = Path(__file__).resolve().parent
if ROOT.name == 'results':
    ROOT = ROOT.parent
SEED = 959633


class Model(NamedTuple):
    A: np.ndarray
    B: np.ndarray
    pi: np.ndarray


def norm(a: np.ndarray) -> np.ndarray:
    return a / a.sum(axis=-1, keepdims=True)


class Streams:
    """Independent chains stored in batches of fixed-size contiguous blocks."""

    def __init__(self, sequences, m, block_size=48):
        self.m = m
        self.sequences = sequences
        self.n = sum(map(len, sequences))
        q = block_size
        padded = []
        chain_start = []
        for x in sequences:
            n_blocks = (len(x) + q - 1) // q
            chain_start.extend([True] + [False] * (n_blocks - 1))
            padded.append(np.pad(x, (0, n_blocks*q - len(x)), constant_values=m))
        self.x = np.concatenate(padded).reshape(-1, q).T.copy()
        self.nblock = self.x.shape[1]
        self.start = np.array(chain_start)
        self.end = np.r_[self.start[1:], True]
        self.real = self.x.T.ravel() < m
        self.edge = self.real.copy()
        self.edge[::q] &= ~self.start
        self.first = np.r_[0, np.cumsum([len(x) for x in sequences])[:-1]]
        self.q = q
        self.onehot = np.eye(m)[self.x.T.ravel()[self.real]]

    def infer(self, model, stats=True):
        """Likelihood, and optionally posterior masses and EM sufficient statistics.

        Each block transfer is a product of diag(emission) @ transition
        matrices, up to arbitrary positive scale. The sequential scan of these
        transfers gives exact boundary messages. The short recursions within
        blocks can then be evaluated together, including transitions at block
        boundaries but never across independent streams.
        """
        A, B, pi = model
        k, m = B.shape
        E = np.vstack((B.T, np.ones((1, k))))[self.x]
        if k == 1:
            scales = E[:, :, 0].T.ravel()[self.real]
            ll = np.log(scales)
            if stats:
                return ll, np.ones((self.n, 1)), np.array([[self.edge.sum()]]), self.onehot.sum(0, keepdims=True), np.array([len(self.sequences)])
            return ll
        products = E[0, :, :, None] * A
        for j in range(1, self.q):
            products = (products * E[j, :, None, :]) @ A
            if j % 4 == 0:
                products /= products.sum((1, 2), keepdims=True)
        start_prior = np.empty((self.nblock, k))
        prior = pi
        for h, P in enumerate(products):
            if self.start[h]:
                prior = pi
            start_prior[h] = prior
            prior = prior @ P
            prior /= prior.sum()

        f = np.empty_like(E)
        scales = np.empty(E.shape[:2])
        prior = start_prior
        for j in range(self.q):
            fw = prior * E[j]
            scale = fw.sum(1)
            f[j] = fw / scale[:, None]
            scales[j] = scale
            prior = f[j] @ A
        ll = np.log(scales.T.ravel()[self.real])
        if not stats:
            return ll

        end_right = np.empty_like(start_prior)
        for h in range(self.nblock - 1, -1, -1):
            if self.end[h]:
                right = np.ones(k)
            end_right[h] = right
            right = products[h] @ right
            right /= start_prior[h] @ right
        g = np.empty_like(f)
        rights = np.empty_like(f)
        right = end_right
        for j in range(self.q-1, -1, -1):
            back = right @ A.T
            g[j] = f[j] * back
            right = E[j] * back / scales[j, :, None]
            rights[j] = right
        # Clip accumulated roundoff, not the support of the posterior.
        gamma = norm(g.transpose(1, 0, 2).reshape(-1, k)[self.real])
        flat_f = f.transpose(1, 0, 2).reshape(-1, k)
        flat_r = rights.transpose(1, 0, 2).reshape(-1, k)
        j = np.flatnonzero(self.edge)
        xi = A * (flat_f[j-1].T @ flat_r[j])
        return ll, gamma, xi, gamma.T @ self.onehot, gamma[self.first].sum(0)


def em(counts):
    _, _, xi, emissions, starts = counts
    # The small floor preserves support for exact likelihood computations.
    return Model(*(norm(np.maximum(a, 1e-50)) for a in (xi, emissions, starts)))


def init_random(data, k, rng, run):
    if k == 1:
        return Model(np.ones((1, 1)), norm(data.onehot.sum(axis=0, keepdims=True)), np.ones(1))
    freq = data.onehot.mean(0)
    # Different persistence and profile sparsity across starts.
    A = norm(rng.gamma(1.4, 1, (k, k)))
    persistent = (0.28, 0.55, 0.72, 0.85)[run % 4]
    A = (1-persistent)*A + persistent*np.eye(k)
    B = norm(freq * rng.gamma((0.38, 0.65, 0.9)[run % 3], 1., (k, data.m)) + 0.01 * freq)
    return Model(A, B, np.full(k, 1/k))


def init_split(model, i, rng, amplitude=0.7):
    A, B, pi = model
    k = len(pi)
    parent = np.r_[np.arange(k), i]
    target = np.ones(k+1)
    target[i] = 0.5
    target[-1] = 0.5
    Q = A[parent[:, None], parent] * target
    Q = norm(Q * np.exp(rng.normal(0, amplitude*0.5, Q.shape)))
    # Give both children viable dwell times, without usually changing those
    # of the non-split states much.
    both = Q[[i, k], i] + Q[[i, k], k]
    frac = rng.uniform(0.68, 0.95, 2)
    Q[i, i], Q[k, k] = both*frac
    Q[i, k], Q[k, i] = both*(1-frac)
    C = B[parent].copy()
    d = rng.normal(0, amplitude, len(B[i]))
    C[[i, k]] = norm(C[[i, k]] * np.exp([d, -d]))
    return Model(Q, C, norm(pi[parent]*target + 1e-8))


def fit(data, model, iters, tol=4e-9):
    """Two EM maps + safeguarded square-root-coordinate extrapolation.

    Extrapolated proposals are only accepted if at least as good as the two
    ordinary EM updates. The trace records the accepted outer iterates.
    """
    counts = data.infer(model)
    last = counts[0].sum()
    trace = [(last, 0.)]
    step_cap = 1.
    quiet = 0
    for it in range(iters):
        p = em(counts)
        q = em(data.infer(p))
        base = data.infer(q, stats=False).sum()
        new, obj = q, base
        x, y, z = ([np.sqrt(a) for a in mod] for mod in (model, p, q))
        r = [b-a for a, b in zip(x, y)]
        v = [c-b for c, b in zip(z, y)]
        dd = [c-b for c, b in zip(v, r)]
        num = sum(np.sum(a*a) for a in r)
        den = sum(np.sum(a*a) for a in dd)
        step = min(step_cap, max(1., np.sqrt(num / max(den, 1e-300))))
        if step > 1.0:
            prop = Model(*(norm(np.maximum((a+2*step*b+step**2*c)**2, 1e-50)) for a, b, c in zip(x, r, dd)))
            prop_counts = data.infer(prop)
            prop = em(prop_counts)
            value = data.infer(prop, stats=False).sum()
            if value >= obj:
                new, obj = prop, value
            elif step > 1.5:
                step_cap = max(2., step_cap / 2.)
        if step >= step_cap:
            step_cap = min(16., 2*step_cap)
        if obj < last:
            if last-obj > 1e-7:
                raise ArithmeticError(f'EM lost objective: {obj-last}')
            break
        change = (obj - last) / max(1, abs(last))
        trace.append((obj, change))
        model, last = new, obj
        quiet = quiet+1 if change < tol else 0
        if quiet >= 4:
            break
        counts = data.infer(model)
    return model, np.array(trace)


DATA = None


def worker_init(xs, m, q=48):
    global DATA
    DATA = Streams(xs, m, q)


def train(task):
    k, run, spec, iters, tol = task
    rng = np.random.default_rng(np.random.SeedSequence([SEED, k, run]))
    if spec is None:
        start = init_random(DATA, k, rng, run)
    elif isinstance(spec, Model):
        start = spec
    elif spec[0] == 'jitter':
        model, scale = spec[1:]
        start = Model(*(norm((a + 0.002/a.shape[-1]) * np.exp(rng.normal(0, scale, a.shape))) for a in model))
    elif spec[0] == 'split':
        start = init_split(spec[1], spec[2], rng, *spec[3:])
    else:
        raise ValueError(spec[0])
    model, trace = fit(DATA, start, iters, tol)
    return run, model, trace


def read_data():
    meta = json.loads((ROOT / 'data/metadata.json').read_text())
    alphabet = sorted((v['symbol'], v['label']) for v in meta['alphabet'])
    key = {s: i for i, (s, _) in enumerate(alphabet)}
    with (ROOT / 'data/sequences.csv').open(newline='') as f:
        records = sorted(csv.DictReader(f), key=lambda r: int(r['global_index']))
    grouped = {}
    for j, r in enumerate(records):
        assert int(r['global_index']) == j
        assert r['symbol_label'] == alphabet[key[int(r['symbol'])]][1]
        grouped.setdefault(r['sequence_id'], []).append(r)
    order = [sorted(g, key=lambda r: int(r['position'])) for g in grouped.values()]
    for g in order:
        assert np.all(np.diff([int(r['position']) for r in g]) == 1)
    xs = [np.array([key[int(r['symbol'])] for r in g]) for g in order]
    index = np.concatenate([np.array([int(r['global_index']) for r in g]) for g in order])
    return records, alphabet, xs, index, list(grouped)


def entropy(p):
    return -xlogy(p, p).sum(axis=-1)


def sort_runs(runs):
    return sorted(runs, key=lambda a: (-a[2][-1, 0], a[0]))


def sweep_tasks(k, fits, random, iters):
    specs = [None] * (1 if k == 1 else random)
    if k > 1:
        prev = fits[k-1][0][1]
        specs.extend(('split', prev, i) for i in range(k-1))
    return [(k, i, init, iters, 4e-9) for i, init in enumerate(specs)]


def refinement_tasks(k, first, refined):
    model = first[k][0][1]
    prev = refined[k-1][0][1]
    specs = [('jitter', model, v) for v in (0.18, 0.3, 0.45, 0.65)]
    specs += [('split', prev, i, 1.15) for i in range(k-1)]
    specs += [None] * 2
    start_run = max(run for run, _, _ in first[k]) + 1
    return [(k, i, init, 120, 1.5e-9) for i, init in enumerate(specs, start_run)]


def sweep(xs, m, workers=4, max_k=14, random=5, iters=105, checkpoint=None):
    import time
    data = Streams(xs, m)
    fits = {}
    start = time.monotonic()
    with ProcessPoolExecutor(max_workers=workers, initializer=worker_init, initargs=(xs, m)) as pool:
        for k in range(1, max_k+1):
            runs = list(pool.map(train, sweep_tasks(k, fits, random, iters)))
            fits[k] = sort_runs(runs)
            if checkpoint is not None:
                checkpoint(fits)
            _, best, trace = fits[k][0]
            ll, g, *_ = data.infer(best)
            print(f'{time.monotonic()-start:6.1f}s K={k:2} ll={ll.sum():.3f} BIC={-2*ll.sum()+(k*k+(m-1)*k-1)*np.log(data.n):.3f}',
                  f'ent={entropy(g).mean():.3f} mass={np.sort(g.mean(axis=0)).round(3)}',
                  f'run={fits[k][0][0]} n={len(trace)}', flush=True)
    return fits


def refine(xs, m, fits, workers=4, extra_min_k=8, checkpoint=None):
    """Broaden the local starts near and beyond the apparent fit elbow.

    Each attempt is fitted from its own initial model and has its own trace.
    The extra split attempts use the already-refined coarser model.
    """
    first = fits.copy()
    with ProcessPoolExecutor(max_workers=workers, initializer=worker_init, initargs=(xs, m)) as pool:
        for k in range(extra_min_k, max(fits)+1):
            runs = pool.map(train, refinement_tasks(k, first, fits))
            fits[k] = sort_runs(fits[k] + list(runs))
            print(f'Refined K={k:2} ll={fits[k][0][2][-1,0]:.4f}', flush=True)
            if checkpoint is not None:
                checkpoint(fits)
    return fits


def reference(data, model):
    """Independent, unblocked forward/backward and max-path implementation."""
    A, B, pi = model
    k = len(pi)
    gammas, lls, paths = [], [], []
    xi = np.zeros_like(A)
    flow_error = 0.
    for x in data.sequences:
        e = B[:, x].T
        f = np.empty_like(e)
        scales = np.empty(len(x))
        u = pi * e[0]
        scales[0] = u.sum()
        f[0] = u / scales[0]
        for t in range(1, len(x)):
            u = (f[t-1] @ A)*e[t]
            scales[t] = u.sum()
            f[t] = u / scales[t]
        backward = np.ones_like(e)
        for t in range(len(x)-2, -1, -1):
            backward[t] = A @ (e[t+1]*backward[t+1]/scales[t+1])
        g = f*backward
        pair = f[:-1, :, None] * A * (e[1:]*backward[1:]/scales[1:, None])[:, None, :]
        if len(pair):
            flow_error = max(flow_error, np.max(np.abs(pair.sum(2)-g[:-1])), np.max(np.abs(pair.sum(1)-g[1:])))
        xi += pair.sum(0)
        lls.append(np.log(scales))
        gammas.append(g)
        loga = np.log(A)
        loge = np.log(e)
        score = np.log(pi) + loge[0]
        backptr = np.empty(e.shape, dtype=int)
        for t in range(1, len(x)):
            s = score[:, None] + loga
            backptr[t] = s.argmax(0)
            score = s.max(0) + loge[t]
        labels = np.empty(len(x), dtype=int)
        labels[-1] = score.argmax()
        for t in range(len(x)-1, 0, -1):
            labels[t-1] = backptr[t, labels[t]]
        paths.append(labels)
    return np.concatenate(lls), np.concatenate(gammas), xi, np.concatenate(paths), flow_error


def align(g, h):
    """Match states by their smoothed trajectories, invariant to permutations."""
    distances = np.abs(g[:, :, None] - h[:, None, :]).sum(0)
    _, cols = linear_sum_assignment(distances)
    q = h[:, cols]
    tv = np.abs(g-q)
    state_overlap = 1-tv.sum(0)/(g+q).sum(0)
    agree = np.mean(g.argmax(1) == q.argmax(1))
    return 1-tv.sum(1).mean()/2, agree, state_overlap, cols


def js(p, q):
    mid = (p+q)/2
    return (entropy(mid) - (entropy(p)+entropy(q))/2).clip(min=0)


def permute(model, order):
    A, B, pi = model
    return Model(A[np.ix_(order, order)], B[order], pi[order])


def lag_diagnostics(data, model, lags):
    A, B, pi = model
    rs = np.empty((max(map(len, data.sequences)), len(pi)))
    rs[0] = pi
    for t in range(1, len(rs)):
        rs[t] = rs[t-1] @ A
    cdf = np.r_[np.zeros((1, len(pi))), rs.cumsum(0)]
    pair_js, baseline = [], []
    for h in lags:
        counts = np.zeros((data.m, data.m))
        n_source = 0
        avg = np.zeros(len(pi))
        for x in data.sequences:
            j = len(x) - h
            if j <= 0:
                continue
            np.add.at(counts, (x[:-h], x[h:]), 1)
            n_source += j
            avg += cdf[j]
        p = counts/n_source
        pred = B.T @ (avg[:, None]/n_source * np.linalg.matrix_power(A, h)) @ B
        independent = np.outer(p.sum(1), p.sum(0))
        # Compare actual lagged pair behavior without conditioning on individual symbols.
        pair_js.append(float(js(p.ravel(), pred.ravel())))
        baseline.append(float(js(p.ravel(), independent.ravel())))
    return pair_js, baseline


def evaluate_candidates(data, fits, lags=(1, 2, 4, 8, 16)):
    """Track fit, state usage, uncertainty, neighbor signatures, and stability."""
    n = data.n
    summary = {}
    slices = [slice(a, b) for a, b in zip(data.first, np.r_[data.first[1:], n])]
    for k, runs in sorted(fits.items()):
        run, model, trace = runs[0]
        ll, g, *_ = data.infer(model)
        order = np.argsort(-g.sum(0), kind='stable')
        model = permute(model, order)
        A, B, _ = model
        g = g[:, order]
        mass = g.mean(0)
        labels = g.argmax(1)
        hard = np.bincount(labels, minlength=k)/n
        streams = np.array([g[s].mean(0) for s in slices])
        stream_hard = np.array([np.bincount(labels[s], minlength=k) / len(labels[s]) for s in slices])
        h = entropy(g)
        obj = float(trace[-1, 0])
        count = k*(k-1) + k*(data.m-1) + (k-1)
        stable = []
        for other_run, other_model, other_trace in runs[1:]:
            delta = obj-other_trace[-1, 0]
            if delta > 3:
                break
            ga = data.infer(other_model)[1]
            overlap, agreement, states, _ = align(g, ga)
            stable.append((other_run, delta, overlap, agreement, states))
        T = A.copy()
        np.fill_diagonal(T, 0.)
        dwell = np.divide(1., T.sum(1), out=np.full(k, np.inf), where=T.sum(1) > 0)
        lag_js, independent_js = lag_diagnostics(data, model, lags)
        exit_profiles = norm(T) if k > 1 else T
        state_ent = (h @ g) / (g.sum(0))
        info = dict(k=k, run=run, model=model, objective=obj, count=count, bic=-2*obj + count*np.log(n),
                    mass=mass, hard=hard, streams=streams, stream_hard=stream_hard, entropy=h.mean(),
                    conf=g.max(1).mean(), low_conf=(g.max(1)<0.6).mean(), state_ent=state_ent,
                    dwell=dwell, exit_profiles=exit_profiles, stable=stable, lag_js=lag_js, independent_js=independent_js)
        if k > 1:
            prev = summary[k-1]
            diff = info['objective'] - prev['objective']
            # Soft overlap compares trajectories and is only used to suggest
            # coarse parents; it is not a constraint on the independently fit models.
            mapping = (prev['g'].T @ g).argmax(0)
            coarse_exits = exit_profiles @ np.eye(k-1)[mapping]
            split = []
            for p in np.unique(mapping):
                children = np.where(mapping == p)[0]
                for j, a in enumerate(children):
                    for b in children[j+1:]:
                        split.append(dict(parent=int(p), a=int(a), b=int(b),
                                          js=float(js(B[a], B[b])),
                                          context_js=float(js((A@B)[a], (A@B)[b])),
                                          exit_tv=float(0.5*np.abs(coarse_exits[a]-coarse_exits[b]).sum()),
                                          dwell_ratio=float(max(dwell[a], dwell[b])/min(dwell[a], dwell[b])),
                                          min_mass=float(min(mass[a], mass[b])),
                                          min_stream_mass=float(streams[:, [a,b]].min()),
                                          min_stream_hard=float(stream_hard[:, [a,b]].min()),
                                          min_dwell=float(min(dwell[a], dwell[b])),
                                          mean_child_entropy=float(max(state_ent[a], state_ent[b])),
                                          child_repeat=float(np.median([min(s[4][a], s[4][b]) for s in stable])) if stable else np.nan))
            info.update(gain=diff, gain_per=diff/(count-prev['count']), splits=split, mapping=mapping)
        else:
            info.update(gain=np.nan, gain_per=np.nan, splits=[])
        info['g'] = g
        summary[k] = info
    return summary


def validation_scores(sequences, m, fits, horizons=(1, 4, 12)):
    """On untouched streams, predict h positions ahead without seeing intervening symbols."""
    result = {}
    for k, runs in sorted(fits.items()):
        A, B, pi = runs[0][1]
        scores = []
        for x in sequences:
            f = np.empty((len(x), k))
            prior = pi
            for t, symbol in enumerate(x):
                post = prior * B[:, symbol]
                f[t] = post / post.sum()
                prior = f[t] @ A
            arr = []
            for h in horizons:
                # Condition on the same target positions for every horizon.
                t = np.arange(max(horizons), len(x))
                forecasts = np.linalg.matrix_power(A, h) @ B
                predicted = (f[t-h]*forecasts[:, x[t]].T).sum(1)
                arr.append(float(np.log(predicted).mean()))
            scores.append(arr)
        result[k] = np.array(scores).mean(0)
    return result


def select_granularity(summary, gain_factor=1.20):
    """Find the last supported refinement before the high-K fit-gain plateau.

    These are descriptive resolution criteria, not significance tests. The
    minimum-use cutoffs apply to both children of a proposed refinement; the
    trajectory repeatability criterion also needs a competing near-optimal fit.
    """
    ks = list(summary)
    plateau = float(np.median([summary[k]['gain_per'] for k in ks[-3:]]))
    threshold = gain_factor * plateau
    supported = {}
    for k in ks[1:]:
        for s in summary[k]['splits']:
            # Distinguish by emissions OR genuine ordering (persistence and
            # exit destinations aggregated onto the previous model's rows).
            distinct = s['js'] >= .10 or (s['dwell_ratio'] >= 1.6 and s['exit_tv'] >= .25)
            used = s['min_mass'] >= .025 and s['min_stream_hard'] >= .01 and s['min_dwell'] >= 2
            confident = s['mean_child_entropy'] <= .95 and s['child_repeat'] >= .55
            if distinct and used and confident and summary[k]['gain_per'] > threshold:
                supported[k] = s
                break
    if not supported:
        return min(summary, key=lambda k: summary[k]['bic']), None, plateau, threshold
    chosen = max(supported)
    return chosen, supported[chosen], plateau, threshold


def csv_out(out, name, header, rows):
    with (out/name).open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(header.split(','))
        w.writerows(rows)


def maxdiff(a, b):
    return float(np.max(np.abs(a-b)))


def make_figure(out, summary, k, names, xs, info, g, split, threshold):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False,
                         'axes.spines.right': False, 'axes.titlesize': 12})
    A, B, _ = info['model']
    fig, axes = plt.subplots(3, 2, figsize=(14, 12), layout='constrained')
    fig.suptitle(f'{k} recurring regimes in {len(names)} categorical streams', fontsize=18, fontweight='bold')
    ks = list(summary)
    points = np.array(ks[1:])
    ax = axes[0, 0]
    ax.plot(points, [summary[j]['gain_per'] for j in points], '.-', color='#24557b')
    ax.axhline(threshold, color='#96805a', ls='--', lw=1, label='Fit-gain screen')
    ax.axvline(k, color='#138568', ls=':', lw=2, label=f'Selected: {k}')
    bic = min(summary, key=lambda j: summary[j]['bic'])
    ax.axvline(bic, color='#6f7980', ls=':', lw=1.5, label=f'Minimum BIC: {bic}')
    ax.set(title='A   Marginal improvement in full-stream fit', xlabel='Fitted row count', ylabel='Log-likelihood gain per added parameter', yscale='log', xticks=points)
    ax.legend(frameon=False)
    ax.grid(alpha=.25)

    ax = axes[0, 1]
    m1, = ax.plot(ks, [min(summary[j]['mass']) for j in ks], 'o-', color='#24557b', label='Weakest soft mass')
    m2, = ax.plot(ks, [min(summary[j]['hard']) for j in ks], 'x--', color='#587d97', label='Weakest hard fraction')
    ax.axvline(k, color='#138568', ls=':', lw=2)
    axr = ax.twinx()
    axr.spines['right'].set_visible(True)
    m3, = axr.plot(ks, [summary[j]['entropy'] for j in ks], '.-', color='#b66439', label='Mean entropy')
    axr.set_ylabel('Posterior entropy (nats)', color=m3.get_color())
    ax.set(title='B   Row usage and assignment uncertainty', xlabel='Fitted row count', ylabel='Fraction of all positions', xticks=ks, ylim=(0, min(1.02, min(summary[2]['mass'])+.025)))
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1))
    ax.legend([m1,m2,m3], [m.get_label() for m in (m1,m2,m3)], frameon=False)

    ax = axes[1, 0]
    im = ax.imshow(A, cmap='Blues', vmin=0, vmax=1, aspect='auto', interpolation='nearest')
    ax.set(title='C   Fitted transition probabilities', xlabel='To row', ylabel='From row', xticks=range(k), yticks=range(k))
    for i in range(k):
        for j in range(k):
            if A[i,j] >= .048:
                ax.text(j, i, f'{A[i,j]:.2f}', ha='center', va='center', color='white' if A[i,j] > .5 else '#1f3950', fontsize=8)
    fig.colorbar(im, ax=ax, shrink=.89, pad=.025)

    ax = axes[1, 1]
    im = ax.imshow(B, cmap='magma_r', aspect='auto', vmin=0, interpolation='nearest')
    ax.set(title='D   Row-specific symbol probabilities', xlabel='Symbol ID', ylabel='Fitted row', xticks=range(0, B.shape[1], 2), yticks=range(k))
    fig.colorbar(im, ax=ax, shrink=.89, pad=.025)

    a, b = (split['a'], split['b']) if split else (0, min(1, k-1))
    ax = axes[2, 0]
    begin = 0
    best = (-1., 0, 0, 0)
    width = min(180, min(map(len, xs)))
    for j, x in enumerate(xs):
        ga = g[begin:begin+len(x)]
        profiles = np.cumsum(np.r_[np.zeros((1, k)), ga], axis=0)
        presence = profiles[width:] - profiles[:-width]
        rank = np.sqrt(presence[:, a]*presence[:, b])
        t = int(rank.argmax())
        if rank[t] > best[0]:
            best = (float(rank[t]), j, t, begin+t)
        begin += len(x)
    _, seq, start, start_global = best
    mat = g[start_global:start_global+width]
    im = ax.imshow(mat.T, cmap='viridis', vmin=0, vmax=1, interpolation='nearest', aspect='auto',
                   extent=(start-.5,start+width-.5,k-.5,-.5))
    ax.set(title=f'E   Smoothed weights: {names[seq]} (example window)', xlabel='Position in stream', ylabel='Fitted row', yticks=range(k))
    fig.colorbar(im, ax=ax, shrink=.89, pad=.025)

    ax = axes[2, 1]
    ex = info['exit_profiles']
    rows = np.arange(k)
    for i, offset, color in ((a,-.19,'#24557b'),(b,.19,'#bc6b42')):
        ax.bar(rows+offset, ex[i], .36, color=color,
               label=f'Row {i}: mean dwell {info["dwell"][i]:.1f}')
    ax.set(title=f'F   Where rows {a} and {b} go on leaving', xlabel='Destination row', ylabel='Conditional on leaving', xticks=rows)
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1))
    ax.legend(frameon=False, loc='upper right')
    fig.savefig(out/'diagnostics.png', dpi=160)
    plt.close(fig)


def publish(records, alphabet, xs, index, names, first, fits, validation_fits):
    out = ROOT/'results'
    out.mkdir(exist_ok=True)
    m = len(alphabet)
    data = Streams(xs, m)
    lags, horizons = (1, 2, 4, 8, 16), (1, 4, 12)
    summary = evaluate_candidates(data, fits, lags)
    k, split, plateau, threshold = select_granularity(summary)
    info = summary[k]
    best_run = info['run']
    model = info['model']
    A, B, pi = model
    ll, g, xi, emissions, starts = data.infer(model)
    gamma = np.empty_like(g)
    gamma[index] = g
    local = gamma.argmax(1)
    total_pairs = len(records)-len(names)
    conditional = norm(xi)
    joint = xi/xi.sum()
    sizes = np.array([len(x) for x in xs])
    slices = [slice(a, a+l) for a, l in zip(data.first, sizes)]
    h = entropy(g)
    stream_rows = [(name, int(l), ll[s].mean(), h[s].mean(), np.bincount(g[s].argmax(1), minlength=k).max()/l)
                   for name,l,s in zip(names,sizes,slices)]
    run_traces = sorted(fits[k], key=lambda r: r[0])
    best_trace = fits[k][0][2]

    csv_out(out, 'candidate_summary.csv', 'candidate,n_free_values,objective,criterion,chosen',
            [(j, v['count'], v['objective'], v['bic'], int(j==k)) for j,v in summary.items()])
    csv_out(out, 'matrix_a.csv', 'row,column,value', ((i,j,A[i,j]) for i,j in np.ndindex(A.shape)))
    csv_out(out, 'matrix_b.csv', 'row,symbol,symbol_label,value', ((i,s,label,B[i,j]) for i in range(k) for j,(s,label) in enumerate(alphabet)))
    csv_out(out, 'vector_a.csv', 'row,value', enumerate(pi))
    csv_out(out, 'fit_trace.csv', 'run,step,objective,relative_change',
            ((r,t,*pair) for r,_,trace in run_traces for t,pair in enumerate(trace)))
    np.save(out/'local_weights.npy', gamma, allow_pickle=False)
    csv_out(out, 'neighbor_summary.csv', 'row,column,weight,joint_fraction,conditional_value',
            ((i,j,xi[i,j],joint[i,j],conditional[i,j]) for i,j in np.ndindex(xi.shape)))
    csv_out(out, 'local_assignments.csv', 'sequence_id,position,global_index,label',
            ((r['sequence_id'],r['position'],r['global_index'],local[j]) for j,r in enumerate(records)))
    csv_out(out, 'stream_diagnostics.csv', 'sequence_id,n_positions,mean_objective,weight_entropy_mean,dominant_label_fraction', stream_rows)

    # Independent decoder, boundary-flow checks, normalization and EM consistency.
    for a in (A,B,pi,gamma,xi,joint,conditional):
        assert np.isfinite(a).all() and (a >= 0).all()
    rll, rg, rx, path, pair_err = reference(data, model)
    first_mask = np.ones(data.n, dtype=bool)
    first_mask[data.first] = False
    last_mask = np.ones(data.n, dtype=bool)
    last_mask[data.first+sizes-1] = False
    checks = {
        'Max transition row sum error': maxdiff(A.sum(1), 1.),
        'Max emission row sum error': maxdiff(B.sum(1), 1.),
        'Initial distribution sum error': maxdiff(pi.sum(), 1.),
        'Max local posterior row sum error': maxdiff(gamma.sum(1), 1.),
        'Neighbor joint fraction sum error': maxdiff(joint.sum(), 1.),
        'Max neighbor conditional row sum error': maxdiff(conditional.sum(1), 1.),
        'Total neighbor weight error vs. within-stream edge count': maxdiff(xi.sum(), total_pairs),
        'Max neighbor source marginal error vs. nonterminal posterior mass': maxdiff(xi.sum(1), g[last_mask].sum(0)),
        'Max neighbor destination marginal error vs. noninitial posterior mass': maxdiff(xi.sum(0), g[first_mask].sum(0)),
        'Max individual pair-to-position marginal error (independent decoder)': pair_err,
        'Max posterior difference vs. independent decoder': maxdiff(g, rg),
        'Max predictive log increment difference vs. independent decoder': maxdiff(ll, rll),
        'Max summed pair weight difference vs. independent decoder': maxdiff(xi, rx),
        'Objective error vs. final trace entry': maxdiff(ll.sum(), best_trace[-1,0]),
        'Objective error vs. sum of stream contributions': maxdiff(ll.sum(), sum(r[1]*r[2] for r in stream_rows)),
    }
    assert max(checks.values()) < 1e-8
    checks.update({'Max transition difference vs. one EM update': maxdiff(A, conditional),
                   'Max emission difference vs. one EM update': maxdiff(B, norm(emissions)),
                   'Max initial probability difference vs. one EM update': maxdiff(pi, norm(starts)),
                   'Largest downward objective step over reported runs': max(0., max(-np.diff(t[:,0]).min(initial=0.) for _,_,t in run_traces))})
    assert max(checks.values()) < 5e-4

    # Repeat the winning fit from its original initialization, not from the result.
    worker_init(xs, m)
    if best_run in {r for r,_,_ in first[k]}:
        tasks = sweep_tasks(k, first, 5, 105)
    else:
        tasks = refinement_tasks(k, first, fits)
    _, replay_model, replay_trace = train(next(t for t in tasks if t[1] == best_run))
    again = data.infer(replay_model)[1]
    _, _, _, order = align(g, again)
    checks['Seeded replay max parameter difference'] = max(maxdiff(a,b) for a,b in zip(model,permute(replay_model,order)))
    checks['Seeded replay max posterior difference'] = maxdiff(g, again[:,order])
    checks['Seeded replay max trace difference'] = maxdiff(best_trace, replay_trace)
    assert maxdiff(g, again[:,order]) < 1e-9
    assert np.array_equal(g.argmax(1), again[:,order].argmax(1))

    # Completely separate fit on the first five streams. Do not fit to or
    # update parameters on the held-out stream. Align rows on training data only.
    vdata = Streams(xs[:-1], m)
    dtest = Streams(xs[-1:], m)
    val = validation_scores(xs[-1:], m, validation_fits, horizons)
    train_model = validation_fits[k][0][1]
    *_, cols = align(vdata.infer(model)[1], vdata.infer(train_model)[1])
    train_model = permute(train_model, cols)
    gtest = dtest.infer(model)[1]
    test = dtest.infer(train_model)[1]
    same = (gtest.argmax(1) == test.argmax(1)).mean()
    test_overlap = 1-np.abs(gtest-test).sum(0)/(gtest+test).sum(0)

    make_figure(out, summary, k, names, xs, info, g, split, threshold)
    report = make_report(summary,k,split,plateau,threshold,checks,val,info,g,xi,names,alphabet,
                         lags,horizons,train_model,test,test_overlap,same,path,run_traces,total_pairs)
    (out/'report.md').write_text(report, encoding='utf-8')
    print(f'Wrote {out} with K={k}; best run {best_run}, log L {ll.sum():.6f}', flush=True)
    return k


def make_report(summary,k,split,plateau,threshold,checks,val,info,g,xi,names,alphabet,
                lags,horizons,train_model,test,test_overlap,test_agreement,path,runs,total_pairs):
    A,B,_ = info['model']
    pmax = g.max(1)
    label = g.argmax(1)
    bic_k = min(summary, key=lambda j: summary[j]['bic'])
    h1 = max(val, key=lambda j: val[j][0])
    switches = xi.sum()-xi.trace()
    replay_run = info['run']
    last_change = next(t[-1,1] for r,_,t in runs if r==replay_run)
    lns = [f'# {k} recurring regimes across {len(names)} streams', '',
           f'The data contain **{len(g):,} symbols** from a {B.shape[1]}-symbol alphabet. '
           'A categorical first-order hidden Markov model accounts for repeated symbol profiles and their persistence. '
           'The streams share one transition matrix and one emission matrix, but each starts anew from the fitted initial distribution. '
           'Maximum likelihood integrates over the state sequences; it does not fit to hard labels.', '',
           '## Resolution choice', '',
           f'**Use {k} rows.** Minimum BIC instead prefers {bic_k}; the best held-out one-step score on this particular split prefers {h1}. '
           'Those are useful comparisons, but neither criterion rewards a regime simply for being persistent, recurrent, '
           'and distinguishable by where it occurs in the stream.', '',
           f'At the high-count end, the median marginal gain across the last three increments is {plateau:.3f} nats per new parameter. '
           f'The descriptive screen requires a gain above {threshold:.3f} (1.20× that plateau) and a supported split, not a raw maximum of training fit. '
           'Both children must carry at least 2.5% overall posterior mass, win at least 1% of positions in each stream, '
           'and have mean dwell of at least two positions. Distinctness is an emission Jensen–Shannon divergence of at least 0.10 nats, '
           'or at least a 1.6× dwell ratio together with 0.25 total variation between exit destinations pooled onto the coarser rows. '
           'The more uncertain child must have posterior-weighted entropy at most 0.95 nats; '
           'median aligned overlap for the less reproducible child must be at least 0.55 among the other runs within 3 log-likelihood nats. '
           'These are practical resolution screens, not hypothesis tests.', '',
           'Using plateau multipliers of 1.10, 1.20 and 1.30 gives row counts '
           + ', '.join(str(select_granularity(summary, v)[0]) for v in (1.10,1.20,1.30)) + '.', '',
           '| Rows | Free values | Log L | Δ log L | Δ log L / Δ free values | BIC | Min soft mass | Min hard fraction | Mean entropy | Mean max weight |',
           '|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for j,s in summary.items():
        gains = f'{s["gain"]:.2f} | {s["gain_per"]:.3f}' if j>1 else '— | —'
        lns.append(f'| {j} | {s["count"]} | {s["objective"]:.2f} | {gains} | {s["bic"]:.2f} | '
                   f'{min(s["mass"]):.1%} | {min(s["hard"]):.1%} | {s["entropy"]:.3f} | {s["conf"]:.3f} |')
    lns += ['', 'To compare adjacent fits, each finer row is assigned to the coarser row with the greatest soft trajectory overlap. '
            'This diagnoses splits; adjacent models were fitted separately and are not required to be exactly nested. '
            'IDs in this table are local to each candidate, ordered by descending soft occupancy.', '',
            '| Rows | Coarse parent → finer pair | Smaller mass | Weakest within-stream hard fraction | Emission JS (nats) | Dwell ratio | Exit TV | Less stable child overlap |',
            '|---:|:---|---:|---:|---:|---:|---:|---:|']
    for j in sorted(summary):
        if j<max(2,bic_k+1):
            continue
        for c in summary[j]['splits']:
            rep = f'{c["child_repeat"]:.3f}' if np.isfinite(c['child_repeat']) else '—'
            lns.append(f'| {j} | {c["parent"]} → {c["a"]}, {c["b"]} | {c["min_mass"]:.1%} | {c["min_stream_hard"]:.1%} | '
                       f'{c["js"]:.3f} | {c["dwell_ratio"]:.2f} | {c["exit_tv"]:.3f} | {rep} |')
    lns += ['', 'A row overlap of 1 means identical posterior trajectories after alignment; the denominator is the sum '
            'of the two aligned rows’ masses. The split statistic is the median across near-optimal runs of the lower child overlap.', '']
    if k>2 and summary[k-1]['splits']:
        old = summary[k-1]
        c = old['splits'][0]
        def mode_desc(mod, row):
            return ', '.join(alphabet[i][1] for i in np.argsort(-mod.B[row])[:3])
        lns += [f'- **Why not just use fewer rows?** From {k-2} to {k-1} rows, an additional split gains {old["gain"]:.1f} nats. '
                f'Its two rows favor different symbols ({mode_desc(old["model"], c["a"])} versus {mode_desc(old["model"], c["b"])}), '
                f'carry at least {c["min_mass"]:.1%} of the posterior each, and differ by {c["js"]:.3f} nats in emission JS.']
    if split:
        a,b = split['a'],split['b']
        er = info['exit_profiles']
        da = max((j for j in range(k) if j != a), key=lambda j: er[a,j])
        db = max((j for j in range(k) if j != b), key=lambda j: er[b,j])
        lns += [f'- **What the final split preserves.** The {k-1}-row fit pools rows {a} and {b}, which both favor '
                f'{alphabet[int(np.argmax(B[a]))][1]} and have overlapping symbol profiles (JS {split["js"]:.3f}). '
                f'Row {a} lasts {info["dwell"][a]:.1f} positions on average and, conditional on a change, goes to row {da} '
                f'{er[a,da]:.1%} of the time. Row {b} lasts {info["dwell"][b]:.1f} positions and most often exits to row {db} '
                f'({er[b,db]:.1%} of exits). The expected counts are {xi[a,da]:.1f} for {a}→{da} and {xi[b,db]:.1f} for {b}→{db}. '
                f'Row {b} accounts for {info["mass"][b]:.1%} of all posterior mass and at least {min(info["streams"][:,b]):.1%} in each stream. '
                f'Its assignments are less certain than row {a}’s (row-weighted entropies {info["state_ent"][b]:.3f} vs. {info["state_ent"][a]:.3f} nats). '
                'Keeping both rows preserves that recurring difference in local order without pretending all boundaries are known.']
    if k<max(summary):
        increments = ', '.join(f'{j}: +{summary[j]["gain"]:.1f}' for j in range(k+1,max(summary)+1))
        finer = summary[k+1]
        ambiguities = ''
        if finer['splits'] and finer['stable']:
            c = finer['splits'][0]
            overlaps = np.array([min(z[c['a']],z[c['b']]) for _,_,_,_,z in finer['stable']])
            ambiguities = (f' For {k+1} rows the proposed split supports a smaller child ({c["min_mass"]:.1%} soft mass), '
                           f'and the worse child’s restart overlap ranges from {overlaps.min():.3f} to {overlaps.max():.3f} '
                           f'among {len(overlaps)} other fits within three nats.')
        lns += [f'- **Why stop here?** Finer fits improve the training objective ({increments} nats), '
                'but their gain per parameter is in the plateau range. Finer rows are not universally empty or uncertain; '
                'some produce plausible finer profiles, but a high-likelihood alternative may split the data differently.'
                + ambiguities]
    lns += ['', '## Selected-regime profiles', '',
            'The occupancy-weighted entropy uses the full posterior at every position, weighting a position by its probability of belonging to the row. '
            'Dwell is the mean of the fitted geometric run-length law; it is not estimated from hard label runs.', '',
            '| Row | Soft mass | Hard fraction | Min stream mass | Dwell | Row-weighted entropy | Top emissions (probability) | Most likely exit |',
            '|---:|---:|---:|---:|---:|---:|:---|:---|']
    for i in range(k):
        ems = ', '.join(f'{alphabet[j][1]} ({B[i,j]:.1%})' for j in np.argsort(-B[i])[:4])
        j = int(np.argmax(info['exit_profiles'][i]))
        lns.append(f'| {i} | {info["mass"][i]:.1%} | {info["hard"][i]:.1%} | {min(info["streams"][:,i]):.1%} | '
                   f'{info["dwell"][i]:.1f} | {info["state_ent"][i]:.3f} | {ems} | {j} ({info["exit_profiles"][i,j]:.1%}) |')
    lns += ['', f'Posterior mean of the largest position weight is {pmax.mean():.3f}; '
            f'{np.mean(pmax>=.9):.1%} of positions have a largest weight ≥0.90 and {info["low_conf"]:.1%} are below 0.60. '
            f'Posterior expected changes are {switches:.1f} out of {total_pairs:,} within-stream edges ({switches/total_pairs:.1%}). '
            f'Positionwise maximum-posterior labels and the separately decoded Viterbi path agree at {np.mean(label==path):.1%} of positions. '
            'The submitted labels are positionwise maxima: they minimize posterior expected position error, not whole-path error.', '',
            '## Observable ordering and held-out checks', '',
            'Observed symbol-pair frequencies are compared with model-implied pair probabilities using the fitted initial distribution '
            'and actual stream lengths. The independent baseline uses the empirical source and destination marginals. '
            'Entries are JS divergences in nats (smaller is closer); empirical finite-sample noise is included.', '',
            '| Rows | ' + ' | '.join(f'Lag {l}' for l in lags) + ' |',
            '|:---|' + '|'.join(['---:']*len(lags)) + '|',
            '| Independent | ' + ' | '.join(f'{v:.5f}' for v in info['independent_js']) + ' |']
    for j,s in summary.items():
        lns.append(f'| {j} | ' + ' | '.join(f'{v:.5f}' for v in s['lag_js']) + ' |')
    lns += ['', f'For forecasting, separately refit row counts 1–{max(val)} on the first {len(names)-1} streams from fresh starts, '
            f'then score only {names[-1]}. Horizon h conditions on its prefix through t−h and does not see the intervening symbols. '
            f'The same {len(test)-max(horizons):,} target positions are used at all horizons. Scores are mean log probabilities (larger is better). '
            'This is one held-out stream, not a cross-validated ranking or a significance test.', '',
            '| Rows | ' + ' | '.join(f'Horizon {h}' for h in horizons) + ' |',
            '|---:|' + '|'.join(['---:']*len(horizons)) + '|']
    for j,v in val.items():
        lns.append(f'| {j} | ' + ' | '.join(f'{x:.5f}' for x in v) + ' |')
    lns += ['', f'The restricted {k}-row model, aligned on training streams only, gives **{test_agreement:.1%}** hard-label agreement '
            f'with the submitted model on {names[-1]}. This comparison measures sensitivity to refitting, not label accuracy.']
    if split:
        a,b = split['a'],split['b']
        vals = 1/(1-np.diag(train_model.A))
        lns += [f'On that stream the split’s two trajectories have aligned overlaps of {test_overlap[a]:.3f} and {test_overlap[b]:.3f}. '
                f'In the restricted fit the corresponding dwell means are {vals[a]:.1f} and {vals[b]:.1f}; '
                f'their posterior masses on the excluded stream are {test[:,a].mean():.1%} and {test[:,b].mean():.1%}.']
    lns += ['', '## Reproducibility and numerical checks', '',
            f'The selected fit is run {replay_run} of {len(runs)} separate starts. '
            f'Its final log likelihood is {info["objective"]:.9f}; the final relative gain is {last_change:.3g}. '
            'Starts include independent random parameters, perturbed splits of the previous candidate, and independent perturbations '
            'of an incumbent near the elbow. The latter check the basin locally and are not independent replications of the data.']
    if info['stable']:
        vals = np.array([[s[2],s[3]] for s in info['stable']])
        lns += [f'Among the {len(vals)} other starts within three nats, matched marginal weight overlap '
                f'(1 minus mean per-position TV) ranges from {vals[:,0].min():.4f} to {vals[:,0].max():.4f}, '
                f'and hard agreement ranges from {vals[:,1].min():.1%} to {vals[:,1].max():.1%}. '
                'The lower end reflects likelihood-near alternatives, not random-seed irreproducibility.']
    lns += ['', '| Numerical check | Absolute error |', '|:---|---:|']
    lns += [f'| {s} | {x:.3e} |' for s,x in checks.items()]
    lns += ['', 'All distribution tables are finite and nonnegative. Row labels are integers ordered by posterior mass in the selected fit. '
            '`matrix_a.csv` is the from-row → to-row transition matrix, `matrix_b.csv` is the emission matrix, '
            'and `vector_a.csv` is the initial state distribution. The initial vector is estimated from only six starts, '
            'so it is not a measure of long-run prevalence.', '',
            '`local_weights.npy` contains full-stream smoothed posteriors in ascending `global_index` order. '
            '`neighbor_summary.csv` sums joint two-position posteriors only over adjacent positions of the same stream. '
            '`weight` is the expected raw edge count; `joint_fraction` divides by all edges; `conditional_value` divides by the expected source mass. '
            '`stream_diagnostics.csv` uses log predictive increments whose sum gives the stream log likelihood; '
            'its dominant fraction uses hard labels. `candidate_summary.csv` reports log likelihood, number of free simplex values, '
            'and BIC = −2 log L + p log(N). `fit_trace.csv` reports accepted outer iterations, with zero relative change for step zero.', '',
            'The scaled forward and backward passes are hand-implemented in NumPy. Block products give exact boundary messages, '
            'not independently reset chunks. EM updates each simplex from expected counts; a square-root-coordinate extrapolation '
            'is accepted only if it beats the corresponding plain EM updates. A separate unblocked forward/backward calculation '
            'checks likelihoods, position weights and aggregate neighbor weights. All initialization seeds are deterministic.', '',
            'The model assumes stationary parameters within streams, conditionally independent emissions, and geometric dwell by row. '
            'This is a reproducible resolution of the recurring patterns, not proof of a unique data-generating mechanism.', '']
    return '\n'.join(lns)


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', type=int, default=min(os.cpu_count() or 1,4), help='parallel fitting processes (default at most 4)')
    args = parser.parse_args()
    if args.workers < 1:
        parser.error('--workers must be positive')
    records, alphabet, xs, index, names = read_data()
    m = len(alphabet)
    first = sweep(xs, m, workers=args.workers)
    fits = refine(xs, m, first.copy(), workers=args.workers)
    validation = sweep(xs[:-1], m, workers=args.workers, max_k=13)
    publish(records, alphabet, xs, index, names, first, fits, validation)


if __name__ == '__main__':
    main()
