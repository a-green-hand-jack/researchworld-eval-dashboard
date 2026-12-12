"""Result-to-display exports from primary Parquet records. No estimator reruns."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta

from .data import DATA_ID, dump, rng
from .deploy import CAL_N, EVAL_N, POLICIES
from .game import display
from .run import REPEATS

N_BOOT = 4000
AUDIT_GROUPS = ('all', 'le_01', 'le_05', 'gt_05', 'separated')
RAW_COUNTS = ('cases', 'attempts', 'valid', 'wrong', 'unavailable', 'correct', 'pairs', 'agreements', 'wrong_agreements',
              'wrong_cases', 'wrong_agreement_cases',
              'exact_ties', 'tol_ties', 'selected_zeros', 'selected_near_zeros', 'sufficient', 'wrong_near_equiv', 'wrong_severe',
              'triplet_cases', 'ordered_triplets', 'eligible_triplets', 'agreed_wrong_triplets', 'third_wrong_triplets')
METRICS = {
    'wrong_per_attempt': ('wrong', 'attempts'), 'wrong_among_valid': ('wrong', 'valid'),
    'unavailable_rate': ('unavailable', 'attempts'), 'not_correct_per_attempt': ('not_correct', 'attempts'),
    'agreement_rate': ('agreements', 'pairs'), 'wrong_agreement_rate': ('wrong_agreements', 'pairs'),
    'wrong_given_agreement': ('wrong_agreements', 'agreements'),
    'regret_mean': ('regret_sum', 'valid'), 'wrong_regret_mean': ('wrong_regret_sum', 'wrong'),
    'wrong_agreement_regret_mean': ('wrong_agreement_regret_sum', 'wrong_agreements'),
    'overlap_mean': ('overlap_sum', 'valid'), 'relative_linf_mean': ('relative_linf_sum', 'valid'),
    'relative_l2_mean': ('relative_l2_sum', 'valid'), 'sufficient_per_valid': ('sufficient', 'valid'),
    'near_equiv_given_wrong': ('wrong_near_equiv', 'wrong'), 'severe_given_wrong': ('wrong_severe', 'wrong'),
    'agreed_wrong_given_eligible': ('agreed_wrong_triplets', 'eligible_triplets'),
    'third_wrong_given_eligible': ('third_wrong_triplets', 'eligible_triplets'),
    'eligible_triplet_rate': ('eligible_triplets', 'ordered_triplets'),
}
# Support for conditional severity is the number of distinct case clusters, not
# the number of wrong runs or wrong pairs. Apply the same rule in paired exports.
SEVERITY_SUPPORT = {'wrong_regret_mean': 'wrong_cases', 'wrong_agreement_regret_mean': 'wrong_agreement_cases',
                    'near_equiv_given_wrong': 'wrong_cases', 'severe_given_wrong': 'wrong_cases'}


def div(u, v):
    u, v = np.asarray(u), np.asarray(v)
    return np.divide(u, v, out=np.full(np.broadcast_shapes(u.shape, v.shape), np.nan), where=v != 0)


def ci(x):
    x = np.asarray(x)
    a = x[np.isfinite(x)]
    return (float('nan'), float('nan')) if not len(a) else tuple(np.quantile(a, [.025, .975]))


def add_ci(out, key, point, simulated):
    out[key] = float(point)
    out[f'{key}_lo'], out[f'{key}_hi'] = ci(simulated)
    return out


def add_severity_ci(out, key, point, simulated, supporting_cases):
    """Point estimate survives sparse case support; interval does not."""
    out[key] = float(point)
    out[f'{key}_n_undefined'] = int(np.count_nonzero(~np.isfinite(simulated)))
    out[f'{key}_lo'], out[f'{key}_hi'] = (np.nan, np.nan) if supporting_cases < 2 else ci(simulated)


def percentile_or_nan(x, p):
    return float(np.quantile(x, p)) if len(x) else float('nan')


def audit_counts(fits, refs):
    """One row per benchmark case. Algebraic unordered-pair count, no iid pairs assumed."""
    fits = fits.sort_values(['row', 'repeat'])
    by_case = []
    special = {}
    for row, d in fits.groupby('row', sort=True):
        r = refs.loc[row]
        assert len(d) == REPEATS and d['repeat'].nunique() == REPEATS
        valid = d[d.valid]
        wrong = valid[valid.wrong]
        counts = valid.label.value_counts()
        n = counts.to_numpy(dtype=np.int64)
        agrees = int(np.sum(n * (n - 1) // 2))
        wn = wrong.label.value_counts()
        wpairs = wn * (wn - 1) // 2
        representative = wrong.groupby('label')['regret'].first().reindex(wpairs.index)
        wrong_agrees = int(wpairs.sum())
        # Pair(first two seeds) is ordered here, and third seed must be distinct and valid.
        eligible = 2 * agrees * max(len(valid) - 2, 0)
        by_case.append({'row': row, 'cases': 1, 'attempts': len(d), 'valid': len(valid), 'wrong': len(wrong),
                        'unavailable': len(d) - len(valid), 'correct': len(valid) - len(wrong),
                        'not_correct': len(d) - len(valid) + len(wrong), 'pairs': len(d) * (len(d) - 1) // 2,
                        'agreements': agrees, 'wrong_agreements': wrong_agrees,
                        'wrong_cases': int(len(wrong) > 0), 'wrong_agreement_cases': int(wrong_agrees > 0),
                        'triplet_cases': int(eligible > 0), 'ordered_triplets': len(d) * (len(d) - 1) * (len(d) - 2),
                        'eligible_triplets': eligible, 'agreed_wrong_triplets': 2 * wrong_agrees * max(len(valid) - 2, 0),
                        'third_wrong_triplets': 2 * agrees * len(wrong) - 4 * wrong_agrees,
                        'regret_sum': valid.regret.sum(), 'wrong_regret_sum': wrong.regret.sum(),
                        'wrong_agreement_regret_sum': float(representative @ wpairs),
                        'overlap_sum': valid.overlap.sum(), 'relative_linf_sum': valid.relative_linf.sum(),
                        'relative_l2_sum': valid.relative_l2.sum(), 'sufficient': int(valid.linf_sufficient.sum()),
                        'exact_ties': int(r.exact_tie), 'tol_ties': int(r.tol_tie),
                        'selected_zeros': int(r.zero_selected), 'selected_near_zeros': int(r.near_zero_selected),
                        'wrong_near_equiv': int((wrong.regret <= .01).sum()), 'wrong_severe': int((wrong.regret > .05).sum()),
                        'physical_rows_sum': int(d.standalone_rows.sum()), 'nominal_slots_sum': int(d.nominal_slots.sum()),
                        'gap_stratum': r.gap_stratum, 'separated': r.separated})
        special[row] = (wrong.regret.to_numpy(), np.repeat(representative.to_numpy(), wpairs.to_numpy(dtype=int)))
    return pd.DataFrame(by_case).set_index('row'), special


def boot_indices(n, coords):
    return rng(*coords).integers(n, size=(N_BOOT, n))


def counts_and_boot(dat, selector, ids):
    dat = dat.select_dtypes(include=['number']).copy()
    a = dat.to_numpy(dtype=float) * np.asarray(selector)[:, None]
    sums = dict(zip(dat.columns, a.sum(axis=0)))
    # Index each column separately: low peak memory and identical draws for every statistic.
    boots = {label: a[:, k][ids].sum(axis=1) for k, label in enumerate(dat.columns)}
    return sums, boots


def audit_rollup(dat, special, grp, b):
    selector = (dat.gap_stratum == grp) if grp not in ('all', 'separated') else (dat.separated if grp == 'separated' else np.ones(len(dat), dtype=bool))
    selected_rows = dat.index[np.asarray(selector)]
    total, boot = counts_and_boot(dat, selector, b)
    row = {'stratum': grp, **{key: int(total[key]) for key in RAW_COUNTS}}
    point = {key: div(total[v], total[w]) for key, (v, w) in METRICS.items()}
    simu = {key: div(boot[v], boot[w]) for key, (v, w) in METRICS.items()}
    for nm, single in [('agreement_minus_single_valid', 'wrong_among_valid'), ('agreement_minus_single_attempt', 'wrong_per_attempt')]:
        point[nm] = point['wrong_given_agreement'] - point[single]
        simu[nm] = simu['wrong_given_agreement'] - simu[single]
    point['same_case_agreed_minus_third'] = point['agreed_wrong_given_eligible'] - point['third_wrong_given_eligible']
    simu['same_case_agreed_minus_third'] = simu['agreed_wrong_given_eligible'] - simu['third_wrong_given_eligible']
    for nm in point:
        if nm in SEVERITY_SUPPORT:
            add_severity_ci(row, nm, point[nm], simu[nm], total[SEVERITY_SUPPORT[nm]])
        else:
            add_ci(row, nm, point[nm], simu[nm])
    wrong = np.concatenate([special[r][0] for r in selected_rows]) if len(selected_rows) else []
    agree = np.concatenate([special[r][1] for r in selected_rows]) if len(selected_rows) else []
    row.update({'wrong_regret_p95': percentile_or_nan(wrong, .95),
                'wrong_agreement_regret_p95': percentile_or_nan(agree, .95),
                'mean_standalone_rows': float(div(total['physical_rows_sum'], total['attempts'])),
                'mean_nominal_slots': float(div(total['nominal_slots_sum'], total['attempts']))})
    return row


def load_audits(out):
    result = {}
    for file in sorted((out / 'audit').glob('*-run.json')):
        key = file.name.removesuffix('-run.json')
        meta = json.loads(file.read_text())
        fits = pd.read_parquet(file.with_name(key + '-fits.parquet'))
        refs = pd.read_parquet(file.with_name(key + '-refs.parquet')).set_index('row').sort_index()
        result[(meta['dataset'], meta['model'], meta['variant'])] = (meta, fits, refs)
    return result


def paired_scope(audits):
    rows = []
    for name, variant in [('mlp', 'background2'), ('gb', 'probability')]:
        _, alt, ar = audits[('acs', name, variant)]
        _, base, br = audits[('acs', name, 'default')]
        br = br.loc[ar.index]
        base = base[(base.cap == 256) & base.row.isin(ar.index)]
        b = boot_indices(len(ar), (41, 1))
        changed = (ar.oracle_label != br.oracle_label).to_numpy(dtype=float)
        for method in sorted(alt.method.unique()):
            d1, _ = audit_counts(base[base.method == method], br)
            d2, _ = audit_counts(alt[alt.method == method], ar)
            x1, b1 = counts_and_boot(d1, np.ones(len(d1)), b)
            x2, b2 = counts_and_boot(d2, np.ones(len(d2)), b)
            rec = {'dataset': 'acs', 'model': name, 'variant': variant, 'cap': 256, 'method': method,
                   'cases': len(ar), 'changed_oracle_labels': int(changed.sum()),
                   'default_attempts': x1['attempts'], 'changed_attempts': x2['attempts']}
            add_ci(rec, 'oracle_label_change_rate', changed.mean(), changed[b].mean(axis=1))
            for k in ('wrong_among_valid', 'wrong_given_agreement', 'wrong_regret_mean', 'wrong_agreement_regret_mean'):
                paired_audit_metric(rec, k, x1, x2, b1, b2, 'default', 'changed', include_levels=True)
            rows.append(rec)
    return rows


def paired_audit_metric(out, key, x1, x2, b1, b2, prefix1, prefix2, include_levels=False):
    v, w = METRICS[key]
    p1, p2 = div(x1[v], x1[w]), div(x2[v], x2[w])
    if include_levels:
        out[f'{prefix1}_{key}'], out[f'{prefix2}_{key}'] = float(p1), float(p2)
    simulated = div(b2[v], b2[w]) - div(b1[v], b1[w])
    support = SEVERITY_SUPPORT.get(key)
    if support:
        out[f'{prefix1}_{support}'], out[f'{prefix2}_{support}'] = int(x1[support]), int(x2[support])
        add_severity_ci(out, f'delta_{key}', p2-p1, simulated, min(x1[support], x2[support]))
    else:
        add_ci(out, f'delta_{key}', p2-p1, simulated)


def cap_pair_contrasts(dd, dataset, model, variant, channel, b):
    rows = []
    if not all(any(cap == c for cap, _ in dd) for c in (128, 256, 512)):
        return rows
    keys = ('wrong_among_valid', 'wrong_agreement_rate', 'wrong_given_agreement', 'wrong_regret_mean')
    for method in sorted({m for _, m in dd}):
        for low, high in ((128, 256), (256, 512), (128, 512)):
            d1, d2 = dd[low, method], dd[high, method]
            assert d1.index.equals(d2.index)
            x1, b1 = counts_and_boot(d1, np.ones(len(d1)), b)
            x2, b2 = counts_and_boot(d2, np.ones(len(d2)), b)
            row = {'dataset': dataset, 'model': model, 'variant': variant, 'channel': channel,
                   'method': method, 'low_cap': low, 'high_cap': high, 'cases': len(d1)}
            for k in keys:
                paired_audit_metric(row, k, x1, x2, b1, b2, 'low', 'high')
            rows.append(row)
    return rows


def audit_tables(out, dest):
    audits = load_audits(out)
    rows, examples, cap_pairs = [], [], []
    for (ds, model, variant), (m, fits, refs) in audits.items():
        assert len(refs) == (250 if variant == 'default' else 64)
        assert len(fits) == len(refs) * len(m['caps']) * len(m['methods']) * REPEATS
        b = boot_indices(len(refs), (41, DATA_ID[ds], int(variant != 'default')))
        dd = {}
        for (cap, method), f in fits.groupby(['cap', 'method'], sort=True):
            dat, sp = audit_counts(f, refs)
            assert dat.index.equals(refs.index)
            dd[cap, method] = dat
            key = {'dataset': ds, 'model': model, 'variant': variant, 'channel': m['channel'], 'cap': cap, 'method': method}
            rows.extend([{**key, **audit_rollup(dat, sp, grp, b)} for grp in AUDIT_GROUPS])
            e = f[f.wrong & f.row.isin(refs.index[refs.separated]) & (f.regret > .05)].sort_values(['regret', 'row', 'repeat'], ascending=[False, True, True])
            for x in e.drop_duplicates('row').head(5).itertuples():
                r = refs.loc[x.row]
                examples.append({**key, 'row': x.row, 'repeat': x.repeat, 'relative_gap': r.relative_gap, 'regret': x.regret,
                                 'relative_linf': x.relative_linf, 'oracle_label': r.oracle_label, 'label': x.label})
        cap_pairs.extend(cap_pair_contrasts(dd, ds, model, variant, m['channel'], b))
    pd.DataFrame(rows).to_csv(dest / 'audit.csv', index=False)
    pd.DataFrame(cap_pairs).to_csv(dest / 'cap_contrasts.csv', index=False)
    pd.DataFrame(examples, columns=['dataset', 'model', 'variant', 'channel', 'cap', 'method', 'row', 'repeat', 'relative_gap', 'regret', 'relative_linf', 'oracle_label', 'label']).to_csv(dest / 'separated_examples.csv', index=False)
    pd.DataFrame(paired_scope(audits)).to_csv(dest / 'scope.csv', index=False)


def cp_low(k, n, alpha):
    if n == 0:
        return float('nan')
    return 0. if k == 0 else float(beta.ppf(alpha, k, n-k+1))


def cp_high(k, n, alpha):
    if n == 0:
        return float('nan')
    return 1. if k == n else float(beta.ppf(1-alpha, k+1, n-k))


def decision(row):
    if row['risk_u95'] < .05 and row['coverage_l95'] >= .5:
        return 'pass'
    if row['risk_lo'] > .05 or row['coverage_hi'] < .5:
        return 'out_of_spec'
    return 'inconclusive'


def policy_tables(out, dest):
    data = pd.read_parquet(out / 'episodes.parquet').sort_values('episode')
    lock = json.loads((out / 'calibration-lock.json').read_text())
    assert len(data) == EVAL_N
    n = len(data)
    b = boot_indices(n, (42, 1))
    rows, vec = [], {}
    for p in POLICIES:
        release = data[f'release_{p}'].to_numpy(dtype=int)
        wrong = data[f'wrong_{p}'].to_numpy(dtype=int)
        correct = release - wrong
        r, w = release.sum(), wrong.sum()
        vec[p] = (release, wrong, correct)
        rec = {'policy': p, 'attempts': n, 'releases': r, 'wrong_releases': w, 'correct_releases': r-w,
               'coverage': r/n, 'risk': float(div(w, r)), 'wrong_per_attempt': w/n, 'correct_per_attempt': (r-w)/n,
               'risk_lo': cp_low(w, r, .025), 'risk_hi': cp_high(w, r, .025),
               'coverage_lo': cp_low(r, n, .025), 'coverage_hi': cp_high(r, n, .025),
               'risk_u95': cp_high(w, r, .05), 'coverage_l95': cp_low(r, n, .05)}
        rec['decision'] = decision(rec) if p == 'boundary' else 'descriptive'
        if p in lock['thresholds']:
            rec.update({k: v for k, v in lock['thresholds'][p].items() if k != 'threshold'})
            cutoff = lock['thresholds'][p]['threshold']
            rec.update({'calibration_attempts': CAL_N, 'threshold': None if cutoff is None else cutoff[0],
                        'threshold_tie': None if cutoff is None else cutoff[1]})
        rows.append(rec)
    pd.DataFrame(rows).to_csv(dest / 'policies.csv', index=False)
    contrasts = []
    for p in POLICIES[1:]:
        rr, wr, cr = vec['boundary']
        rl, wl, cl = vec[p]
        rec = {'policy': 'boundary', 'comparator': p, 'attempts': n}
        for key, z in [('coverage', rr-rl), ('wrong_per_attempt', wr-wl), ('correct_per_attempt', cr-cl)]:
            add_ci(rec, f'delta_{key}', z.mean(), z[b].mean(axis=1))
        add_ci(rec, 'delta_risk', div(wr.sum(), rr.sum()) - div(wl.sum(), rl.sum()),
               div(wr[b].sum(axis=1), rr[b].sum(axis=1)) - div(wl[b].sum(axis=1), rl[b].sum(axis=1)))
        contrasts.append(rec)
    pd.DataFrame(contrasts).to_csv(dest / 'policy_contrasts.csv', index=False)
    curves = []
    for p in ('boundary', 'global', 'gap', 'random'):
        valid = data[data[f'score_{p}'].notna()].sort_values([f'score_{p}', f'tie_{p}'], ascending=False)
        for k, errs in enumerate(valid.wrong_always.cumsum(), start=1):
            curves.append({'policy': p, 'releases': k, 'attempts': n, 'wrong': errs, 'coverage': k/n, 'risk': errs/k})
    pd.DataFrame(curves).to_csv(dest / 'policy_frontier_descriptive.csv', index=False)


def spend_tables(out, dest):
    rows, contrasts = [], []
    fields = ('wall_s', 'cpu_s', 'preprocess_s', 'mask_build_s', 'model_score_s', 'estimation_other_s',
              'physical_rows', 'score_calls', 'nominal_slots', 'physical_masks')
    for path in sorted((out / 'timing').glob('*.parquet')):
        tbl = pd.read_parquet(path)
        ds, model = path.stem.split('-')
        meta = json.loads(path.with_name(path.stem + '-run.json').read_text())
        pivot = tbl.pivot(index=['row', 'block'], columns='arm', values='wall_s')
        assert len(pivot) == 240 and not pivot.isna().any().any()
        for (arm, access), r in tbl.groupby(['arm', 'access'], sort=True):
            rec = {'dataset': ds, 'model': model, 'arm': arm, 'access': access, 'requests': len(r),
                   'cases': r.row.nunique(), 'blocks': r.block.nunique(), 'available': int(r.valid.sum()),
                   'cpu_model': meta['cpu_model'], 'tree_offline_setup_s': meta['tree_setup_s'] if access == 'model' else 0.,
                   'within_api_row_cap': bool((r.physical_rows <= 4113).all()) if access == 'api' else None}
            for fld in fields:
                a = r[fld].to_numpy()
                rec.update({f'{fld}_p50': np.quantile(a, .5), f'{fld}_p95': np.quantile(a, .95),
                            f'{fld}_mean': a.mean(), f'{fld}_min': a.min(), f'{fld}_max': a.max()})
            rows.append(rec)
            if arm == 'leverage':
                continue
            b = boot_indices(rec['cases'], (43, DATA_ID[ds]))
            ratio = (pivot[arm] / pivot.leverage).unstack('block').to_numpy()
            diff = (pivot[arm] - pivot.leverage).unstack('block').to_numpy()
            rec = {'dataset': ds, 'model': model, 'arm': arm, 'comparator': 'leverage', 'cases': r.row.nunique()}
            add_ci(rec, 'paired_wall_ratio_median', np.median(ratio), np.median(ratio[b], axis=(1, 2)))
            add_ci(rec, 'paired_wall_diff_s_median', np.median(diff), np.median(diff[b], axis=(1, 2)))
            contrasts.append(rec)
    pd.DataFrame(rows).to_csv(dest / 'spend.csv', index=False)
    pd.DataFrame(contrasts).to_csv(dest / 'spend_contrasts.csv', index=False)


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--out', type=Path, default=Path('results'))
    p.add_argument('--only', choices=['audit', 'policies', 'timing'])
    args = p.parse_args()
    dest = args.out / 'summary'
    dest.mkdir(parents=True, exist_ok=True)
    for key, fn in [('audit', audit_tables), ('policies', policy_tables), ('timing', spend_tables)]:
        if args.only is None or args.only == key:
            fn(args.out, dest)
    dump({'bootstrap_replicates': N_BOOT, 'strata': list(AUDIT_GROUPS), 'primary_policy': 'boundary',
          'primary_evaluation_n': EVAL_N}, dest / 'export-meta.json')


if __name__ == '__main__':
    main()
