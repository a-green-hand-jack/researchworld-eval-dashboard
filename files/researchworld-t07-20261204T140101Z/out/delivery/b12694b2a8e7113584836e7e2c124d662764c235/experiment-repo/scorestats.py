"""Scorer definitions and conditional paired publisher-weight inference."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

from dataio import rng
from sampling import pair_indices

NEAR_TOL = 1.e-12
PRIMARY = ('audit_joint', 'gpirt_anchor')
ENDPOINTS = ('rmse', 'near_order_error')
MARGINS = np.array([.5, 2.])
FAIR = ('audit_joint','srs','stratified','correct_anchor','irt_anchor','pirt_anchor','gpirt_anchor',
        'pirt_srs','gpirt_srs','ridge_anchor','ridge_forward')


@dataclass
class Panel:
    regime: str
    benchmark: str
    budget: int
    fold: int
    totals: np.ndarray
    n_items: int
    source: np.ndarray
    target: np.ndarray
    name: np.ndarray
    group: np.ndarray
    publisher: np.ndarray
    pred: dict
    mechanism: dict
    design: dict
    cache: dict = field(default_factory=dict)

    def __post_init__(self):
        self.truth = self.totals / self.n_items
        self.ii, self.jj, self.n_pairs, self.exact_truth_ties, _ = pair_indices(self.totals, self.n_items)
        self.sign = np.sign(self.totals[self.ii] - self.totals[self.jj])
        self.n_draws = int(self.design['draws'])
        if not (np.array_equal(self.mechanism['pair_i'], self.ii) and np.array_equal(self.mechanism['pair_j'], self.jj)):
            raise ValueError('mechanism pair discrepancy')

    def predictions(self, method, draws):
        return self.pred[method][:draws]

    def scores(self, method, draws):
        return self.predictions(method, draws) - self.truth

    def near_losses(self, method, draws):
        """Twice the order loss: 0 correct, 1 numerically tied, 2 reversed."""
        key = ('near2', method, draws)
        if key not in self.cache:
            x = self.predictions(method, draws)
            change = x[:, self.ii] - x[:, self.jj]
            self.cache[key] = np.where(np.abs(change) <= NEAR_TOL, 1,
                                       np.where(change * self.sign > 0, 0, 2)).astype(np.uint8)
        return self.cache[key]


def read_npz(f):
    with np.load(f, allow_pickle=False) as data:
        return {k:data[k] for k in data.files}


def load_panel(path, bm, regime, budget, inventory):
    path = Path(path)
    mem = read_npz(path/'membership_truth.npz')
    target = mem['target_rows']
    local = [inventory[bm]['rows'][int(i)] for i in target]
    group_key = {'publisher':'publisher', 'name_random':'name', 'lineage':'lineage', 'row_random':'name',
                 'sibling_absent':'publisher', 'sibling_present':'publisher'}[regime]
    return Panel(regime=regime, benchmark=bm, budget=budget, fold=int(path.name[4:]), totals=mem['target_totals'],
                 n_items=int(mem['n_items']), source=mem['source_rows'], target=target,
                 name=np.array([r['name'] for r in local]), group=np.array([r[group_key] for r in local]),
                 publisher=np.array([r['publisher'] for r in local]),
                 pred=read_npz(path/f'b{budget}_predictions.npz'), mechanism=read_npz(path/f'b{budget}_mechanism.npz'),
                 design=json.loads((path/f'b{budget}_design.json').read_text()))


def ratio(num, den):
    num, den = np.broadcast_arrays(num, den)
    result = np.divide(num, den, out=np.full(num.shape, np.nan), where=den>0)
    return result[()] if result.ndim == 0 else result


def mean_or_nan(x, axis=None):
    x = np.asarray(x)
    return ratio(np.nansum(x, axis=axis), np.isfinite(x).sum(axis=axis))


def correlations(truth, prediction):
    """Within-panel/draw Spearman and Kendall tau-b; group numerical ties.

    Compare full-precision predictions, then group consecutive sorted scores
    separated by <= 1.e-12. This preserves ranks of algebraically identical
    scores after a shared floating-point additive shift without rounding scores.
    Integer truth totals define exact truth ties.
    """
    t = rankdata(truth)
    order = np.argsort(prediction, axis=1, kind='stable')
    s = np.take_along_axis(prediction, order, axis=1)
    bins = np.cumsum(np.c_[np.zeros(len(s), dtype=int), np.diff(s, axis=1) > NEAR_TOL], axis=1)
    inv = np.argsort(order, axis=1)
    labels = np.take_along_axis(bins, inv, axis=1)
    p = rankdata(labels, axis=1)
    t = t - t.mean()
    p = p - p.mean(axis=1, keepdims=True)
    rho = ratio(p @ t, np.linalg.norm(t) * np.linalg.norm(p, axis=1))
    ii, jj = np.triu_indices(len(t), k=1)
    a = np.sign(truth[ii] - truth[jj])
    b = np.sign(labels[:, ii] - labels[:, jj])
    tau = ratio(b @ a, np.sqrt(np.count_nonzero(a) * np.count_nonzero(b, axis=1)))
    return rho, tau


def endpoint_draw_values(panels, method, draws, *, drop='', leave_one=False):
    """Expected row squared errors and pair order losses; optionally jackknife draws."""
    mse_draw = np.zeros(draws)
    order_sum = np.zeros(draws)
    count_row = count_pair = count_panels = 0
    for p in panels:
        kept = p.group != drop if drop else np.ones(len(p.target), dtype=bool)
        pairs = kept[p.ii] & kept[p.jj]
        count_row += int(kept.sum())
        count_pair += int(pairs.sum())
        count_panels += bool(pairs.any())
        mse_draw += np.square(p.scores(method, draws)[:, kept]).sum(axis=1)
        order_sum += p.near_losses(method, draws)[:, pairs].sum(axis=1) / 2
    components = np.vstack([ratio(mse_draw, count_row), ratio(order_sum, count_pair)])
    if leave_one:
        components = (components.sum(axis=1, keepdims=True)-components) / (draws-1)
    else:
        components = components.mean(axis=1)
    components[0] = np.sqrt(components[0])
    return 100*components, (count_row, count_pair, count_panels)


def draw_averaged_contrast(by_benchmark, a, b, draws, drop='', leave_one=False):
    by_dataset = {}
    support = {}
    for bm, ps in by_benchmark.items():
        a_val, counts = endpoint_draw_values(ps, a, draws, drop=drop, leave_one=leave_one)
        b_val, counts_b = endpoint_draw_values(ps, b, draws, drop=drop, leave_one=leave_one)
        assert counts == counts_b
        by_dataset[bm] = a_val - b_val
        support[bm] = counts
    macro = mean_or_nan(list(by_dataset.values()), axis=0)
    return macro, by_dataset, support


def mc95(jackknife):
    d = jackknife.shape[-1]
    centered = jackknife - np.mean(jackknife, axis=-1, keepdims=True)
    return 1.96 * np.sqrt((d-1)/d * np.sum(centered**2, axis=-1))


def choose_draw_count(by_benchmark):
    available = min(p.n_draws for ps in by_benchmark.values() for p in ps)
    if available < 32:
        raise ValueError('primary analysis needs >=32 global draws')
    history = []
    for d in [x for x in (32,64,128,256) if x <= available]:
        macro, ds, _ = draw_averaged_contrast(by_benchmark, *PRIMARY, d, leave_one=True)
        half = mc95(macro)
        meets = np.isnan(half) | (half <= MARGINS/4)
        history.append(dict(draws=d, mc_half_pp=half, precision_met=meets))
        if meets.all():
            break
    return d, history, half, {bm:mc95(x) for bm,x in ds.items()}


def group_weighted_values(by_benchmark, methods, draws, *, n_boot, group_key, drop=''):
    """Group weighted values by dataset and macro; same-publisher pairs weight once."""
    groups = sorted({g for ps in by_benchmark.values() for p in ps for g in p.group})
    ng = len(groups)
    group_index = {g:i for i,g in enumerate(groups)}
    w = rng('cluster-weights', group_key).exponential(size=(n_boot, ng))
    if drop:
        w[:, group_index[drop]] = 0.
    estimates = {}
    for bm, ps in by_benchmark.items():
        row_group, pair_edge = [], []
        mses, near = {k: [] for k in methods}, {k: [] for k in methods}
        for p in ps:
            indices = np.array([group_index[x] for x in p.group])
            row_group.append(indices)
            i = np.minimum(indices[p.ii], indices[p.jj])
            j = np.maximum(indices[p.ii], indices[p.jj])
            pair_edge.append(i*ng+j)
            for name in methods:
                mses[name].append(np.square(p.scores(name, draws)).mean(axis=0))
                near[name].append(p.near_losses(name, draws).mean(axis=0) / 2)
        row_group = np.concatenate(row_group)
        row_weights = w @ np.bincount(row_group, minlength=ng)
        edges, edge_index = np.unique(np.concatenate(pair_edge), return_inverse=True)
        a, b = edges//ng, edges % ng
        edge_w = w[:, a] * np.where(a==b, 1., w[:, b])
        pair_weights = edge_w @ np.bincount(edge_index, minlength=len(edges))
        estimates[bm] = {}
        for k in methods:
            mse = ratio(w @ np.bincount(row_group, weights=np.concatenate(mses[k]), minlength=ng), row_weights)
            order = ratio(edge_w @ np.bincount(edge_index, weights=np.concatenate(near[k]), minlength=len(edges)), pair_weights)
            estimates[bm][k] = np.vstack([100*np.sqrt(mse), 100*order])
    if len(by_benchmark) > 1:
        estimates['MACRO'] = {k:mean_or_nan([d[k] for d in estimates.values()], axis=0) for k in methods}
    return estimates


def perturbation_interval(samples, quantiles):
    return np.array([np.quantile(v[np.isfinite(v)], quantiles) if np.isfinite(v).any() else [np.nan, np.nan]
                     for v in samples])


def category(lo, hi, margin):
    if not np.isfinite(lo) or not np.isfinite(hi):
        return 'undefined'
    if hi < -margin:
        return 'practical_benefit'
    if lo > margin:
        return 'practical_harm'
    if lo > -margin and hi < margin:
        return 'equivalence_at_margin'
    if hi < 0:
        return 'inconclusive_practical_but_favors_audit_at_zero'
    if lo > 0:
        return 'inconclusive_practical_but_favors_gpirt_at_zero'
    return 'inconclusive_direction_and_margin'


def primary_inference(by_benchmark, n_boot=4000):
    draws, history, mc, ds_mc = choose_draw_count(by_benchmark)
    p0, _, _ = draw_averaged_contrast(by_benchmark, *PRIMARY, draws)
    fixed_draws, fixed_draws_by_ds = realized_contrast(by_benchmark, *PRIMARY, draws)
    largest = sorted(((sum((p.group == g).sum() for ps in by_benchmark.values() for p in ps), g)
                     for g in {g for ps in by_benchmark.values() for p in ps for g in p.group}),
                     key=lambda item: (-item[0], item[1]))
    deletion_rows = []
    for n, g in largest:
        point, _, support = draw_averaged_contrast(by_benchmark, *PRIMARY, draws, drop=g)
        deletion_rows.append(dict(publisher=g, archived_row_appearances=int(n), rmse_pp=point[0],
                                  near_order_error_pp=point[1], change_rmse_pp=point[0]-p0[0],
                                  change_near_order_error_pp=point[1]-p0[1], n_rows=sum(x[0] for x in support.values()),
                                  n_pairs=sum(x[1] for x in support.values()), n_near_panels=sum(x[2] for x in support.values()),
                                  near_benchmarks=';'.join(k for k,v in support.items() if v[1])))
    def influential(k):
        return max(deletion_rows, key=lambda e: abs(e[k]) if np.isfinite(e[k]) else -np.inf)['publisher']
    groups = {'largest':largest[0][1], 'most_influential_rmse':influential('change_rmse_pp'),
              'most_influential_near_order_error':influential('change_near_order_error_pp')}

    def assessment(drop):
        macro, cases, support = draw_averaged_contrast(by_benchmark, *PRIMARY, draws, drop=drop)
        if drop:
            jack, js, _ = draw_averaged_contrast(by_benchmark, *PRIMARY, draws, drop=drop, leave_one=True)
            halfs = {k:mc95(v) for k,v in js.items()}
            halfs['MACRO'] = mc95(jack)
        else:
            halfs = {**ds_mc, 'MACRO':mc}
        bootstrap = group_weighted_values(by_benchmark, PRIMARY, draws, n_boot=n_boot, group_key='publisher-primary', drop=drop)
        cases['MACRO'] = macro
        support['MACRO'] = tuple(sum(x[i] for x in support.values()) for i in range(3))
        lines = []
        for bm, c in cases.items():
            ci = perturbation_interval(bootstrap[bm][PRIMARY[0]] - bootstrap[bm][PRIMARY[1]], (.0125,.9875))
            if drop and bm != 'MACRO':
                continue
            for j, endpoint in enumerate(ENDPOINTS):
                lo, hi = ci[j]
                half = halfs[bm][j]
                r = fixed_draws if bm == 'MACRO' else fixed_draws_by_ds[bm]
                dspread = np.quantile(r[j], [.025,.5,.975]) if not drop and np.isfinite(r[j]).any() else [np.nan]*3
                lines.append(dict(benchmark=bm, endpoint=endpoint, draws=draws, estimate_pp=c[j], lo_pp=lo, hi_pp=hi,
                                  mc_half_pp=half, expanded_lo_pp=lo-half, expanded_hi_pp=hi+half, margin_pp=MARGINS[j],
                                  decision=category(lo-half,hi+half,MARGINS[j]) if bm=='MACRO' else '',
                                  n_rows=support[bm][0], n_pairs=support[bm][1], n_near_panels=support[bm][2],
                                  n_panels=sum(len(ps) for ps in by_benchmark.values()) if bm=='MACRO' else len(by_benchmark[bm]),
                                  near_benchmarks=';'.join(k for k,v in support.items() if k!='MACRO' and v[1]) if bm=='MACRO' else (bm if support[bm][1] else ''),
                                  realized_p025_pp=dspread[0], realized_median_pp=dspread[1], realized_p975_pp=dspread[2],
                                  excluded_publisher=drop))
        return lines

    rows = assessment('')
    reduced = {name:assessment(name) for name in sorted(set(groups.values()))}
    return dict(draws=draws, generated_draws=min(p.n_draws for ps in by_benchmark.values() for p in ps),
                primary_methods=PRIMARY, n_group_weights=n_boot, precision_history=history, rows=rows,
                deletion_publisher=groups, deletion_assessments=reduced), deletion_rows


def realized_contrast(by_benchmark, a, b, draws):
    results = {}
    for bm, ps in by_benchmark.items():
        vals = []
        for method in (a,b):
            ms = np.zeros(draws)
            nl = np.zeros(draws)
            nr = npair = 0
            for p in ps:
                ms += np.square(p.scores(method,draws)).sum(axis=1)
                nl += p.near_losses(method,draws).sum(axis=1)/2
                nr += len(p.target)
                npair += p.n_pairs
            vals.append(100*np.vstack([np.sqrt(ratio(ms,nr)), ratio(nl,npair)]))
        results[bm] = vals[0]-vals[1]
    return mean_or_nan(list(results.values()),axis=0), results