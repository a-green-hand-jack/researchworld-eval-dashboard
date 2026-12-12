"""Independent checks from primary artifacts; optional clean-run replay comparison."""
import argparse
from functools import lru_cache
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import binom


EPS = 1e-10


def close(a, b):
    np.testing.assert_allclose(float(a), float(b), rtol=1e-10, atol=EPS, equal_nan=True)


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def signed(phi):
    if phi is None:
        return None
    ranks = sorted(range(len(phi)), key=lambda j: (-abs(phi[j]), j))[:3]
    return frozenset((j, (float(phi[j]) > 0) - (float(phi[j]) < 0)) for j in ranks)


def codes(label):
    return None if label is None else '.'.join(map(str, sorted(3 * i + s + 1 for i, s in label)))


def independent_fidelity(oracle, phi):
    target, estimate = signed(oracle), signed(phi)
    if estimate is None:
        return None, False, math.nan, math.nan
    sc = max(math.fsum(map(abs, oracle)), 1e-8)
    allowed = math.fsum(abs(oracle[i]) for i, _ in target)
    chosen = math.fsum(s * oracle[i] for i, s in estimate)
    return estimate, target != estimate, (allowed - chosen) / sc, max(abs(oracle - phi)) / sc


def ratio(a, b):
    return a / b if b else math.nan


def reference(oracle):
    mags = sorted(map(abs, oracle), reverse=True)
    g = (mags[2] - mags[3]) / max(math.fsum(mags), 1e-8)
    return g, 'le_01' if g <= .01 else ('le_05' if g <= .05 else 'gt_05'), g > .01 and mags[2] > .01 * max(math.fsum(mags), 1e-8)


@lru_cache(None)
def frequencies_from_key(n, *coords):
    g = np.random.Generator(np.random.PCG64(np.random.SeedSequence(coords)))
    return np.stack([np.bincount(i, minlength=n) for i in g.integers(n, size=(4000, n))]).astype(float)


def case_frequencies(n, ds, sensitivity):
    return frequencies_from_key(n, 498021, 41, {'german': 1, 'acs': 2}[ds], int(sensitivity))


def check_percentiles(report, name, simulated, support=None):
    finite = simulated[np.isfinite(simulated)]
    if support is not None:
        assert getattr(report, name+'_n_undefined') == len(simulated) - len(finite)
    show_interval = len(finite) and (support is None or support >= 2)
    low, high = np.quantile(finite, [.025, .975]) if show_interval else (math.nan, math.nan)
    close(getattr(report, name+'_lo'), low)
    close(getattr(report, name+'_hi'), high)


def check_case_intervals(rows, selected, r, frequencies):
    # Rows are sorted by source row ID for independent reconstruction of resampling.
    summary = frequencies @ (np.array([x[2:11] for x in rows], dtype=float) * np.array(selected)[:, None])
    v, wrong, a, w, sr, sa, at, ta, tt = summary.T
    with np.errstate(divide='ignore', invalid='ignore'):
        values = {'wrong_among_valid': wrong / v, 'wrong_given_agreement': w / a,
                  'agreement_minus_single_valid': w / a - wrong / v,
                  'wrong_regret_mean': sr / wrong, 'wrong_agreement_regret_mean': sa / w,
                  'same_case_agreed_minus_third': (ta - tt) / at}
    supports = (sum(bool(x[3]) for x, keep in zip(rows, selected) if keep),
                sum(bool(x[5]) for x, keep in zip(rows, selected) if keep))
    assert (r.wrong_cases, r.wrong_agreement_cases) == supports
    for name, value in values.items():
        support = (supports[0] if name == 'wrong_regret_mean' else
                   supports[1] if name == 'wrong_agreement_regret_mean' else None)
        check_percentiles(r, name, value, support)
    expected_undefined = int(np.count_nonzero(wrong == 0))
    for name in ('near_equiv_given_wrong', 'severe_given_wrong'):
        assert getattr(r, name+'_n_undefined') == expected_undefined
        if supports[0] < 2:
            assert math.isnan(getattr(r, name+'_lo')) and math.isnan(getattr(r, name+'_hi'))


def check_paired_severity(report, first, second, frequencies, prefixes, include_agreements=False):
    assert first.index.equals(second.index)
    for num, den, support_col, kind in [('regret', 'wrong', 'wrong_cases', 'wrong_regret_mean'),
                                         ('pair_regret', 'wrong_pairs', 'wrong_agreement_cases', 'wrong_agreement_regret_mean')]:
        if den == 'wrong_pairs' and not include_agreements:
            continue
        scores, supports, replicates = [], [], []
        for frame, prefix in zip((first, second), prefixes):
            count = frame[den].to_numpy()
            amounts = frame[num].to_numpy()
            supports.append(np.count_nonzero(count))
            assert getattr(report, prefix+'_'+support_col) == supports[-1]
            scores.append(ratio(sum(amounts), sum(count)))
            with np.errstate(divide='ignore', invalid='ignore'):
                replicates.append((frequencies @ amounts) / (frequencies @ count))
        close(getattr(report, 'delta_'+kind), scores[1] - scores[0])
        check_percentiles(report, 'delta_'+kind, replicates[1] - replicates[0], min(supports))


def verify_audit(root, prepared):
    summary = pd.read_csv(root / 'summary/audit.csv')
    expect = {'acs-gb-default': (250, (256,)), 'acs-mlp-default': (250, (128, 256, 512)), 'acs-rf-default': (250, (256,)),
              'german-gb-default': (250, (256,)), 'german-rf-default': (250, (128, 256, 512)),
              'acs-gb-probability': (64, (256,)), 'acs-mlp-background2': (64, (256,))}
    n_fits, n_ref, n_pairs, n_triplets = 0, 0, 0, 0
    cluster = {}
    for key, (n, caps) in expect.items():
        ds, model, var = key.split('-')
        paths = [root / f'audit/{key}-{s}.parquet' for s in ('fits', 'refs')]
        fits, refs = (pd.read_parquet(p) for p in paths)
        assert len(refs) == n and len(fits) == n * len(caps) * 3 * 16
        n_fits += len(fits)
        n_ref += len(refs)
        model_meta = json.loads((prepared / f'{ds}-manifest.json').read_text())
        manifest_rows = model_meta['audit' if var == 'default' else 'scope']
        assert sorted(refs.row) == sorted(manifest_rows)
        assert set(fits.cap) == set(caps) and set(fits.method) == {'kernel', 'leverage', 'permutation'}
        for cap in caps:
            for method in ('kernel', 'leverage', 'permutation'):
                sub = fits[(fits.cap == cap) & (fits.method == method)]
                records = []
                for row in refs.sort_values('row').itertuples():
                    d = sub[sub.row == row.row].sort_values('repeat')
                    assert d['repeat'].tolist() == list(range(16))
                    assert np.isfinite(row.oracle).all()
                    close(math.fsum(row.oracle), row.v1 - row.v0)
                    truth = signed(row.oracle)
                    g, stratum, separate = reference(row.oracle)
                    assert codes(truth) == row.oracle_label and stratum == row.gap_stratum and separate == row.separated
                    close(g, row.relative_gap)
                    valid, incorrect, labels, regrets = 0, 0, [], []
                    for rec in d.itertuples():
                        got, wrong, regret, err = independent_fidelity(row.oracle, rec.phi)
                        valid += got is not None
                        incorrect += wrong
                        labels.append(got)
                        regrets.append(regret)
                        assert bool(rec.wrong) == wrong and bool(rec.valid) == (got is not None)
                        assert rec.standalone_rows == rec.physical_masks * 16 + 17 <= 16 * cap + 17
                        assert rec.physical_masks <= rec.nominal_slots <= cap
                        if rec.valid:
                            assert codes(got) == rec.label and rec.overlap == len(got & truth)
                            close(regret, rec.regret)
                            close(err, rec.relative_linf)
                            close(math.fsum(rec.phi), row.v1 - row.v0)
                            sufficient = max(abs(rec.phi - row.oracle)) < (sorted(map(abs, row.oracle))[-3] - sorted(map(abs, row.oracle))[-4]) / 2
                            assert sufficient == bool(rec.linf_sufficient) and not (sufficient and wrong)
                    a, w, wr = 0, 0, []
                    at, t_agreed_wrong, t_third_wrong = 0, 0, 0
                    for i, j in itertools.combinations(range(16), 2):
                        n_pairs += 1
                        if labels[i] is None or labels[i] != labels[j]:
                            continue
                        a += 1
                        agreed_wrong = labels[i] != truth
                        if agreed_wrong:
                            w += 1
                            wr.append(regrets[i])
                        for k, third in enumerate(labels):
                            if k not in (i, j) and third is not None:
                                at += 2  # both orders of agreeing pair
                                t_agreed_wrong += 2 * agreed_wrong
                                t_third_wrong += 2 * (third != truth)
                    n_triplets += at
                    wrong_regrets = [r for label, r in zip(labels, regrets) if label is not None and label != truth]
                    records.append((stratum, separate, valid, incorrect, a, w, sum(wrong_regrets), sum(wr),
                                    at, t_agreed_wrong, t_third_wrong, int(at > 0)))
                cluster[ds, model, var, cap, method] = pd.DataFrame(
                    [[x[3], x[5], x[6], x[7]] for x in records], index=sorted(refs.row),
                    columns=['wrong', 'wrong_pairs', 'regret', 'pair_regret'])
                reported = summary[(summary.dataset == ds) & (summary.model == model) & (summary.variant == var)
                                   & (summary.cap == cap) & (summary.method == method)]
                assert len(reported) == 5
                for r in reported.itertuples():
                    include = [r.stratum == 'all' or r.stratum == x[0] or (r.stratum == 'separated' and x[1]) for x in records]
                    sel = [x for x, keep in zip(records, include) if keep]
                    v, wrong, a, w, sum_w_regret, sum_wa_regret = (sum(x[k] for x in sel) for k in range(2, 8))
                    assert (r.cases, r.attempts, r.valid, r.wrong, r.unavailable, r.correct, r.pairs, r.agreements, r.wrong_agreements) == (
                        len(sel), len(sel) * 16, v, wrong, len(sel) * 16 - v, v-wrong, len(sel) * 120, a, w)
                    close(r.wrong_among_valid, ratio(wrong, v))
                    close(r.wrong_per_attempt, ratio(wrong, r.attempts))
                    close(r.wrong_agreement_rate, ratio(w, r.pairs))
                    close(r.agreement_rate, ratio(a, r.pairs))
                    close(r.wrong_given_agreement, ratio(w, a))
                    close(r.agreement_minus_single_valid, ratio(w, a) - ratio(wrong, v))
                    close(r.wrong_regret_mean, ratio(sum_w_regret, wrong))
                    close(r.wrong_agreement_regret_mean, ratio(sum_wa_regret, w))
                    eligible, ag_wrong, third_wrong, supported = (sum(x[k] for x in sel) for k in range(8, 12))
                    assert (r.ordered_triplets, r.eligible_triplets, r.agreed_wrong_triplets, r.third_wrong_triplets, r.triplet_cases) == (
                        len(sel) * 16 * 15 * 14, eligible, ag_wrong, third_wrong, supported)
                    close(r.agreed_wrong_given_eligible, ratio(ag_wrong, eligible))
                    close(r.third_wrong_given_eligible, ratio(third_wrong, eligible))
                    close(r.same_case_agreed_minus_third, ratio(ag_wrong - third_wrong, eligible))
                    check_case_intervals(records, include, r, case_frequencies(n, ds, var != 'default'))
    scope = pd.read_csv(root / 'summary/scope.csv')
    for r in scope.itertuples():
        alt = cluster[r.dataset, r.model, r.variant, r.cap, r.method]
        default = cluster[r.dataset, r.model, 'default', r.cap, r.method].loc[alt.index]
        check_paired_severity(r, default, alt, frequencies_from_key(len(alt), 498021, 41, 1),
                              ('default', 'changed'), include_agreements=True)
    caps = pd.read_csv(root / 'summary/cap_contrasts.csv')
    for r in caps.itertuples():
        low, high = (cluster[r.dataset, r.model, r.variant, cap, r.method] for cap in (r.low_cap, r.high_cap))
        check_paired_severity(r, low, high, case_frequencies(len(low), r.dataset, False), ('low', 'high'))
    single_audit = {c: int((summary[c] == 1).sum()) for c in ('wrong_cases', 'wrong_agreement_cases')}
    return {'audit_fits': n_fits, 'audit_case_references': n_ref, 'enumerated_pairs': n_pairs,
            'eligible_ordered_triplets_enumerated': n_triplets,
            'severity_audit_rows_checked': len(summary), 'severity_paired_rows_checked': len(scope) + len(caps),
            'severity_single_case_audit_rows': single_audit}


def rebuild_episode_scores(phi, refits):
    if phi is None:
        return {k: math.nan for k in ('boundary', 'global', 'gap', 'random')}
    mag = sorted(map(abs, phi), reverse=True)
    gap = mag[2] - mag[3]
    result = {'random': 0., 'gap': gap / max(math.fsum(mag), 1e-8)}
    if refits is not None:
        refits = np.stack(refits, axis=0)
        # (k−1)**2/k × ddof=1 sample variance is the usual delete-block jackknife.
        spread = np.std(refits, ddof=1, axis=0) * 1.5
        result.update({'boundary': gap / (max(spread) + 1e-8), 'global': (max(phi) - min(phi)) / (max(spread) + 1e-8)})
    else:
        result.update({'boundary': math.nan, 'global': math.nan})
    return result


def bounds(errors, total, alpha):
    if total == 0:
        return math.nan, math.nan
    lower = 0. if errors == 0 else brentq(lambda p: binom.sf(errors - 1, total, p) - alpha, 0, 1, xtol=1e-13)
    upper = 1. if errors == total else brentq(lambda p: binom.cdf(errors, total, p) - alpha, 0, 1, xtol=1e-13)
    return lower, upper


def verify_episodes(root, prepared):
    cal = pd.read_parquet(root / 'calibration.parquet')
    test = pd.read_parquet(root / 'episodes.parquet')
    assert len(cal) == 200 and len(test) == 600 and not set(cal.row) & set(test.row)
    assert 'oracle' not in cal and not any(col.startswith('wrong_') for col in cal)
    frames = np.load(prepared / 'acs-frames.npz')
    setup = json.loads((root / 'calibration-lock.json').read_text())
    assert digest(root / 'calibration.parquet') == setup['calibration_sha256']
    for f, h in setup['prepared_fingerprints'].items():
        assert digest(prepared / f) == h
    assert digest(root / 'calibration-lock.json') == json.loads((root / 'episodes-run.json').read_text())['calibration_lock_sha256']
    th = setup['thresholds']
    policies = ('boundary', 'global', 'gap', 'random', 'always', 'half')
    for i, (data, frame) in enumerate([(cal, 'cal'), (test, 'test')]):
        assert sorted(data.episode) == list(range(len(data))) and set(data.row) <= set(frames[frame])
        # Independently rederive episode row streams, allowing repeated row IDs.
        rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence((498021, 10, i, 9999, 0))))
        np.testing.assert_array_equal(data.sort_values('episode').row, rng.choice(frames[frame], len(data), replace=True))
        for rec in data.itertuples():
            for p, rebuilt in rebuild_episode_scores(rec.phi, rec.refits).items():
                close(rebuilt, getattr(rec, f'score_{p}'))
            if rec.phi is not None and rec.refits is not None:
                np.testing.assert_allclose(rec.sd, np.std(np.stack(rec.refits), ddof=1, axis=0) * 1.5, rtol=0, atol=EPS)
    for p in th:
        cand = [(s, t) for s, t in zip(cal[f'score_{p}'], cal[f'tie_{p}']) if np.isfinite(s)]
        k = min(130, len(cand))
        boundary = None if k == 0 else sorted(cand)[-k]
        assert th[p]['calibration_scorable_n'] == len(cand) and th[p]['calibration_release_n'] == k
        assert th[p]['threshold'] == (None if boundary is None else list(boundary))
    saved = pd.read_csv(root / 'summary/policies.csv').set_index('policy')
    recs = {p: [] for p in policies}
    for rec in test.itertuples():
        phi, h1, h2, truth = map(signed, (rec.phi, rec.half_phi1, rec.half_phi2, rec.oracle))
        close(math.fsum(rec.oracle), rec.v1 - rec.v0)
        assert rec.half_physical_rows <= 4113 and rec.full_physical_rows == 4113
        for p in policies:
            if p == 'half':
                released = h1 is not None and h1 == h2
            elif p == 'always':
                released = phi is not None
            else:
                threshold = th[p]['threshold']
                t = (getattr(rec, f'score_{p}'), getattr(rec, f'tie_{p}'))
                released = threshold is not None and np.isfinite(t[0]) and t >= tuple(threshold)
            wrong = released and (h1 if p == 'half' else phi) != truth
            assert released == getattr(rec, f'release_{p}') and wrong == getattr(rec, f'wrong_{p}')
            recs[p].append((int(released), int(wrong), int(released and not wrong)))
    for p in policies:
        r, w, c = np.sum(recs[p], axis=0)
        s = saved.loc[p]
        assert (s.attempts, s.releases, s.wrong_releases, s.correct_releases) == (600, r, w, c)
        close(s.risk, ratio(w, r))
        close(s.coverage, r / 600)
        low, high = bounds(w, r, .025)
        close(s.risk_lo, low)
        close(s.risk_hi, high)
        low, high = bounds(r, 600, .025)
        close(s.coverage_lo, low)
        close(s.coverage_hi, high)
        close(s.risk_u95, bounds(w, r, .05)[1])
        close(s.coverage_l95, bounds(r, 600, .05)[0])
        if p == 'boundary':
            outcome = 'pass' if s.risk_u95 < .05 and s.coverage_l95 >= .5 else (
                'out_of_spec' if s.risk_lo > .05 or s.coverage_hi < .5 else 'inconclusive')
            assert outcome == s.decision
    # Independent seeded paired bootstrap; use the empirical resample multiplicities,
    # rather than index-gathering the episode outcome vectors as in the export.
    g = np.random.Generator(np.random.PCG64(np.random.SeedSequence((498021, 42, 1))))
    sampled = g.integers(600, size=(4000, 600))
    freq = np.stack([np.bincount(i, minlength=600) for i in sampled], axis=0)
    for row in pd.read_csv(root / 'summary/policy_contrasts.csv').itertuples():
        actual, control = np.asarray(recs['boundary']), np.asarray(recs[row.comparator])
        diff = actual - control
        for i, k in enumerate(('coverage', 'wrong_per_attempt', 'correct_per_attempt')):
            close(getattr(row, f'delta_{k}'), diff[:, i].mean())
            v = freq @ diff[:, i] / 600
            close(getattr(row, f'delta_{k}_lo'), np.quantile(v, .025))
            close(getattr(row, f'delta_{k}_hi'), np.quantile(v, .975))
    return {'calibration_episodes': len(cal), 'evaluation_episodes': len(test), 'distinct_episode_rows': int(test.row.nunique()),
            'locked_policy_decisions_checked': len(test) * len(policies)}


def verify_timing(root):
    s = pd.read_csv(root / 'summary/spend.csv')
    counts = 0
    for (ds, model), sub in s.groupby(['dataset', 'model']):
        d = pd.read_parquet(root / f'timing/{ds}-{model}.parquet')
        assert set(d.block) == {0, 1, 2} and d.row.nunique() == 80
        want = {'leverage', 'kernel', 'permutation'}
        if ds == 'acs':
            want.add('exact_api')
        if model == 'mlp':
            want.update(['trace_gates', 'gap', 'random', 'half'])
        else:
            want.add('exact_tree')
        assert set(d.arm) == want and len(d) == 240 * len(want)
        counts += len(d)
        for a in sub.itertuples():
            raw = d[d.arm == a.arm]
            assert len(raw) == a.requests == 240 and not raw.duplicated(['row', 'block']).any()
            if a.arm == 'exact_tree':
                assert (raw.physical_rows == 0).all() and (raw.score_calls == 0).all() and (raw.wall_s > 0).all()
            else:
                assert (raw.physical_rows == 16 * raw.physical_masks + 17).all()
                assert raw.physical_rows.max() <= (16369 if a.arm == 'exact_api' else 4113)
            for f in ('wall_s', 'cpu_s', 'physical_rows', 'score_calls'):
                close(getattr(a, f'{f}_p50'), raw[f].median())
                close(getattr(a, f'{f}_p95'), raw[f].quantile(.95))
    return {'timed_requests': counts}


def compare_columns(x, y):
    assert list(x) == list(y) and len(x) == len(y)
    for col in x:
        a, b = x[col], y[col]
        if pd.api.types.is_numeric_dtype(a.dtype):
            np.testing.assert_allclose(a, b, rtol=1e-10, atol=EPS, equal_nan=True, err_msg=col)
        elif any(isinstance(z, np.ndarray) for z in a):
            for u, v in zip(a, b, strict=True):
                if u is None or v is None:
                    assert u is None and v is None
                else:
                    uu = np.stack(u) if np.ndim(u) == 1 and u.dtype == object else u
                    vv = np.stack(v) if np.ndim(v) == 1 and v.dtype == object else v
                    np.testing.assert_allclose(uu, vv, rtol=1e-10, atol=EPS, equal_nan=True, err_msg=col)
        else:
            pd.testing.assert_series_equal(a, b, check_exact=True, check_dtype=False)


def compare_replay(root, replay):
    def stable(data):
        if isinstance(data, dict):
            return {k: stable(v) for k, v in data.items() if not k.endswith(('_wall_s', '_cpu_s'))}
        return data

    manifests = sorted((root / 'data-manifests').glob('*-manifest.json'))
    assert len(manifests) == 2
    for p in manifests:
        a = stable(json.loads(p.read_text()))
        b = stable(json.loads((replay / p.relative_to(root)).read_text()))
        for m in a['models']:
            for frame in ('train', 'cal', 'test'):
                # Predictive statistics may differ by negligible numeric roundoff.
                x, y = a['models'][m].pop(frame), b['models'][m].pop(frame)
                assert x.keys() == y.keys()
                for k in x:
                    close(x[k], y[k])
        assert a == b
    lock_a, lock_b = (json.loads((d / 'calibration-lock.json').read_text()) for d in (root, replay))
    assert lock_a['thresholds'].keys() == lock_b['thresholds'].keys()
    for policy in lock_a['thresholds']:
        a, b = lock_a['thresholds'][policy], lock_b['thresholds'][policy]
        assert a['calibration_release_n'] == b['calibration_release_n'] and a['calibration_scorable_n'] == b['calibration_scorable_n']
        if a['threshold'] is None or b['threshold'] is None:
            assert a['threshold'] is b['threshold'] is None
        else:
            np.testing.assert_allclose(a['threshold'], b['threshold'], rtol=1e-10, atol=EPS)
    checks = list((root / 'audit').glob('*.parquet')) + [root / 'calibration.parquet', root / 'episodes.parquet']
    for p in checks:
        a, b = pd.read_parquet(p), pd.read_parquet(replay / p.relative_to(root))
        cols = [c for c in a if not c.endswith('_s')]
        compare_columns(a[cols], b[cols])
    exports = ('audit', 'scope', 'cap_contrasts', 'separated_examples', 'policies', 'policy_contrasts', 'policy_frontier_descriptive')
    for k in exports:
        p = f'summary/{k}.csv'
        compare_columns(pd.read_csv(root / p), pd.read_csv(replay / p))
    for p in sorted((root / 'timing').glob('*.parquet')):
        a, b = pd.read_parquet(p), pd.read_parquet(replay / p.relative_to(root))
        cols = [c for c in a if not c.endswith('_s')]
        compare_columns(a[cols], b[cols])
    return {'replayed_reliability_files': len(checks), 'replayed_summary_exports': len(exports),
            'replayed_data_manifests': len(manifests), 'replayed_calibration_thresholds': len(lock_a['thresholds']),
            'replayed_deterministic_timing_fields': True, 'hardware_timing_values_not_compared': True}


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--prepared', required=True, type=Path)
    p.add_argument('--compare-replay', type=Path)
    a = p.parse_args()
    result = {**verify_audit(a.out, a.prepared), **verify_episodes(a.out, a.prepared), **verify_timing(a.out)}
    if a.compare_replay:
        result.update(compare_replay(a.out, a.compare_replay))
    print(json.dumps(result, sort_keys=True))
    (a.out / 'verification.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')


if __name__ == '__main__':
    main()
