"""Reconstruct categorical regimes with a NumPy HMM. See results/design.md."""
import argparse
import csv
import itertools
import json
import os
from pathlib import Path

# Small GEMMs dominate; parallelize at the independent-restart level instead.
for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[variable] = '1'

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.optimize import linear_sum_assignment
from scipy.special import xlogy, rel_entr


ROOT = Path(__file__).resolve().parent
COUNTS = tuple(range(1, 15))
LOCKED_ID = 'seq_05'
SEED = 87161
TOL = 1e-9
MAX_EM = 1000
BLOCK = 48


def write_csv(path, headings, rows):
    with path.open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(headings)
        writer.writerows(rows)


def load_data():
    with (ROOT / 'data/metadata.json').open() as f:
        metadata = json.load(f)
    with (ROOT / 'data/sequences.csv').open(newline='') as f:
        records = sorted(csv.DictReader(f), key=lambda r: int(r['global_index']))
    alphabet = sorted((int(a['symbol']), a['label']) for a in metadata['alphabet'])
    lookup = {s: i for i, (s, _) in enumerate(alphabet)}
    assert len(records) == metadata['n_total_observations']
    assert len({int(r['global_index']) for r in records}) == len(records)
    grouped = {}
    for i, r in enumerate(records):
        assert r['symbol_label'] == alphabet[lookup[int(r['symbol'])]][1]
        grouped.setdefault(r['sequence_id'], []).append((int(r['position']), i))
    ids, indices, streams = [], [], []
    for sid, pairs in grouped.items():
        ordered = sorted(pairs)
        assert [p for p, _ in ordered] == list(range(len(pairs)))
        ids.append(sid)
        indices.append(np.array([i for _, i in ordered]))
        streams.append(np.array([lookup[int(records[i]['symbol'])] for i in indices[-1]]))
    return records, alphabet, ids, indices, streams


def normalize(a):
    a = np.maximum(a, 1e-15)  # floating-point floor only, no statistical penalty
    return a / a.sum(axis=-1, keepdims=True)


class Blocked:
    """Exact scaled FB, with batched updates across disjoint blocks of a stream.

    A block transfer is a product of A diag(b_x); at a true stream start,
    replace A with I (the incoming vector is pi). Pad with identity transfers.
    Block products propagate normalized boundary messages. Inside blocks,
    likelihood and sufficient statistics use position-specific normalizers.
    """
    def __init__(self, streams, m, block=BLOCK):
        self.streams, self.m, self.block = streams, m, block
        parts = [[x[i:i+block] for i in range(0, len(x), block)] for x in streams]
        lengths = np.array([len(p) for p in parts])
        self.first = np.r_[0, np.cumsum(lengths)[:-1]]
        self.last = np.cumsum(lengths) - 1
        self.layers = [self.first[lengths > t] + t for t in range(lengths.max())]
        self.sym = np.full((block, lengths.sum()), m, dtype=int)
        for j, x in enumerate(itertools.chain.from_iterable(parts)):
            self.sym[:len(x), j] = x
        self.valid = self.sym < m
        self.pairs = self.valid.copy()
        self.pairs[0, self.first] = False
        self.flat_sym = self.sym[self.valid]
        self.n = len(self.flat_sym)

    def unpack(self, values):
        return [values[:, i:j+1].swapaxes(0, 1).reshape((-1,) + values.shape[2:])[:len(x)]
                for x, i, j in zip(self.streams, self.first, self.last)]

    def evaluate(self, a, b, pi, detail=False):
        k = len(a)
        if k == 1:
            c = np.r_[b[0], 1.][self.sym]
            obj = np.log(c).sum()
            return (obj, self.unpack(np.ones((*c.shape, 1))), self.unpack(np.log(c)),
                    np.array([[self.pairs.sum()]], float)) if detail else (
                        obj, a, normalize(np.bincount(self.flat_sym, minlength=self.m)[None, :]), pi)
        e = np.r_[b.T, np.ones((1, k))][self.sym]
        # Compute all block transfer matrices up to independent positive scalars.
        prod = a * e[0, :, None, :]
        prod[self.first] = np.eye(k) * e[0, self.first, None, :]
        for t in range(1, self.block):
            updated = (prod @ a) * e[t, :, None, :]
            prod = np.where(self.valid[t, :, None, None], updated, prod)
            if t % 8 == 0:
                prod /= prod.sum(axis=(1, 2), keepdims=True)
        # Prior filter at each block entrance; solve block boundary recurrences.
        entrance = np.empty((prod.shape[0], k))
        entrance[self.first] = pi
        for here, there in zip(self.layers[:-1], self.layers[1:]):
            idx = there - 1
            msg = np.einsum('bi,bij->bj', entrance[idx], prod[idx])
            entrance[there] = msg / msg.sum(axis=1, keepdims=True)
        suffix = np.ones_like(entrance)
        for here in self.layers[:0:-1]:
            msg = np.einsum('bij,bj->bi', prod[here], suffix[here])
            suffix[here - 1] = msg / msg.sum(axis=1, keepdims=True)
        alpha = np.empty((self.block+1, *entrance.shape))
        alpha[0] = entrance
        c = np.ones(self.sym.shape)
        for t in range(self.block):
            left = alpha[t]
            msg = left @ a
            if t == 0:
                msg[self.first] = pi
            msg *= e[t]
            c[t] = msg.sum(axis=1)
            alpha[t+1] = np.where(self.valid[t, :, None], msg / c[t, :, None], left)
        c[~self.valid] = 1.
        log_c = np.log(c)
        obj = log_c.sum()
        beta = suffix / np.einsum('bi,bi->b', alpha[-1], suffix)[:, None]
        right = np.empty_like(e)
        gamma = np.empty_like(e)
        for t in range(self.block-1, -1, -1):
            gamma[t] = alpha[t+1] * beta
            right[t] = e[t] * beta / c[t, :, None]
            beta = np.where(self.valid[t, :, None], right[t] @ a.T, beta)
        pair = a * (alpha[:-1][self.pairs].T @ right[self.pairs])
        if detail:
            return obj, self.unpack(gamma), self.unpack(log_c), pair
        emit = np.stack([np.bincount(self.flat_sym, weights=w, minlength=self.m)
                         for w in gamma[self.valid].T])
        return obj, normalize(pair), normalize(emit), normalize(gamma[0, self.first].sum(axis=0))


def reference(streams, model, smooth=True):
    """Standalone chronological replay (no block machinery or counts shortcut)."""
    a, b, pi = model
    weights, scores = [], []
    joint = np.zeros(a.shape)
    for x in streams:
        f = np.zeros((len(x), len(pi)))
        c = np.empty(len(x))
        for t, s in enumerate(x):
            f[t] = (pi if t == 0 else f[t-1] @ a) * b[:, s]
            c[t] = f[t].sum()
            f[t] /= c[t]
        scores.append(np.log(c))
        if smooth:
            g = f.copy()
            beta = np.ones(len(pi))
            for t in range(len(x)-1, 0, -1):
                z = b[:, x[t]] * beta / c[t]
                joint += f[t-1, :, None] * a * z[None, :]
                beta = a @ z
                g[t-1] = f[t-1] * beta
            weights.append(g)
    return sum(v.sum() for v in scores), weights, scores, joint


def check_toy():
    a = np.array([[.95, .05], [.2, .8]])
    b = np.array([[.7, .3], [.48, .52]])
    p = np.array([.4, .6])
    streams = [np.array(s) for s in ([0, 1, 1, 0, 0], [1, 0, 1])]
    obj, gs, _, j = Blocked(streams, 2, block=2).evaluate(a, b, p, detail=True)
    r_obj, r_j, r_gs = 0., np.zeros((2, 2)), []
    for x in streams:
        g, pairs, total = np.zeros((len(x), 2)), np.zeros((2, 2)), 0.
        for z in itertools.product(range(2), repeat=len(x)):
            w = p[z[0]] * b[z[0], x[0]]
            for t in range(1, len(x)):
                w *= a[z[t-1], z[t]] * b[z[t], x[t]]
            total += w
            g[np.arange(len(x)), z] += w
            for i, l in zip(z[:-1], z[1:]):
                pairs[i, l] += w
        r_obj += np.log(total)
        r_j += pairs / total
        r_gs.append(g / total)
    np.testing.assert_allclose(obj, r_obj, atol=1e-13, rtol=0)
    np.testing.assert_allclose(j, r_j, atol=1e-13, rtol=0)
    np.testing.assert_allclose(np.vstack(gs), np.vstack(r_gs), atol=1e-13, rtol=0)
    assert np.max(abs(j - sum(g[:-1].T @ g[1:] for g in gs))) > .1


def cluster_init(streams, m, k, rng, length):
    # Histograms of local context; no windows span streams. Use clusters only as starts.
    x = np.concatenate(streams)
    freq = normalize(np.bincount(x, minlength=m).astype(float))
    features = np.vstack([uniform_filter1d(np.eye(m)[s], size=length, axis=0, mode='nearest')
                          for s in streams]) / freq**.32
    centers = [features[rng.integers(len(x))]]
    d = np.full(len(x), np.inf)
    for _ in range(1, k):
        d = np.minimum(d, ((features - centers[-1])**2).sum(axis=1))
        centers.append(features[rng.choice(len(x), p=d/d.sum())])
    centers = np.asarray(centers)
    for _ in range(20):
        ds = ((features[:, None, :] - centers[None, :, :])**2).sum(axis=2)
        labels = ds.argmin(axis=1)
        new = np.stack([features[labels == j].mean(axis=0) if np.any(labels == j)
                        else features[rng.integers(len(x))] for j in range(k)])
        if np.array_equal(new, centers):
            break
        centers = new
    counts_b = np.bincount(m * labels + x, minlength=k*m).reshape(k, m)
    starts = np.r_[0, np.cumsum([len(s) for s in streams])[:-1]]
    ok = np.ones(len(x)-1, dtype=bool)
    ok[starts[1:] - 1] = False
    counts_a = np.bincount((k*labels[:-1] + labels[1:])[ok], minlength=k*k).reshape(k, k)
    return (normalize(counts_a + 4. + 7.*np.eye(k)), normalize(counts_b + 1.),
            normalize(np.bincount(labels[starts], minlength=k) + 1.))


def split_init(model, row, rng, mode):
    a, b, pi = model
    k = len(a)
    src = np.r_[np.arange(k), row]
    out = a[src][:, src]
    out[:, [row, k]] *= .5
    # Break both emission and routing symmetries; try splits with varied persistence.
    out *= np.exp(rng.normal(0, .4, size=out.shape))
    if mode % 2 == 0:
        out[k, k] *= 2.
        out[row, row] *= 2.
    else:
        out[k, k] *= .3
    emit = b[src].copy()
    perturb = rng.normal(0., 1.2, size=b.shape[1])
    emit[row] *= np.exp(-perturb)
    emit[k] *= np.exp(perturb)
    start = pi[src].copy()
    start[[row, k]] *= .5
    return normalize(out), normalize(emit), normalize(start)


@dataclass
class Fit:
    run: int
    kind: str
    model: tuple
    trace: list

    @property
    def objective(self):
        return self.trace[-1][1]


def fit_one(args):
    streams, m, k, seed_group, r, kind, payload, max_em = args
    rng = np.random.default_rng(np.random.SeedSequence([SEED, seed_group, k, r]))
    evaluator = Blocked(streams, m)
    if k == 1:
        model = np.ones((1, 1)), normalize(np.bincount(np.concatenate(streams), minlength=m)[None, :]), np.ones(1)
    elif kind == 'context':
        model = cluster_init(streams, m, k, rng, payload)
    elif kind == 'split':
        model = split_init(*payload, rng, r)
    elif kind in ('transfer', 'merge'):
        a, b, pi = payload
        model = normalize(a + 1e-6), normalize(b + 1e-6), normalize(pi + 1e-3)
    else:
        a = rng.gamma(.9, 1., (k, k))
        a[np.diag_indices(k)] += rng.uniform(k/2, 6*k, size=k)
        freq = normalize(np.bincount(np.concatenate(streams), minlength=m))
        b = freq * rng.lognormal(0., 1.4, size=(k, m))
        model = normalize(a), normalize(b), normalize(rng.uniform(.5, 1.5, size=k))
    trace = []
    for step in range(1 if k == 1 else max_em+1):
        obj, *updated = evaluator.evaluate(*model)
        change = (obj - trace[-1][1]) / abs(trace[-1][1]) if trace else 0.
        if trace and change < -1e-12:
            raise RuntimeError(f'EM decrease {change:.3g} at {k=}, {r=}, {step=}')
        trace.append((step, float(obj), float(change)))
        if step > 4 and change <= TOL or step == max_em or k == 1:
            break
        model = tuple(updated)
    return Fit(r, kind, model, trace)


def canonical(model):
    a, b, pi = model
    # Rows with the same modal symbol are ordered by its probability, then by id.
    ix = np.lexsort((np.arange(len(a)), -b.max(axis=1), b.argmax(axis=1)))
    return a[ix][:, ix], b[ix], pi[ix]


def tv(p, q):
    return np.abs(p-q).sum(axis=-1)*.5


def js_distance(p, q):
    middle = (p+q)/2.
    return np.sqrt(np.maximum(0, (rel_entr(p, middle)+rel_entr(q, middle)).sum(axis=-1)/2.))


def compare_fits(evaluator, fits):
    fits = sorted(fits, key=lambda f: (-f.objective, f.run))
    best = fits[0]
    a, b, pi = canonical(best.model)
    obj, by_stream, _, pairs = evaluator.evaluate(a, b, pi, True)
    g = np.vstack(by_stream)
    k, n = len(a), len(g)
    h = g.argmax(axis=1)
    soft = g.mean(axis=0)
    hard = np.bincount(h, minlength=k)/n
    entropy = -xlogy(g, g).sum(axis=1)
    usage = np.array([np.bincount(s.argmax(axis=1), minlength=k)/len(s) for s in by_stream])
    # Forward and reverse conditional distributions: compare emissions and local routing.
    qnext = normalize(pairs)
    qprev = normalize(pairs.T)
    emitted_js = js_distance(b[:, None], b[None, :])
    if k > 1:
        i, j = np.triu_indices(k, 1)
        closest = np.argmin(emitted_js[i, j]); l, r = i[closest], j[closest]
        # Transition routing after combining the two states: does their relationship
        # with the rest still differ? Distinguishes duplicate rows from aliases.
        grouped = np.eye(k)
        grouped[r, r] = 0.
        grouped[r, l] = 1.
        closest_pair = (int(l), int(r), float(emitted_js[l, r]), float(tv(qnext[l]@grouped, qnext[r]@grouped)),
                        float(tv(qprev[l]@grouped, qprev[r]@grouped)), float(tv((qnext@b)[l], (qnext@b)[r])))
    else:
        closest_pair = None
    stability = []
    for f in fits:
        aa, bb, pp = f.model
        _, other, _, _ = evaluator.evaluate(aa, bb, pp, True)
        other = np.vstack(other)
        # Align rows by maximum normalized soft overlap (cosine similarity).
        sim = (g.T @ other) / np.outer(np.linalg.norm(g, axis=0), np.linalg.norm(other, axis=0))
        _, perm = linear_sum_assignment(-sim)
        other = other[:, perm]
        stability.append((f.run, f.kind, float(obj-f.objective), float(np.mean(h == other.argmax(axis=1))),
                          float(tv(g, other).mean()), float(tv(b, bb[perm]).max()), len(f.trace)-1))
    return dict(k=k, objective=float(obj), df=k*(k-1)+k*(evaluator.m-1)+k-1,
                bic=float(-2*obj+(k*(k-1)+k*(evaluator.m-1)+k-1)*np.log(n)),
                soft=soft, hard=hard, usage=usage, entropy=float(entropy.mean()),
                entropy_norm=float(entropy.mean()/np.log(k)) if k > 1 else 0.,
                confidence=float(g.max(axis=1).mean()), under_70=float(np.mean(g.max(axis=1) < .7)),
                closest=closest_pair, stability=stability, modal=b.argmax(axis=1),
                model=(a, b, pi), pair=pairs, best_run=best.run)


def merge_starts(higher, limit):
    a, b, pi = higher['model']
    mass, joint = higher['soft'], higher['pair']
    k = len(a)
    qprev = normalize(joint.T)
    merges = []
    for i, j in itertools.combinations(range(k), 2):
        groups = np.delete(np.eye(k), j, axis=1)
        groups[j, i] = 1.
        da = tv(a[i] @ groups, a[j] @ groups)
        dp = tv(qprev[i] @ groups, qprev[j] @ groups)
        occupancy = mass[i]*mass[j]/(mass[i]+mass[j])
        loss_proxy = occupancy*(js_distance(b[i], b[j])**2 + .25*(da**2+dp**2))
        a_merge = normalize(groups.T @ joint @ groups + 1e-7)
        b_merge = normalize(groups.T @ (b*mass[:, None]) + 1e-8)
        p_merge = normalize(pi @ groups)
        merges.append((loss_proxy, i, j, (a_merge, b_merge, p_merge)))
    return [v[-1] for v in sorted(merges, key=lambda v: v[:3])[:limit]]


def print_fit(seed_group, result, phase):
    k = result['k']
    with np.printoptions(precision=3, suppress=True):
        print(f'{seed_group=} {phase} {k=:2d} ll={result["objective"]:.4f} bic={result["bic"]:.3f} '
              f'soft={result["soft"]} hard={result["hard"]} H={result["entropy"]:.3f} '
              f'closest={result["closest"]} modal={result["modal"]} '
              f'obj gaps={[round(t[2], 2) for t in result["stability"]]}', flush=True)


def sweep(pool, streams, m, seed_group, previous_sweep=None, quick=False):
    evaluator = Blocked(streams, m)
    results, all_fits = {}, {}
    for k in COUNTS:
        starts = [('context', x) for x in (9, 17, 31)] + [('random', None)]
        if previous_sweep is not None:
            starts.append(('transfer', previous_sweep[k]['model']))
        if k > 1:
            previous = results[k-1]
            large = np.argsort(-previous['soft'])
            if quick:
                large = large[:2]
            else:
                large = large[:6]
            for row in large:
                starts.append(('split', (previous['model'], int(row))))
        else:
            starts = [('iid', None)]
        if quick and k > 1:
            starts = [starts[0], starts[1], *starts[4:]]
        jobs = [(streams, m, k, seed_group, r, kind, p, 350 if quick else MAX_EM)
                for r, (kind, p) in enumerate(starts)]
        fits = list(pool.map(fit_one, jobs))
        result = compare_fits(evaluator, fits)
        results[k], all_fits[k] = result, fits
        print_fit(seed_group, result, 'forward')
    if not quick:
        for k in reversed(COUNTS[1:-1]):
            extra = merge_starts(results[k+1], 4)
            start_id = len(all_fits[k])
            jobs = [(streams, m, k, seed_group, start_id+i, 'merge', p, MAX_EM) for i, p in enumerate(extra)]
            all_fits[k].extend(pool.map(fit_one, jobs))
            results[k] = compare_fits(evaluator, all_fits[k])
            print_fit(seed_group, results[k], 'reverse')
    return results, all_fits


def split_contrasts(lower, higher, evaluator):
    """Map fine rows to coarse rows by posterior overlap, then compare siblings."""
    _, h, _, _ = evaluator.evaluate(*higher['model'], detail=True)
    _, l, _, _ = evaluator.evaluate(*lower['model'], detail=True)
    h, l = np.vstack(h), np.vstack(l)
    overlaps = h.T @ l / h.sum(axis=0)[:, None]
    parent = overlaps.argmax(axis=1)
    groups = np.eye(lower['k'])[parent]
    a, b, _ = higher['model']
    qprev = normalize(higher['pair'].T)
    contrasts = []
    for i, j in itertools.combinations(range(len(a)), 2):
        if parent[i] != parent[j]:
            continue
        mass = h[:, i]+h[:, j]
        certainty = np.dot(mass, np.maximum(h[:, i], h[:, j])/mass) / mass.sum()
        contrasts.append((int(i), int(j), int(parent[i]), float(overlaps[i, parent[i]]),
                          float(overlaps[j, parent[j]]), float(js_distance(b[i], b[j])),
                          float(tv((a@b)[i], (a@b)[j])), float(tv((a@groups)[i], (a@groups)[j])),
                          float(tv((qprev@groups)[i], (qprev@groups)[j])), float(certainty)))
    return contrasts


def select_granularity(dev, evaluator):
    """A descriptive resolution decision on development streams, not a significance test."""
    changes = {}
    siblings = {}
    for k in COUNTS[1:]:
        prev, row = dev[k-1], dev[k]
        delta = row['objective']-prev['objective']
        changes[k] = delta, delta/(row['df']-prev['df'])
        siblings[k] = split_contrasts(prev, row, evaluator)

    def eligible(k, gain_floor, mass_floor):
        row = dev[k]
        return (changes[k][1] >= gain_floor
                and min(row['hard'].min(), row['soft'].min()) >= mass_floor
                and row['usage'].min() >= .01
                and any(min(ol, oh) >= .55 and certainty >= .8
                        and (js >= .2 or max(fwd, back) >= .15)
                        for _, _, _, ol, oh, js, _, fwd, back, certainty in siblings[k]))

    # These are operating cutoffs from inspection of the development profile; they
    # do not follow from a chi-square test (overfitted HMMs are not regular models).
    k = max([1, *(j for j in changes if eligible(j, .80, .03))])
    y = dev[k]
    stronger = max(siblings[k], key=lambda row: min(row[3], row[4])*row[5]*row[-1])
    i, j, parent, ol, oh, js, obs_tv, fwd, back, conf = stronger
    higher = [z for z in COUNTS if z > k]
    b = y['model'][1]
    modal = [int(np.argmax(b[z])) for z in (i, j)]
    tail_gains = ', '.join(f'{z} rows: {changes[z][0]:.1f} nats ({changes[z][1]:.2f}/free value)' for z in higher)
    tail_usage = ', '.join(f'{z} rows: {dev[z]["hard"].min():.1%}' for z in higher)
    stable = [r for r in y['stability'][1:] if r[2] < 1.]
    sensitivity = {max([1, *(j for j in changes if eligible(j, g, m))])
                   for g in (.75, .80, .85) for m in (.025, .030, .0325)}
    rationale = [
        f'- **What coarser fits lose.** From {k-1} to {k} rows, development log likelihood rises by '
        f'{changes[k][0]:.1f} nats ({changes[k][1]:.2f} per added free value). Development rows {i} '
        f'and {j} are chiefly absorbed by row {parent} of the coarser fit (soft overlaps '
        f'{ol:.1%} and {oh:.1%}). They favor symbols {modal[0]} and {modal[1]}, with '
        f'emission JS distance {js:.3f}, next-symbol TV {obs_tv:.3f}, and mean within-pair posterior certainty '
        f'{conf:.3f}. They account for {y["hard"][i]:.1%} and {y["hard"][j]:.1%} of all argmax labels '
        f'on development data. The split keeps two recurring symbol profiles, not just a few unusual points.',
        f'- **Why stop here.** Later gains flatten ({tail_gains}). The smallest hard shares are '
        f'{tail_usage}; at {k} rows the least-used row has {y["hard"].min():.1%} hard usage overall '
        f'and every row reaches at least {y["usage"].min():.1%} in every development stream. '
        f'Mean posterior entropy at {k-1}, {k}, and {k+1} rows is '
        f'{dev[k-1]["entropy"]:.3f}, {y["entropy"]:.3f}, and {dev[k+1]["entropy"]:.3f}, respectively. '
        'Lower entropy alone would reward merging, and a smaller extra row can be confident without resolving '
        'a widely recurring ambiguity. Near-best finer solutions can exchange which profile is subdivided: '
        f'at {k+1} rows the next-best run is {dev[k+1]["stability"][1][2]:.2f} nats behind with '
        f'{dev[k+1]["stability"][1][3]:.1%} aligned label agreement. '
        + (f'An alternative {k}-row fit within one nat agrees at {min(r[3] for r in stable):.1%}; '
           if stable else f'No second {k}-row fit finished within one nat; ')
        + 'there is still uncertainty across different local optima.',
        '- **Operating rule.** On the development profile, retain the highest count with a materially '
        'occupied and resolved split: gain at least 0.80 nats per added free value, each row at least 3% '
        'soft and hard usage pooled and 1% hard in each stream, and evidence for splitting a coarse row '
        '(each overlap ≥0.55, pair certainty ≥0.80, and emission JS ≥0.20 or pooled routing TV ≥0.15). '
        'These are descriptive cutoffs after inspecting the development profile, not hypothesis tests. '
        f'Varying the gain floor from 0.75 to 0.85 and pooled usage from 2.5% to 3.25% '
        f'gave counts {", ".join(map(str, sorted(sensitivity)))} on the tested grid.',
    ]
    return k, rationale


def repeat_rates(x, lags):
    return [np.mean(x[:-lag] == x[lag:], axis=-1) for lag in lags] if x.ndim == 1 else [
        np.mean(x[:, :-lag] == x[:, lag:], axis=1) for lag in lags]


def simulate(model, n, reps, rng):
    a, b, pi = (np.cumsum(v, axis=-1) for v in model)
    a[:, -1] = b[:, -1] = pi[-1] = 1.
    z = np.sum(rng.random((reps, 1)) > pi, axis=1)
    x = np.empty((reps, n), dtype=int)
    for t in range(n):
        x[:, t] = np.sum(rng.random((reps, 1)) > b[z], axis=1)
        if t < n-1:
            z = np.sum(rng.random((reps, 1)) > a[z], axis=1)
    return x


def locked_check(development, chosen, locked, m):
    rng = np.random.default_rng(SEED+1111)
    alternatives = sorted({1, min(development, key=lambda k: development[k]['bic']),
                           chosen, *(k for k in (chosen-1, chosen+1, chosen+2) if k in development)})
    scores = [(k, reference([locked], development[k]['model'], False)[0]/len(locked)) for k in alternatives]
    model = development[chosen]['model']
    lags = [1, 2, 5, 10, 20, 40]
    shuffled = [rng.permutation(locked) for _ in range(64)]
    _, _, logs, _ = Blocked(shuffled, m).evaluate(*model, detail=True)
    shuf_scores = np.quantile([x.mean() for x in logs], [.05, .5, .95])
    observed = repeat_rates(locked, lags)
    shuf = np.quantile(repeat_rates(np.stack(shuffled), lags), [.05, .5, .95], axis=1).T
    sims = simulate(model, len(locked), 512, rng)
    pred = np.quantile(repeat_rates(sims, lags), [.05, .5, .95], axis=1).T
    return scores, shuf_scores, list(zip(lags, observed, pred, shuf))


HEADERS = {
    'candidate_summary': 'candidate,n_free_values,objective,criterion,chosen',
    'matrix_a': 'row,column,value',
    'matrix_b': 'row,symbol,symbol_label,value',
    'vector_a': 'row,value',
    'fit_trace': 'run,step,objective,relative_change',
    'neighbor_summary': 'row,column,weight,joint_fraction,conditional_value',
    'local_assignments': 'sequence_id,position,global_index,label',
    'stream_diagnostics': 'sequence_id,n_positions,mean_objective,weight_entropy_mean,dominant_label_fraction',
}


def write_outputs(out, data, development, comparison, fits, chosen, rationale, validation):
    records, alphabet, ids, indices, streams = data
    selected = comparison[chosen]
    a, b, pi = selected['model']
    k = len(a)
    evaluator = Blocked(streams, len(alphabet))
    obj, per_stream, logs, pair = evaluator.evaluate(a, b, pi, detail=True)
    weights = np.empty((len(records), k))
    for ix, g in zip(indices, per_stream):
        weights[ix] = g
    labels = weights.argmax(axis=1)
    positions = list(range(k))
    cells = list(itertools.product(positions, repeat=2))
    edges = len(records)-len(ids)
    conditional = pair / pair.sum(axis=1, keepdims=True)
    output = {
        'candidate_summary': [(j, d['df'], d['objective'], d['bic'], int(j == chosen))
                              for j, d in comparison.items()],
        'matrix_a': [(i, j, a[i, j]) for i, j in cells],
        'matrix_b': [(i, s, label, b[i, j]) for i in positions for j, (s, label) in enumerate(alphabet)],
        'vector_a': [(i, pi[i]) for i in positions],
        'fit_trace': [(f.run, *entry) for f in sorted(fits, key=lambda f: f.run) for entry in f.trace],
        'neighbor_summary': [(i, j, pair[i, j], pair[i, j]/edges, conditional[i, j]) for i, j in cells],
        'local_assignments': [(r['sequence_id'], r['position'], r['global_index'], z)
                              for r, z in zip(records, labels)],
        'stream_diagnostics': [(sid, len(ix), log.mean(), -xlogy(g, g).sum(axis=1).mean(),
                                np.bincount(labels[ix], minlength=k).max()/len(ix))
                               for sid, ix, g, log in zip(ids, indices, per_stream, logs)],
    }
    for name, entries in output.items():
        write_csv(out/f'{name}.csv', HEADERS[name].split(','), entries)
    np.save(out/'local_weights.npy', weights, allow_pickle=False)
    make_plot(out, comparison, selected, weights, ids, indices, labels, alphabet)
    checks = verify(out, data)
    print('Artifact verification:', json.dumps(checks, sort_keys=True), flush=True)
    write_report(out, data, development, comparison, fits, chosen, rationale, validation, checks, evaluator)


def max_abs(v):
    return float(np.max(np.abs(v)))


def verify(out, data):
    records, alphabet, ids, indices, streams = data
    loaded = {}
    for name, header in HEADERS.items():
        with (out/f'{name}.csv').open(newline='') as f:
            reader = csv.DictReader(f)
            assert reader.fieldnames == header.split(',')
            loaded[name] = list(reader)
    candidates = loaded['candidate_summary']
    chosen, = [r for r in candidates if int(r['chosen']) == 1]
    k = int(chosen['candidate'])
    assert [int(r['candidate']) for r in candidates] == list(COUNTS)
    for r in candidates:
        size = int(r['candidate'])
        df = size*(size-1)+size*(len(alphabet)-1)+size-1
        assert int(r['chosen']) in (0, 1) and int(r['n_free_values']) == df
        assert abs(float(r['criterion']) - (-2*float(r['objective'])+df*np.log(len(records)))) < 1e-9
    m = len(alphabet)
    a, b, pi = np.full((k, k), np.nan), np.full((k, m), np.nan), np.full(k, np.nan)
    for r in loaded['matrix_a']:
        i, j = int(r['row']), int(r['column'])
        assert np.isnan(a[i, j]) and 0 <= i < k and 0 <= j < k
        a[i, j] = float(r['value'])
    symbol_map = {s: i for i, (s, _) in enumerate(alphabet)}
    for r in loaded['matrix_b']:
        i, j = int(r['row']), symbol_map[int(r['symbol'])]
        assert np.isnan(b[i, j]) and 0 <= i < k and r['symbol_label'] == alphabet[j][1]
        b[i, j] = float(r['value'])
    for r in loaded['vector_a']:
        i = int(r['row'])
        assert np.isnan(pi[i]) and 0 <= i < k
        pi[i] = float(r['value'])
    g = np.load(out/'local_weights.npy', allow_pickle=False)
    assert g.shape == (len(records), k) and g.dtype.kind == 'f'
    j, joint, cond = [np.full((k, k), np.nan) for _ in range(3)]
    for r in loaded['neighbor_summary']:
        i, l = int(r['row']), int(r['column'])
        assert 0 <= i < k and 0 <= l < k and np.isnan(j[i, l])
        j[i, l], joint[i, l], cond[i, l] = [float(r[s]) for s in ('weight', 'joint_fraction', 'conditional_value')]
    for v in (a, b, pi, g, j, joint, cond):
        assert np.isfinite(v).all() and (v >= 0).all()
    norm_errors = {name: max_abs(arr.sum(axis=-1)-1.)
                   for name, arr in [('A', a), ('B', b), ('pi', pi), ('weights', g),
                                     ('neighbor conditional', cond), ('neighbor joint', joint.ravel())]}
    assert max(norm_errors.values()) < 1e-10
    labels = g.argmax(axis=1)
    for r, s, z in zip(loaded['local_assignments'], records, labels, strict=True):
        assert all(r[v] == s[v] for v in ('sequence_id', 'position', 'global_index'))
        assert int(r['label']) == z
    ll, g_replay, log_replay, pair_replay = reference(streams, (a, b, pi))
    assert abs(ll-float(chosen['objective'])) < 1e-8
    smooth_error = max(max_abs(g[ix]-r) for ix, r in zip(indices, g_replay))
    mismatch = sum(int(np.sum(r.argmax(axis=1) != labels[ix])) for ix, r in zip(indices, g_replay))
    assert smooth_error < 1e-10 and mismatch == 0
    edges = sum(len(x)-1 for x in streams)
    # Each pair contributes its left and right marginals, except at real endpoints.
    from_weights = sum(g[ix[:-1]].sum(axis=0) for ix in indices)
    to_weights = sum(g[ix[1:]].sum(axis=0) for ix in indices)
    pairing_errors = {
        'pair replay max abs': max_abs(j-pair_replay),
        'pair mass abs error': abs(float(j.sum())-edges),
        'pair endpoint marginals max abs': max(max_abs(j.sum(axis=1)-from_weights), max_abs(j.sum(axis=0)-to_weights)),
        'pair fractions max abs': max_abs(joint-j/edges),
        'pair conditional max abs': max_abs(cond-j/j.sum(axis=1, keepdims=True)),
    }
    assert max(pairing_errors.values()) < 1e-8
    stream_errors = []
    for row, sid, ix, gg, log in zip(loaded['stream_diagnostics'], ids, indices, g_replay, log_replay, strict=True):
        assert row['sequence_id'] == sid and int(row['n_positions']) == len(ix)
        stream_errors.extend([abs(float(row['mean_objective'])-sum(log)/len(log)),
                              abs(float(row['weight_entropy_mean'])+xlogy(gg, gg).sum()/len(ix)),
                              abs(float(row['dominant_label_fraction'])-np.bincount(labels[ix]).max()/len(ix))])
    assert max(stream_errors) < 1e-10
    by_run = {}
    for row in loaded['fit_trace']:
        by_run.setdefault(int(row['run']), []).append(row)
    endings = []
    last_changes = []
    for run, trace in by_run.items():
        assert [int(v['step']) for v in trace] == list(range(len(trace)))
        obj = np.array([float(v['objective']) for v in trace])
        rel = np.array([float(v['relative_change']) for v in trace])
        assert np.isfinite(obj).all() and np.isfinite(rel).all()
        assert np.min(rel) >= -1e-12
        assert max_abs(rel-np.r_[0., np.diff(obj)/np.abs(obj[:-1])]) < 1e-13
        endings.append(obj[-1]); last_changes.append(rel[-1])
    winner = int(np.argmax(endings))
    assert abs(endings[winner]-ll) < 1e-8
    es = np.zeros((m, k))
    for x, gg in zip(streams, g_replay):
        np.add.at(es, x, gg)
    new_pi = normalize(np.array([gg[0] for gg in g_replay]).sum(axis=0))
    assert (out/'diagnostics.png').stat().st_size > 1000
    return dict(normalization=norm_errors, **pairing_errors,
                **{'trajectory replay max abs': smooth_error, 'likelihood replay abs error': abs(ll-float(chosen['objective'])),
                   'stream metrics max abs': max(stream_errors), 'positions replayed': len(records), 'within-stream pairs': edges,
                   'label mismatch count': mismatch,
                   'A fixed-point max abs': max_abs(a-normalize(pair_replay)),
                   'B fixed-point max abs': max_abs(b-normalize(es.T)), 'pi fixed-point max abs': max_abs(pi-new_pi),
                   'winner final relative gain': float(last_changes[winner]),
                   'trace restarts': len(by_run)})


def make_plot(out, comparison, selected, weights, ids, indices, labels, alphabet):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    k = selected['k']
    a, b, _ = selected['model']
    ks = np.array(list(comparison))
    objectives = np.array([d['objective'] for d in comparison.values()])
    dfs = np.array([d['df'] for d in comparison.values()])
    bics = np.array([d['bic'] for d in comparison.values()])
    fig, axes = plt.subplots(3, 2, figsize=(14, 11), layout='constrained')
    for ax, xs, ys, ylab, subtitle in [
        (axes[0, 0], ks[1:], np.diff(objectives)/np.diff(dfs), 'nats / added free value', 'Marginal fit gains'),
        (axes[0, 1], ks, bics - bics.min(), 'BIC above minimum', 'Compactness reference (not the selection rule)'),
    ]:
        ax.plot(xs, ys, 'o-', color='#296280', markersize=4)
        ax.axvline(k, color='#aa553b', linestyle='--', label=f'{k} rows selected')
        ax.set(title=subtitle, xlabel='Row count', ylabel=ylab, xticks=ks)
        ax.legend()
    for ax, matrix, title, ylabel, xlabel in [
        (axes[1, 0], a, 'Latent transitions A', 'Previous row', 'Next row'),
        (axes[1, 1], b, 'Categorical emission probabilities B', 'Row', 'Symbol number'),
    ]:
        im = ax.imshow(matrix, aspect='auto', cmap='viridis', vmin=0)
        ax.set(title=title, xlabel=xlabel, ylabel=ylabel, yticks=np.arange(k))
        ax.set_xticks(np.arange(matrix.shape[1])[::1 if matrix.shape[1] == k else 2])
        fig.colorbar(im, ax=ax, shrink=.8)
    n_show = min(320, len(indices[0]))
    im = axes[2, 0].imshow(weights[indices[0][:n_show]].T, aspect='auto', cmap='magma', vmin=0, vmax=1,
                           interpolation='nearest')
    axes[2, 0].set(title=f'{ids[0]}: first {n_show} smoothed assignments', xlabel='Within-stream position', ylabel='Row', yticks=np.arange(k))
    fig.colorbar(im, ax=axes[2, 0], shrink=.8)
    ix = np.arange(k)
    axes[2, 1].bar(ix-.19, weights.mean(axis=0), .38, label='Posterior mass', color='#296280')
    axes[2, 1].bar(ix+.19, np.bincount(labels, minlength=k)/len(labels), .38, label='Argmax share', color='#d38e56')
    axes[2, 1].set(title='Regime usage', xlabel='Row', ylabel='Fraction of positions', xticks=ix)
    axes[2, 1].legend()
    fig.suptitle(f'Recurring order in {len(weights):,} categorical observations', fontsize=15)
    fig.savefig(out/'diagnostics.png', dpi=140)
    plt.close(fig)


def write_report(out, data, development, comparison, fits, k, rationale, validation, checks, evaluator):
    _, alphabet, ids, _, streams = data
    selected = comparison[k]
    a, b, _ = selected['model']
    symbol_names = [label for _, label in alphabet]
    bmin = min(comparison, key=lambda j: comparison[j]['bic'])
    nearest = selected['closest']
    lines = [
        '# Recurring regimes in the categorical streams', '',
        f'**Selected: {k} latent rows.** A first-order categorical hidden Markov model uses '
        f'one transition matrix and one emission matrix shared across the {len(ids)} streams. '
        'It starts afresh at each stream boundary.', '',
        '## Selection and sensitivity', '',
        f'The row count was chosen on the {len(ids)-1} development streams, leaving **{LOCKED_ID}** untouched '
        'for the independent check below. All candidates were then fitted for comparison on all six streams. '
        f'Full-data BIC alone would choose **{bmin}** rows. BIC is a compactness reference, not a test for the '
        'presence of a recurring regime, and the likelihood is a descriptive fit measure, not a penalty or an out-of-sample score.', '',
        *rationale, '',
        'The table gives the best fits found (not certified global maxima). H is mean posterior entropy in nats; '
        'hard usage is the fraction with that row as pointwise argmax. Gains are relative to the preceding '
        'row count; gains/free value use the change in the nominal simplex parameter count.', '',
        '| Rows | Dev. log L | Dev. gain | Full log L | Full gain | Full gain/free | Full BIC | Min. soft / hard | Mean H | Mean max. weight |',
        '|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|',
    ]
    for j in COUNTS:
        d = comparison[j]
        dg = development[j]['objective']-development[j-1]['objective'] if j > 1 else np.nan
        gain = d['objective']-comparison[j-1]['objective'] if j > 1 else np.nan
        ratio = gain/(d['df']-comparison[j-1]['df']) if j > 1 else np.nan
        gains = [f'{v:.2f}' if np.isfinite(v) else '–' for v in (dg, gain, ratio)]
        lines.append(f"| {j}{' ✓' if j == k else ''} | {development[j]['objective']:.2f} | {gains[0]} | "
                     f"{d['objective']:.2f} | {gains[1]} | {gains[2]} | {d['bic']:.2f} | "
                     f"{d['soft'].min():.1%} / {d['hard'].min():.1%} | {d['entropy']:.3f} | {d['confidence']:.3f} |")
    lines += ['', '### What changes near the selected granularity', '',
              'Fine rows are paired when they both map to the same coarse row by normalized soft overlap. '
              'Emission contrast is square-root Jensen–Shannon divergence (natural logs); next-symbol TV '
              'compares the predicted next observed symbol `A @ B`. For routing TV, all fine rows that '
              'map to the same coarse row are pooled before comparing backward and forward latent routing. '
              'Pair certainty is the mean larger probability after normalizing to the two fine rows, '
              'weighted by their summed posterior mass.', '',
              '| Coarse → fine | Fine rows | Hard usage | Parent overlap | Emission JS distance | Next-symbol TV | Forward / backward routing TV | Pair certainty |',
              '|---|---|---|---|---:|---:|---:|---:|']
    for coarse, fine in [(k-1, k), (k, k+1), (k, k+2)]:
        if coarse not in comparison or fine not in comparison:
            continue
        h = comparison[fine]['hard']
        for i, j, parent, ol, or_, js, stv, dtv, ptv, certainty in split_contrasts(comparison[coarse], comparison[fine], evaluator):
            lines.append(f'| {coarse} → {fine} (parent {parent}) | {i}, {j} | {h[i]:.1%}, {h[j]:.1%} '
                         f'| {ol:.1%}, {or_:.1%} | {js:.3f} | {stv:.3f} | {dtv:.3f} / {ptv:.3f} | {certainty:.3f} |')
    lines += ['', '## The submitted regimes', '',
              f'Mean largest posterior weight: **{selected["confidence"]:.3f}**; '
              f'largest weight below 0.70 at **{selected["under_70"]:.1%}** of positions. '
              'Low confidence reflects overlapping emissions and uncertainty around switches; '
              'the weights retain ambiguity that hard labels discard.', '',
              '| Row | Top three emitted symbols (probability) | Soft mass | Hard use | Hard use by stream (min–max) | P(stay) | Mean dwell¹ | Strongest exit² |',
              '|---:|---|---:|---:|---:|---:|---:|---|']
    for i in range(k):
        symbols = ', '.join(f'{symbol_names[j]} ({b[i,j]:.2f})' for j in np.argsort(-b[i])[:3])
        exit_row = np.argmax(np.where(np.arange(k) != i, a[i], -1))
        lines.append(f'| {i} | {symbols} | {selected["soft"][i]:.1%} | {selected["hard"][i]:.1%} '
                     f'| {selected["usage"][:, i].min():.1%}–{selected["usage"][:, i].max():.1%} '
                     f'| {a[i,i]:.3f} | {1/(1-a[i,i]):.1f} | {exit_row} ({a[i,exit_row]:.3f}) |')
    lines += ['', '¹ `1/(1-A[i,i])`, model-implied positions (not lengths of decoded argmax episodes). '
              '² Most likely other row on the next step, with its unconditional transition probability.', '']
    if nearest:
        i, j, js, f, p, s = nearest
        lines += [f'Even the closest emission pair ({i}, {j}) has emission JS distance **{js:.3f}** and '
                  f'next-symbol TV **{s:.3f}**. Its forward and backward routing TVs with the two rows pooled '
                  f'are {f:.3f} and {p:.3f}; identical modal symbols need not imply interchangeable rows.', '']
    lines += ['### Stability across seeded starts', '',
              'Each run solves the chosen row-count model from its own initialization. Assignments are '
              'aligned with a Hungarian match on cosine similarity between posterior columns. Low-fit solutions '
              'are shown as well as the near-optimal basin; agreement is not averaged across unrelated optima.', '',
              '| Run | Initialization | Steps | Log L deficit | Label agreement | Mean posterior TV | Largest emission TV |',
              '|---:|---|---:|---:|---:|---:|---:|']
    for run, kind, gap, acc, avg_tv, e_tv, nsteps in selected['stability']:
        lines.append(f'| {run} | {kind} | {nsteps} | {max(0., gap):.5f} | {acc:.2%} | {avg_tv:.5f} | {e_tv:.5f} |')
    dev = development[k]
    lines += ['', f'On development data, {sum(v[2] < 1. for v in dev["stability"])} of '
              f'{len(dev["stability"])} starts finish within one nat of the best fit for this row count. '
              'A common initialization path or successful label alignment is not evidence of global identifiability.', '',
              f'## Locked stream: {LOCKED_ID}', '',
              'These checks use the five-stream fits, not the submitted six-stream refit. Mean log score '
              'is a chain-rule likelihood, not a second independent test. The separate repeat check uses '
              '512 simulated sequences of the same length from the frozen selected model and 64 within-stream '
              'shuffles preserving the full symbol counts. Intervals are 5th–95th percentiles, pointwise '
              '(not simultaneous), without parameter-estimation uncertainty.', '',
              '| Rows | Mean log score (nats/position, higher is better) |', '|---:|---:|']
    scores, shuffle_score, repeats = validation
    for j, score in scores:
        lines.append(f'| {j} | {score:.5f} |')
    best_score_k, best_score = max(scores, key=lambda pair: pair[1])
    selected_score = dict(scores)[k]
    lines += ['', f'Best checked score is at {best_score_k} rows. The selected count is '
              f'{best_score-selected_score:.5f} nats/position behind it; the choice is about resolution, '
              'not winning a prediction comparison.', '',
              f'For the selected model, shuffling gives median {shuffle_score[1]:.5f} '
              f'and a 5–95% range [{shuffle_score[0]:.5f}, {shuffle_score[2]:.5f}] nats/position.', '',
              '| Lag | Observed same-symbol rate | Simulated HMM: median [5%, 95%] | Shuffled: median [5%, 95%] |',
              '|---:|---:|---:|---:|']
    for lag, y, ph, sh in repeats:
        lines.append(f'| {lag} | {y:.4f} | {ph[1]:.4f} [{ph[0]:.4f}, {ph[2]:.4f}] | '
                     f'{sh[1]:.4f} [{sh[0]:.4f}, {sh[2]:.4f}] |')
    outside = [str(lag) for lag, y, ph, _ in repeats if not ph[0] <= y <= ph[2]]
    above_shuffle = [str(lag) for lag, y, _, sh in repeats if y > sh[2]]
    lines += ['', 'Observed repeats exceed the shuffled 95th percentile at lags ' + ', '.join(above_shuffle) + '. '
              'Outside the HMM simulation band: ' + (', '.join(outside) if outside else 'none at the tested lags') + '. '
              'These summaries do not establish that conditional independence of emissions or geometric '
              'durations hold exactly. The common start distribution is especially weakly informed (six starts).', '',
              '## Numerical verification and replay', '',
              'The fitter uses scaled and blocked forward/backward recurrences and EM. A two-stream exhaustive '
              'enumeration test discriminates exact pair posteriors from products of adjacent marginals. '
              'After writing the files, a separate chronological implementation reloads the parameters and '
              'replays every position without using the optimizer’s block code.', '',
              '| Check | Result |', '|---|---:|']
    for label, value in checks.items():
        if isinstance(value, dict):
            for name, err in value.items():
                lines.append(f'| Normalization max abs error: {name} | {err:.3e} |')
        else:
            lines.append(f'| {label} | {value if isinstance(value, int) else format(value, ".3e")} |')
    lines += ['', 'Neighbor weights sum to the number of within-stream adjacent pairs; out- and in-marginals '
              'match sums of position weights with last and first positions excluded, respectively. '
              'Label rule is pointwise argmax (lowest row on ties), in ascending `global_index` order. '
              'Row IDs use ascending modal symbol, breaking ties by descending modal probability.', '',
              'The exact CSV metric definitions are in `design.md`. Refit with '
              '`/opt/task-env/bin/python analysis.py --out results` (fixed seeds, four restart workers by default). '
              'Replay without refitting with `/opt/task-env/bin/python analysis.py --out results --verify-only`.', '']
    (out/'report.md').write_text('\n'.join(lines), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT/'results')
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--pilot', action='store_true', help='Development-only short sweep, no output artifacts')
    parser.add_argument('--verify-only', action='store_true', help='Reload and replay an existing result')
    args = parser.parse_args()
    check_toy()
    data = load_data()
    _, alphabet, ids, _, streams = data
    if args.verify_only:
        print(json.dumps(verify(args.out, data), sort_keys=True, indent=2))
        return
    m = len(alphabet)
    dev = [x for i, x in zip(ids, streams) if i != LOCKED_ID]
    locked, = [x for i, x in zip(ids, streams) if i == LOCKED_ID]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        development, _ = sweep(pool, dev, m, 0, quick=args.pilot)
        if args.pilot:
            return
        chosen, rationale = select_granularity(development, Blocked(dev, m))
        validation = locked_check(development, chosen, locked, m)
        comparison, fits = sweep(pool, streams, m, 1, previous_sweep=development)
    args.out.mkdir(parents=True, exist_ok=True)
    write_outputs(args.out, data, development, comparison, fits[chosen], chosen, rationale, validation)


if __name__ == '__main__':
    main()
