"""Independent recomputation of primary decisions from the shipped flat tables."""

import argparse
import hashlib
from itertools import combinations
import json
from pathlib import Path

import numpy as np
import pandas as pd

from audit.config import B, CHECK_TOL, EPS, FEATURES, METHODS, MODELS, REPEATS


def compare(metric, num, den):
    assert metric['num'] == num and metric['den'] == den, (metric, num, den)
    if den:
        assert abs(metric['point'] - num / den) < 1e-14
    else:
        assert metric['point'] is None


def independently_label(phi):
    if not np.isfinite(phi).all():
        return 0
    j = max(range(len(phi)), key=lambda i: (abs(phi[i]), -i))
    return (j + 1) * (1 if phi[j] > 0 else -1) if abs(phi[j]) > EPS else 0


def is_wrong(exact, reason):
    if not reason:
        return False
    j = abs(reason) - 1
    value = exact[j]
    exact_best = max(abs(exact))
    return not (abs(value) > EPS and (reason > 0) == (value > 0) and exact_best - abs(value) <= EPS)


def test_files(path, timings):
    manifest = json.loads((path / 'manifest.json').read_text())
    assert manifest['stage'] == 'test' and bool(manifest['has_timings']) == timings
    for f, entry in manifest['files'].items():
        assert (path / f).stat().st_size == entry['bytes']
        with (path / f).open('rb') as stream:
            assert hashlib.file_digest(stream, 'sha256').hexdigest() == entry['sha256'], f
    summary = json.loads((path / 'summary.json').read_text())
    assert summary['stage'] == 'test' and len(summary['cells']) == 45
    n_cases = {'german': 200, 'acs': 300}
    case_by_group = pd.read_parquet(path / 'case_counts.parquet')
    references = pd.read_parquet(path / 'cases.parquet')
    assert (references.case_id == references.cluster_id).all() and (references.case_id == references.position).all()
    for col in ('direct_mask_max_err', 'efficiency_err', 'empty_err', 'path_vs_enum_max_err'):
        assert references[col].max() < CHECK_TOL, col
    print('41,600 case×replicate base episodes before multiplying estimator×budget', flush=True)
    anchors = []
    for cell in MODELS:
        dataset = cell.split('-')[0]
        d = len(FEATURES[dataset])
        nc = n_cases[dataset]
        ref = references.loc[references.cell == cell].set_index('case_id')
        data = pd.read_parquet(path / f'episodes-{cell}.parquet')
        assert len(ref) == nc and data.case_id.nunique() == nc and ref.cluster_id.nunique() == nc
        assert len(data) == nc * REPEATS * 9
        assert set(data.estimator) == set(METHODS) and set(data.k) == {n * (d - 1) for n in (4,16,48)}
        assert not data.duplicated(['case_id', 'estimator', 'k', 'replicate']).any()
        assert ((data.full_cold_rows_if_alone == B * (data.full_slots + 1) + 1) &
                (data.full_slots <= data.k) & ((data.half_a_slots + data.half_b_slots) <= data.k)).all()
        OK = data.full_status == 0
        assert (data.loc[OK, 'full_rank'] >= data.loc[OK, 'full_active_d'] - 1).all()
        df_counts = case_by_group.loc[case_by_group.cell == cell]
        assert len(df_counts) == 9 * nc
        assert ((df_counts.technical + df_counts.valid_zero == df_counts.nondisplay) &
                (df_counts.scheduled == REPEATS) &
                (df_counts.wrong + df_counts.faithful == df_counts.display) &
                (df_counts.display + df_counts.nondisplay == df_counts.scheduled)).all()
        if cell not in ('german-rf', 'acs-rf'):
            continue
        k = 16 * (d - 1)
        mid = data.loc[data.k == k]
        kernel = mid[mid.estimator == 'kernel'].copy()
        permutation = mid[mid.estimator == 'permutation'].copy()
        for sub in (kernel, permutation):
            exact = [ref.loc[case, 'exact'] for case in sub.case_id]
            labels = np.array([independently_label(p) for p in sub.full_phi])
            wrong = np.array([is_wrong(e, r) for e, r in zip(exact, labels)])
            assert np.array_equal(labels, sub.full_label) and np.array_equal(wrong, sub.full_wrong)
            sub['verify_reason'] = labels
            sub['verify_wrong'] = wrong
        m = next(q for q in summary['cells'] if (q['cell'], q['estimator'], q['k']) == (cell, 'kernel', k))
        z = next(q for q in summary['cells'] if (q['cell'], q['estimator'], q['k']) == (cell, 'permutation', k))
        compare(m['full']['strict_risk'], int(kernel.verify_wrong.sum()), int((kernel.verify_reason != 0).sum()))
        compare(m['full']['coverage'], int((kernel.verify_reason != 0).sum()), len(kernel))
        pair_tot = agree = err = 0
        both = switch = 0
        check_case = df_counts.loc[(df_counts.k == k) & (df_counts.estimator == 'kernel')].set_index('case_id')
        for case, g in kernel.groupby('case_id'):
            ww = tuple(zip(g.verify_reason, g.verify_wrong))
            n_case_agree = n_case_err = n_case_both = n_case_switch = 0
            for (r1, w1), (r2, w2) in combinations(ww, 2):
                pair_tot += 1
                match = r1 != 0 and r1 == r2
                n_case_agree += match
                n_case_err += match and w1
                n_case_both += w1 and w2
                n_case_switch += r1 != 0 and r2 != 0 and bool(w1) != bool(w2)
            assert check_case.loc[case, 'agreeing_pairs'] == n_case_agree
            assert check_case.loc[case, 'wrong_agreeing_pairs'] == n_case_err
            assert check_case.loc[case, 'both_wrong'] == n_case_both
            assert check_case.loc[case, 'faithful_wrong'] == n_case_switch
            agree, err, both, switch = agree + n_case_agree, err + n_case_err, both + n_case_both, switch + n_case_switch
        compare(m['pairs']['agreement'], agree, pair_tot)
        compare(m['pairs']['wrong_agreement_incidence'], err, pair_tot)
        compare(m['pairs']['wrong_given_agreement'], err, agree)
        compare(m['pairs']['both_wrong'], both, pair_tot)
        compare(m['pairs']['faithful_wrong'], switch, pair_tot)
        assert np.array_equal(permutation.full_display, permutation.split_display)
        for a, b, f in zip(permutation.half_a_phi, permutation.half_b_phi, permutation.full_phi):
            assert np.array_equal((a + b) / 2, f, equal_nan=True)
        accepted = permutation.loc[permutation.full_display]
        need = len(permutation) // 2
        p3 = next(p for p in z['selectors']['split_minus_margin'] if p['target'] == .5)
        if len(accepted) < need:
            assert p3['risk_difference']['point'] is None
        else:
            # Secondary stable order only matters on a coincident 64-bit key.
            take = lambda s: accepted.sort_values([s, 'tie_key', 'position', 'replicate'],
                                                   ascending=[False, True, True, True]).head(need)
            p, q = take('split_score'), take('margin')
            n_p, n_q = int(p.verify_wrong.sum()), int(q.verify_wrong.sum())
            for lab, n in [('split_score', n_p), ('margin', n_q)]:
                compare(next(x for x in z['selectors'][lab] if x['target'] == .5)['risk'], n, need)
            compare(p3['risk_difference'], n_p - n_q, need)
            assert len(p.index.intersection(q.index)) == p3['shared_selected_episodes']
        anchors.append(cell)
    if timings:
        t = pd.read_parquet(path / 'timings.parquet')
        assert not t.duplicated(['cell', 'case_id', 'method', 'k', 'regime']).any()
        assert len(t) == 8320  # 9 capped configs on each of 5 cells; 4 tree + 3 enumeration exact configs.
        pred = t[t.access == 'prediction only']
        assert (pred.actual_predictor_rows <= pred.row_limit).all()
        assert (pred.actual_predictor_rows == B * (pred.active_slots + (pred.regime == 'cold')) + 1).all()
        ts = json.loads((path / 'timing_summary.json').read_text())
        assert len(ts['rows']) == len(t.groupby(['cell', 'method', 'k', 'regime'], dropna=False))
        for r in ts['rows']:
            g = t[(t.cell == r['cell']) & (t.method == r['method']) & (t.regime == r['regime']) &
                  (t.k.isna() if r['k'] is None else (t.k == r['k']))]
            assert len(g) == r['n_cases'] == 80 and r['n_failures'] == (g.status != 'ok').sum()
            for name in ('wall_s', 'cpu_s'):
                assert np.allclose(g[name].quantile([.5, .95]), [r[name]['p50'], r[name]['p95']], atol=1e-13)
    print('Independent reading of shipped tables passed:', ', '.join(anchors),
          ('including' if timings else 'excluding pending'), 'timing checks.', flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('path', type=Path)
    p.add_argument('--timing', action='store_true')
    a = p.parse_args()
    test_files(a.path, a.timing)


if __name__ == '__main__':
    main()
