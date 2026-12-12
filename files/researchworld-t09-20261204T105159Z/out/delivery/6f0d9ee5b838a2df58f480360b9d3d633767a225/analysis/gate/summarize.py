"""Produce uncertainty-aware, analysis-level tables directly from fresh per-draw shards."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from .config import (CORE, CURVATURE, KNOT, N_BOOT, PHASE, SENSITIVITY,
                     factual_for, ht_reference_status, methods_for, panel, rng)
from .simulate import Z95


FITTED = ('dim', 'affine', 'quadratic', 'boost', 'map_oracle', 'slope_oracle')
LOW_VALID = 20


def wilson(successes, trials):
    if not trials:
        return np.nan, np.nan
    p = successes/trials
    k = Z95**2/trials
    mid = (p+k/2)/(1+k)
    h = (Z95/(1+k))*np.sqrt((p*(1-p)+k/4)/trials)
    return max(0., mid-h), min(1., mid+h)


def reduce_ratio(x, y):
    with np.errstate(invalid='ignore', divide='ignore'):
        return np.where(y > 0, x/y, np.nan)


def interval(boot):
    boot = boot[np.isfinite(boot)]
    return np.quantile(boot, [.025, .975]) if len(boot) >= .99*N_BOOT else (np.nan, np.nan)


class Ledger:
    def __init__(self, spec, n):
        self.spec, self.n = spec, n
        self.data, self.masks, self.ci_tasks, self.rates = [], {}, [], [],
        self.tables, self.panel_boot = defaultdict(list), []

    def raw(self, v):
        v = np.asarray(v, dtype=float)
        assert len(v) == self.n and np.isfinite(v).all()
        self.data.append(v)
        return len(self.data)-1

    def mask(self, ok):
        key = ok.tobytes()
        if key not in self.masks:
            self.masks[key] = self.raw(ok)
        return self.masks[key]

    def mean(self, v):
        v = np.asarray(v, dtype=float)
        ok = np.isfinite(v)
        return self.raw(np.where(ok, v, 0.)), self.mask(ok), int(ok.sum())

    def _row(self, table, keys, n_valid, **extra):
        row = dict(graph=self.spec.name, **keys, estimate=np.nan, lo=np.nan, hi=np.nan,
                   n_valid=n_valid, n_total=self.n, **extra)
        self.tables[table].append(row)
        return row

    def task(self, table, keys, n_valid, fn, eligible, **extra):
        row = self._row(table, keys, n_valid, **extra)
        self.ci_tasks.append((row, fn, eligible, table))
        return row

    def metric(self, table, keys, x, **extra):
        i, j, count = self.mean(x)
        return self.task(table, keys, count, lambda A: reduce_ratio(A[:, i], A[:, j]), count >= LOW_VALID, **extra)

    def rate(self, table, keys, flag, **extra):
        flag = np.asarray(flag, dtype=float)
        valid = int(np.isfinite(flag).sum())
        yes = int(np.nansum(flag))
        row = self._row(table, keys, valid, n_positive=yes, **extra)
        if valid:
            row['estimate'] = yes/valid
        row['lo'], row['hi'] = wilson(yes, valid)
        i, j, _ = self.mean(flag)
        self.rates.append((row, i, j, table))
        return row

    def difference(self, table, keys, x, y, conditional='joint', rate=False, **extra):
        x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
        joint = np.isfinite(x) & np.isfinite(y)
        n_joint = int(joint.sum())
        if conditional == 'joint':
            x, y = np.where(joint, x, np.nan), np.where(joint, y, np.nan)
        i, j, n1 = self.mean(x)
        k, l, n0 = self.mean(y)
        row = self.task(table, keys, n_joint, lambda A: reduce_ratio(A[:, i], A[:, j])-reduce_ratio(A[:, k], A[:, l]),
                        min(n1, n0) >= LOW_VALID, condition=conditional, n_left=n1, n_right=n0, **extra)
        # A degenerate paired-rate bootstrap on an all-equal sample is not evidence of zero uncertainty.
        if rate and n_joint >= LOW_VALID and n1 == n0 == n_joint and np.all(x[joint] == y[joint]):
            h = wilson(0, n_joint)[1]
            row['boundary_h'] = h
        return row

    def risk(self, keys, error, tail):
        error = np.asarray(error, dtype=float)
        se = error**2
        valid = np.isfinite(error)
        n = int(valid.sum())
        self.rate('risk', dict(keys, metric='success'), valid, tail=tail)
        i, j, _ = self.mean(error)
        k, _, _ = self.mean(se)
        self.task('risk', dict(keys, metric='bias'), n, lambda A: reduce_ratio(A[:, i], A[:, j]), n >= LOW_VALID, tail=tail)
        self.task('risk', dict(keys, metric='mse'), n, lambda A: reduce_ratio(A[:, k], A[:, j]), n >= LOW_VALID, tail=tail)
        self.task('risk', dict(keys, metric='rmse'), n, lambda A: np.sqrt(reduce_ratio(A[:, k], A[:, j])), n >= LOW_VALID, tail=tail)
        self.task('risk', dict(keys, metric='error_sd'), n,
                  lambda A: np.sqrt(np.maximum(0., reduce_ratio(A[:, k], A[:, j])-reduce_ratio(A[:, i], A[:, j])**2)
                                    * reduce_ratio(A[:, j], np.where(A[:, j] > 1, A[:, j]-1, np.nan))),
                  n >= LOW_VALID, tail=tail)
        for p, name in ((.5, 'median_abs_error'), (.9, 'p90_abs_error')):
            row = self._row('risk', dict(keys, metric=name), n, tail=tail)
            if n:
                row['estimate'] = np.quantile(np.abs(error[valid]), p)

    def finish(self):
        X = np.ascontiguousarray(np.column_stack(self.data))
        R, K = N_BOOT, X.shape[1]
        boot = np.empty((R, K))
        gen = rng(PHASE['bootstrap'], self.spec.idx)
        probs = np.full(self.n, 1/self.n)
        for i in range(0, R, 128):
            m = min(128, R-i)
            boot[i:i+m] = gen.multinomial(self.n, probs, size=m).astype(float) @ X
        point = X.sum(axis=0, keepdims=True)
        for row, fn, eligible, table in self.ci_tasks:
            row['estimate'] = fn(point)[0]
            if eligible:
                bs = fn(boot)
                row['lo'], row['hi'] = interval(bs)
                if 'boundary_h' in row:
                    h = row.pop('boundary_h')
                    row.update(lo=-h, hi=h)
                else:
                    self._panel_data(table, row, bs)
        for row, i, j, table in self.rates:
            # Preserve per-graph Wilson intervals. Do not claim precision from bootstrap-degenerate 0/1 rates.
            if row['n_valid'] >= LOW_VALID and row['estimate'] not in (0., 1.):
                self._panel_data(table, row, reduce_ratio(boot[:, i], boot[:, j]))
        return self.tables, self.panel_boot

    def _panel_data(self, table, row, bs):
        if self.spec.family not in ('sbm', 'ba') or not np.isfinite(row['lo']):
            return
        if table not in ('contrasts', 'sensitivity', 'geometry', 'calibration', 'risk'):
            return
        metric = row.get('metric', '')
        if metric.endswith('success') or metric in ('bias', 'mse', 'rmse', 'coverage', 'E_U', 'E_T2', 'E_upper_mse', 'mse_delta', 'mse_calibration_delta', 'factual_mse'):
            self.panel_boot.append((table, row, bs))


def make_geometry(ledger, G):
    geom_metrics = {'E_U': lambda g: g.U, 'E_T2': lambda g: g['T']**2,
                    'E_upper_mse': lambda g: g.upper_mse, 'E_gap_lower': lambda g: g.gap_lower_mse,
                    'E_residual_lower': lambda g: g.residual_lower_mse,
                    'E_B': lambda g: g.B, 'E_B_gap': lambda g: g.B_gap,
                    'mean_q': lambda g: g.q_mean, 'mean_max_q': lambda g: g.max_q,
                    'snipe1_realized_offset_mse': lambda g: g.snipe1_conditional_offset_mse,
                    'snipe3_realized_offset_mse': lambda g: g.snipe3_conditional_offset_mse}
    for design, g in G.items():
        key = dict(design=design)
        ledger.rate('geometry', dict(key, metric='affine_success'), g.U.notna())
        for metric, f in geom_metrics.items():
            ledger.metric('geometry', dict(key, metric=metric), f(g))
        for a in (0, 1):
            ledger.metric('geometry', dict(key, metric=f'mean_full{a}'), g[f'full{a}'])
            ledger.metric('geometry', dict(key, metric=f'mean_q_max{a}'), g[f'q_max{a}'])
            ledger.rate('geometry', dict(key, metric=f'zero_full{a}'), g[f'full{a}'] == 0)
            ledger.rate('geometry', dict(key, metric=f'empty_arm{a}'), g[f'n{a}'] == 0)
        ledger.rate('geometry', dict(key, metric='zero_full_both'), (g.full0 == 0) & (g.full1 == 0))
        ledger.rate('geometry', dict(key, metric='both_have_full'), (g.full0 > 0) & (g.full1 > 0))
    for other in ('shuffled', 'node'):
        pair = ('aligned', other)
        g1, g0 = [G[d] for d in pair]
        key = dict(contrast=f'aligned-minus-{other}', response='geometry', method='affine')
        ledger.difference('contrasts', dict(key, metric='success'), g1.U.notna(), g0.U.notna(), 'all', rate=True)
        gs1 = g1.U.notna() & g0.U.notna()
        ledger.rate('contrasts', dict(key, metric='intersection_success', condition='all'), gs1)
        for k, f in geom_metrics.items():
            for cond in ('own', 'joint'):
                ledger.difference('contrasts', dict(key, metric=k), f(g1), f(g0), cond)
        for design, g in G.items():
            if other == 'node':
                continue  # absolute curves once; comparison against node is a separate design contrast
            u, t = g.U.to_numpy(), g['T'].to_numpy()**2
            iu, ic, n = ledger.mean(u)
            it, _, _ = ledger.mean(t)
            for r in SENSITIVITY:
                ledger.task('sensitivity', dict(design=design, contrast='', metric='mse', ratio=r, condition='own'), n,
                            lambda A, r=r, iu=iu, it=it, ic=ic: reduce_ratio(A[:, iu]+r*r*A[:, it], A[:, ic]), n >= LOW_VALID)
        for cond in ('own', 'joint'):
            U = [g.U.to_numpy() for g in (g1, g0)]
            T = [g['T'].to_numpy()**2 for g in (g1, g0)]
            if cond == 'joint':
                U = [np.where(gs1, u, np.nan) for u in U]
                T = [np.where(gs1, t, np.nan) for t in T]
            (i1, c1, n1), (i0, c0, n0) = [ledger.mean(x) for x in U]
            (t1, _, _), (t0, _, _) = [ledger.mean(x) for x in T]
            fn_du = lambda A, i1=i1, c1=c1, i0=i0, c0=c0: reduce_ratio(A[:, i1], A[:, c1])-reduce_ratio(A[:, i0], A[:, c0])
            fn_dt = lambda A, t1=t1, c1=c1, t0=t0, c0=c0: reduce_ratio(A[:, t1], A[:, c1])-reduce_ratio(A[:, t0], A[:, c0])
            for r in SENSITIVITY:
                ledger.task('sensitivity', dict(design='', contrast=key['contrast'], metric='mse_delta', ratio=r, condition=cond),
                            int(gs1.sum()), lambda A, r=r, du=fn_du, dt=fn_dt: du(A)+r*r*dt(A), min(n1,n0) >= LOW_VALID,
                            n_left=n1, n_right=n0)
            def crossing(A, du=fn_du, dt=fn_dt):
                u, t = du(A), dt(A)
                with np.errstate(divide='ignore', invalid='ignore'):
                    return np.where(u*t < 0, np.sqrt(-u/t), np.nan)
            ledger.task('sensitivity', dict(design='', contrast=key['contrast'], metric='crossover_ratio', ratio=np.nan,
                                            condition=cond), int(gs1.sum()), crossing, min(n1,n0) >= LOW_VALID,
                        n_left=n1, n_right=n0)


def summarize_block(spec, shard):
    geometry = pd.read_parquet(shard/f'{spec.name}.geometry.parquet')
    outcomes = pd.read_parquet(shard/f'{spec.name}.outcomes.parquet')
    topology = pd.read_parquet(shard/f'{spec.name}.topology.parquet')
    top = topology.set_index('design')
    assert top.index.is_unique
    G = {d: f.sort_values('rep').reset_index(drop=True) for d, f in geometry.groupby('design')}
    Y = {(d, r): f.sort_values('rep').reset_index(drop=True) for (d, r), f in outcomes.groupby(['design', 'response'])}
    n = len(G['node'])
    assert all(len(x) == n and np.array_equal(x.rep, np.arange(n)) for x in [*G.values(), *Y.values()])
    L = Ledger(spec, n)
    make_geometry(L, G)
    if spec.family == 'linked':
        info = pd.read_parquet(shard/f'{spec.name}.information.parquet')
        for d, grp in info.groupby('design'):
            g = grp.sort_values('rep')
            on = g.support_event.to_numpy(bool)
            both = g.estimate_minus.notna() & g.estimate_plus.notna()
            y_delta = g.max_observed_difference.to_numpy()
            diff = (g.estimate_plus-g.estimate_minus).to_numpy()
            assert np.all(y_delta[on] == 0.) and np.all(diff[on & both] == 0.)
            key = dict(design=d, knot=KNOT, truth_minus=float(g.truth_minus.iloc[0]), truth_plus=float(g.truth_plus.iloc[0]),
                       analytic_support_lower=top.loc[d, 'support_binomial_union_lower'])
            L.rate('information', dict(key, metric='support_event', condition='all'), on)
            L.rate('information', dict(key, metric='fit_success', condition='all'), both)
            for support, keep in (('on_event', on), ('off_event', ~on)):
                L.rate('information', dict(key, metric='observed_equal', condition=support), np.where(keep, y_delta == 0., np.nan))
                L.rate('information', dict(key, metric='fit_success', condition=support), np.where(keep, both, np.nan))
                L.rate('information', dict(key, metric='fit_equal', condition=support+'_joint_fit'),
                       np.where(keep & both, diff == 0., np.nan))
                L.metric('information', dict(key, metric='mean_fit_difference', condition=support+'_joint_fit'),
                         np.where(keep & both, diff, np.nan))
                L.metric('information', dict(key, metric='mean_max_observed_difference', condition=support),
                         np.where(keep, y_delta, np.nan))
    for (design, response), rows in Y.items():
        methods = methods_for(spec, response)
        g = G[design]
        key = dict(design=design, response=response)
        ht_status = ht_reference_status(spec, response)
        eligible = ht_status == 'eligible'
        log_mse_offset = top.loc[design, 'ht_log10_offset_mse'] if eligible else np.nan
        L.tables['ht_reference'].append(dict(graph=spec.name, **key, ht_was_fit='ht' in methods,
                                             ht_exact_eligible=eligible, ht_reference_status=ht_status,
                                             exact_ht_log10_rmse=top.loc[design, 'exact_ht_log10_rmse'] if eligible else np.nan,
                                             ht_log10_offset_mse=log_mse_offset,
                                             ht_log10_offset_rmse=log_mse_offset/2))
        errors = {method: (rows[f'est_{method}']-rows.truth).to_numpy() for method in methods}
        for method, e in errors.items():
            tail = 'none'
            if method == 'ht':
                tail = 'finite_run_only; see_ht_reference' if eligible else f'finite_run_only; {ht_status}'
            elif method == 'hajek':
                tail = 'conditional_full_exposure'
            elif method.startswith('snipe'):
                tail = 'check_known_offset_floor'
            L.risk(dict(key, method=method), e, tail)
            if factual_for(spec, response) and method in FITTED and method != 'slope_oracle':
                L.metric('risk', dict(key, method=method, metric='factual_mse'), rows[f'factual_{method}'], tail='none')
            for status, tally in rows[f'status_{method}'].value_counts(dropna=False).items():
                L.tables['status'].append(dict(graph=spec.name, **key, method=method, status=status, count=tally, n_total=n))
        base_e = errors['affine']
        if spec.family != 'linked':
            for method in ('dim', 'quadratic', 'boost', 'snipe1', 'snipe3', 'map_oracle', 'slope_oracle', 'hajek'):
                if method not in methods:
                    continue
                e = errors[method]
                pair_key = dict(key, contrast=f'{method}-minus-affine', method=method)
                both = np.isfinite(e+base_e)
                L.rate('contrasts', dict(pair_key, metric='intersection_success', condition='all'), both)
                L.difference('contrasts', dict(pair_key, metric='mse'), e**2, base_e**2)
                L.difference('contrasts', dict(pair_key, metric='bias'), e, base_e)
                L.difference('contrasts', dict(pair_key, metric='success'), np.isfinite(e), np.isfinite(base_e), 'all', rate=True)
                if factual_for(spec, response) and method in FITTED and method != 'slope_oracle':
                    b = rows['factual_affine'].to_numpy()
                    a = rows[f'factual_{method}'].to_numpy()
                    valid = np.isfinite(a+b+e+base_e)
                    paired_factual = np.where(valid, a-b, np.nan)
                    paired_gate = np.where(valid, e**2-base_e**2, np.nan)
                    joint_key = dict(pair_key, condition='joint_factual_and_endpoint')
                    L.metric('contrasts', dict(joint_key, metric='factual_mse'), paired_factual)
                    L.metric('contrasts', dict(joint_key, metric='mse_same_forecast_trials'), paired_gate)
                    L.rate('contrasts', dict(joint_key, metric='strict_rank_discordance'),
                           np.where(valid, paired_factual*paired_gate < 0, np.nan))
                    L.rate('contrasts', dict(joint_key, metric='rank_tie'), np.where(valid, (paired_factual == 0)|(paired_gate == 0), np.nan))
                    L.rate('contrasts', dict(pair_key, metric='joint_factual_and_endpoint_rate', condition='all'), valid)
        if spec.family == 'linked':
            continue
        mse_ref = rows.affine_conditional_mse.to_numpy()
        L.metric('calibration', dict(key, metric='exact_mean_mse', interval='none'), mse_ref)
        L.metric('calibration', dict(key, metric='mse_calibration_delta', interval='none'), base_e**2-mse_ref)
        ne = rows.noiseless_affine_error.to_numpy()
        L.metric('calibration', dict(key, metric='mean_noiseless_bias', interval='none'), ne)
        ok = np.isfinite(ne)
        V, T = g.V.to_numpy(), g['T'].to_numpy()
        if response == 'affine':
            assert np.max(np.abs(ne[ok]), initial=0.) < 1e-10
        if response.startswith('quadratic'):
            assert np.max(np.abs((ne+T*rows.curvature_cap.to_numpy())[ok]), initial=0.) < 1e-10
        if response in CORE+('flat',):
            assert np.all(np.abs(ne[ok]) <= (CURVATURE*T[ok])+1e-10)
        for iv in ('plain', 'honest'):
            ik = dict(key, interval=iv)
            cov, width = rows[f'{iv}_coverage'].to_numpy(), rows[f'{iv}_width'].to_numpy()
            se = np.sqrt(V)
            pcov = norm.cdf((width/2-ne)/se)-norm.cdf((-width/2-ne)/se)
            L.rate('calibration', dict(ik, metric='issuance'), np.isfinite(cov))
            L.rate('calibration', dict(ik, metric='coverage'), cov)
            L.rate('calibration', dict(ik, metric='covering_issued'), np.nan_to_num(cov, nan=0.))
            L.metric('calibration', dict(ik, metric='mean_width'), width)
            L.metric('calibration', dict(ik, metric='exact_coverage_expectation'), pcov)
            L.metric('calibration', dict(ik, metric='coverage_calibration_delta'), cov-pcov)
        L.difference('calibration', dict(key, metric='coverage_difference', interval='honest-minus-plain'),
                     rows['honest_coverage'], rows['plain_coverage'], rate=True)
    for response in outcomes.response.unique():
        if spec.family == 'linked':
            continue
        for other in ('shuffled', 'node'):
            ya, yb = [Y[(d, response)] for d in ('aligned', other)]
            ae, be = [(x.est_affine-x.truth).to_numpy() for x in (ya, yb)]
            key = dict(contrast=f'aligned-minus-{other}', response=response, method='affine')
            L.rate('contrasts', dict(key, metric='intersection_success', condition='all'), np.isfinite(ae+be))
            for cond in ('own', 'joint'):
                L.difference('contrasts', dict(key, metric='mse'), ae**2, be**2, cond)
                L.difference('contrasts', dict(key, metric='bias'), ae, be, cond)
    tables, bs = L.finish()
    tables['topology'].extend(topology.to_dict('records'))
    tables['exposure'].extend(pd.read_parquet(shard/f'{spec.name}.exposure.parquet').to_dict('records'))
    return spec, tables, bs


def aggregate_panel(summary, spec_size):
    """Equal-weight fixed-panel summary, preserving independent within-graph bootstrap draws."""
    groups = defaultdict(list)
    omitted = {'graph', 'estimate', 'lo', 'hi', 'n_valid', 'n_total', 'n_left', 'n_right', 'n_positive'}
    for spec, _, items in summary:
        name = spec.name.rsplit('_g', 1)[0]
        for table, r, bs in items:
            key = (name, table, tuple((k, v) for k, v in sorted(r.items()) if k not in omitted))
            groups[key].append((r, bs))
    out = []
    for (name, table, key), values in groups.items():
        if len(values) != spec_size[name] or len(values) < 2:
            continue
        est = np.array([r['estimate'] for r, _ in values])
        lo, hi = interval(np.mean([bs for _, bs in values], axis=0))
        out.append(dict(panel=name, source=table, **dict(key), estimate=est.mean(), lo=lo, hi=hi,
                        min_graph_effect=est.min(), max_graph_effect=est.max(), graphs=len(est),
                        n_valid=sum(r['n_valid'] for r, _ in values), n_total=sum(r['n_total'] for r, _ in values)))
    return out


def factorial_contrasts(summary):
    """Fixed-panel high-minus-low topology contrasts; graph seeds are independent."""
    panels = defaultdict(dict)
    for spec, _, items in summary:
        if spec.family != 'sbm':
            continue
        for table, r, bs in items:
            if r.get('response', 'affine') not in CORE+('geometry',):
                continue
            if table == 'geometry' and r['metric'] in ('E_U', 'E_T2', 'E_upper_mse'):
                key = table, r['design'], '', r['metric']
            elif table == 'risk' and r['method'] == 'affine' and r['metric'] == 'mse':
                key = table, r['design'], r['response'], r['metric']
            else:
                continue
            panels[spec.name.rsplit('_g', 1)[0]].setdefault(key, []).append((spec.graph_rep, r['estimate'], bs))
    factors = [('degree_at_n2048', 'sbm_n2048_d64_hi', 'sbm_n2048_d16_hi'),
               ('degree_at_n4096', 'sbm_n4096_d64_hi', 'sbm_n4096_d16_hi'),
               ('size_at_d16', 'sbm_n4096_d16_hi', 'sbm_n2048_d16_hi'),
               ('size_at_d64', 'sbm_n4096_d64_hi', 'sbm_n2048_d64_hi'),
               ('locality_at_n4096_d64', 'sbm_n4096_d64_hi', 'sbm_n4096_d64_lo')]
    out = []
    for test, high, low in factors:
        for key in sorted(panels[high].keys() & panels[low].keys()):
            a, b = [sorted(panels[side][key], key=lambda x: x[0]) for side in (high, low)]
            if len(a) != 3 or len(b) != 3:
                continue
            ea, eb = [[r[1] for r in rows] for rows in (a, b)]
            ba, bb = [np.mean([r[2] for r in rows], axis=0) for rows in (a, b)]
            lo, hi = interval(ba-bb)
            table, design, response, metric = key
            out.append(dict(factor=test, high_panel=high, low_panel=low, source=table, design=design,
                            response=response, metric=metric, estimate=np.mean(ea)-np.mean(eb), lo=lo, hi=hi,
                            high_min=min(ea), high_max=max(ea), low_min=min(eb), low_max=max(eb), graphs_each=3))
    return out


def precision_labels(rows):
    distance = {'bias': .05, 'mse': .10, 'factual_mse': .10,
                'mse_same_forecast_trials': .10, 'success': .03, 'coverage_difference': .03}
    for r in rows:
        if r.get('metric') not in distance or 'lo' not in r:
            continue
        d, lo, hi = distance[r['metric']], r['lo'], r['hi']
        if not np.isfinite(lo+hi):
            rating = 'insufficient_interval'
        elif lo > d:
            rating = 'materially_positive'
        elif hi < -d:
            rating = 'materially_negative'
        elif lo > -d and hi < d:
            rating = 'within_practical_band'
        elif lo > 0 or hi < 0:
            rating = 'direction_only'
        else:
            rating = 'inconclusive'
        r.update(practical_distance=d, precision_rating=rating,
                 mc_radius=max(r['estimate']-lo, hi-r['estimate']))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--draw-dir', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--plan', type=Path, help='when present, verify outputs against the frozen plan')
    p.add_argument('--workers', type=int, default=1)
    p.add_argument('--graphs', nargs='+', default=['all'])
    args = p.parse_args()
    graphs = panel() if args.graphs == ['all'] else [x for x in panel() if x.name in args.graphs]
    if not graphs:
        p.error('no matching graphs')
    args.output.mkdir(parents=True, exist_ok=True)
    plan = json.loads(args.plan.read_text())['graphs'] if args.plan else None
    manifest = []
    for g in graphs:
        meta = json.loads((args.draw_dir/f'{g.name}.json').read_text())
        if plan is not None:
            assert meta['phase'] == 'primary' and meta['repetitions'] == plan[g.name]['repeats']
        manifest.append(meta)
    if args.workers == 1:
        summary = [summarize_block(spec, args.draw_dir) for spec in graphs]
    else:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(max_workers=args.workers) as executor:
            jobs = [executor.submit(summarize_block, spec, args.draw_dir) for spec in graphs]
            summary = [f.result() for f in jobs]
    all_tables, sizes = defaultdict(list), defaultdict(int)
    for spec, tables, _ in summary:
        sizes[spec.name.rsplit('_g', 1)[0]] += 1
        for name, rows in tables.items():
            all_tables[name].extend(rows)
    all_tables['panel'] = aggregate_panel(summary, sizes)
    all_tables['factorial'] = factorial_contrasts(summary)
    precision_labels(all_tables['contrasts'])
    precision_labels([r for r in all_tables['calibration'] if r['metric'] == 'coverage_difference'])
    for name, rows in all_tables.items():
        pd.DataFrame(rows).to_csv(args.output/f'{name}.csv', index=False)
    (args.output/'run_manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print('Summarized', len(graphs), 'graph blocks; graph-wise independent bootstrap streams; table sizes:',
          {k: len(v) for k, v in all_tables.items()}, flush=True)


if __name__ == '__main__':
    main()
