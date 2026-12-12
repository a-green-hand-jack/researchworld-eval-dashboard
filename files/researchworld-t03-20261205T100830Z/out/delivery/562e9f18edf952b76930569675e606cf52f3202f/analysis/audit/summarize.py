"""Reduce the complete case evidence into manuscript-ready counts and intervals."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from audit.config import B, EPS, FEATURES, METHODS, MODELS, NBOOT, REPEATS, rng
from audit.outcomes import (adjudicate, clopper_pearson, exact_info, rank_policy, ratio_summary,
                            repeat_pairs, scores, signed_reason, signed_top3, with_interval)
from audit.study import STATUS

COVERAGES = tuple(i / 10 for i in range(1, 10))
REF_CHECKS = ('direct_mask_max_err', 'efficiency_err', 'empty_err', 'path_vs_enum_max_err',
              'direct_all_masks_max_err', 'direct_enum_vs_reference_max_err')
COST_COLUMNS = ('slots', 'distinct', 'cold_rows_if_alone', 'effective_k', 'active_d', 'rank', 'status')


def quantiles(x):
    v = np.asarray(x).ravel()
    z = v[np.isfinite(v)]
    if not len(z):
        return dict(n=0, min=None, p50=None, p90=None, p95=None, max=None)
    lo, med, p90, p95, hi = np.quantile(z, [0, .5, .9, .95, 1])
    return dict(n=len(z), min=float(lo), p50=float(med), p90=float(p90), p95=float(p95), max=float(hi))


def moments(vals, weights):
    valid = np.isfinite(vals)
    return dict(mean=ratio_summary(np.nansum(vals, axis=1), valid.sum(axis=1), weights), distribution=quantiles(vals))


def counts(integers):
    return int(np.sum(integers))


def bootstrap(stage, dataset, n, replicates):
    inds = rng('bootstrap', stage, dataset).integers(n, size=(replicates, n))
    return np.array([np.bincount(i, minlength=n) for i in inds], dtype=np.int32)


def reduce_cell(cell, method, k, P, C, exact, info, keys, weights, split_uniq, dataset, fit):
    truth, full, a, b = exact, P[:, :, 0], P[:, :, 1], P[:, :, 2]
    n, r, _, d = P.shape
    assert len(np.unique(keys)) == n * r, 'unexpected tie-key collision (stable order still defined)'
    sched, percase1 = np.full(n, r), np.ones(n, dtype=np.int64)
    valid = np.isfinite(full).all(axis=-1)
    assert np.array_equal(C[:, :, 0, -1] == 0, valid)
    f_label = signed_reason(full)
    f_disp, f_good, f_wrong, regret = adjudicate(f_label, truth, info)
    zero = valid & ~f_disp
    null = (info['status'] == 'null')
    def rate(num, den):
        if num.ndim != 1:
            num = num.sum(axis=1)
        if den.ndim != 1:
            den = den.sum(axis=1)
        return ratio_summary(num, den, weights)

    one_call = dict(strict_risk=rate(f_wrong, f_disp), coverage=rate(f_disp, sched),
                    wrong_incidence=rate(f_wrong, sched), faithful_incidence=rate(f_good, sched),
                    technical_rate=rate(~valid, sched), valid_zero_rate=rate(zero, sched),
                    missed_reason_rate=rate(zero & ~null[:, None], sched),
                    exact_nonzero_rate=rate(~null, percase1))
    one_call['truth_disposition'] = {
        t: dict(cases=counts(s), scheduled=counts(sched[s]), displayed=counts(f_disp[s]),
                wrong=counts(f_wrong[s]), faithful=counts(f_good[s]), technical=counts(~valid[s]),
                valid_zero=counts(zero[s]))
        for t in ('unique', 'tied', 'null') for s in [info['status'] == t]
    }
    one_call['technical_status'] = {s: counts(C[:, :, 0, -1] == i) for i, s in enumerate(STATUS)}
    pre = dict(risk=clopper_pearson(f_wrong[:, 0].sum(), f_disp[:, 0].sum()),
               coverage=clopper_pearson(f_disp[:, 0].sum(), n))
    p = pre['risk']
    pre['judgments'] = {str(x): ('meets' if p['high_95'] is not None and p['high_95'] <= x else
                                'misses' if p['low_95'] is not None and p['low_95'] > x else 'unresolved')
                        for x in (.01, .05, .10)}
    pp = repeat_pairs(f_label, f_wrong, f_good, full, truth)
    pairs = dict(agreement=rate(pp['agree'], pp['pairs']),
                 wrong_agreement_incidence=rate(pp['wrong_agree'], pp['pairs']),
                 wrong_given_agreement=rate(pp['wrong_agree'], pp['agree']),
                 both_wrong=rate(pp['both_wrong'], pp['pairs']),
                 faithful_wrong=rate(pp['faithful_wrong'], pp['pairs']),
                 cross_error_inner=rate(pp['cross_error_inner'], pp['valid_pairs']),
                 run_diff_sq=rate(pp['run_diff_sq'], pp['valid_pairs']))
    pairagree = (f_label[:, 0] != 0) & (f_label[:, 0] == f_label[:, 1])
    pairwrong = pairagree & f_wrong[:, 0]
    cp_pair = dict(agreement=clopper_pearson(pairagree.sum(), n),
                   wrong_given_agreement=clopper_pearson(pairwrong.sum(), pairagree.sum()),
                   wrong_agreement_incidence=clopper_pearson(pairwrong.sum(), n))
    err = np.abs(full - truth[:, None, :])
    inf = np.max(err, axis=-1)
    scale = np.maximum(info['l1'], EPS)[:, None]
    relative_l1 = err.sum(axis=-1) / scale
    normregret = regret / scale
    top3 = np.where(valid, signed_top3(full, truth), np.nan)
    magnitude = dict(regret_score_units=moments(regret, weights), regret_exact_l1_scale=moments(normregret, weights),
                     max_abs_vector_error=moments(inf, weights), relative_l1_vector_error=moments(relative_l1, weights),
                     signed_top3_overlap=moments(top3, weights),
                     material_001_score_units=rate(f_wrong & (regret > .01), np.isfinite(regret)),
                     material_001_exact_l1=rate(f_wrong & (normregret > .01), np.isfinite(regret)),
                     material_among_wrong_001_score_units=rate(f_wrong & (regret > .01), f_wrong & np.isfinite(regret)),
                     material_among_wrong_001_exact_l1=rate(f_wrong & (normregret > .01), f_wrong & np.isfinite(regret)),
                     exact_null_displays=rate(f_disp & null[:, None], f_disp))
    gap = info['gap'] / scale[:, 0]
    pred_guaranteed = ((inf < info['gap'][:, None] / 2) &
                       (info['status'][:, None] == 'unique') & (info['maxabs'][:, None] - inf > EPS))
    assert not np.any(pred_guaranteed & ~f_good)
    gaps = []
    for name, subset in [('le_0.02', (gap <= .02) & ~null), ('gt_0.02_le_0.10', (gap > .02) & (gap <= .10) & ~null),
                         ('gt_0.10', (gap > .10) & ~null), ('exact_null', null)]:
        m = subset[:, None]
        gaps.append(dict(stratum=name, cases=counts(subset), tied_cases=counts(subset & (info['status'] == 'tied')),
                         strict_risk=rate(f_wrong & m, f_disp & m), coverage=rate(f_disp & m, sched * subset),
                         wrong_given_agreement=rate(pp['wrong_agree'] * subset, pp['agree'] * subset),
                         guaranteed_via_half_exact_gap=rate(pred_guaranteed & m, valid & m),
                         max_abs_vector_error=quantiles(inf[subset]), oracle_gap_rel_l1=quantiles(gap[subset])))

    mean = (a + b) / 2
    if method == 'permutation':
        assert np.array_equal(mean, full, equal_nan=True)
        mean = full  # The same array, not a parallel solve.
    s_valid = np.isfinite(mean).all(axis=-1)
    assert np.array_equal((C[:, :, 1:, -1] == 0).all(axis=-1), s_valid)
    s_label, sa_label, sb_label = map(signed_reason, (mean, a, b))
    s_disp, s_good, s_wrong, s_regret = adjudicate(s_label, truth, info)
    s = scores(a, b, mean)
    fmag = np.sort(np.abs(full), axis=-1)
    s['full_margin'] = fmag[..., -1] - fmag[..., -2]
    sdict = dict()
    boots = dict()
    ranks = dict()
    native = dict()
    for name, values in s.items():
        displayed, wrong = (f_disp, f_wrong) if name == 'full_margin' else (s_disp, s_wrong)
        sdict[name], boots[name], ranks[name] = rank_policy(values, displayed, wrong, keys, weights, COVERAGES)
        native[name] = dict(coverage=rate(displayed, sched), risk=rate(wrong, displayed))
    sdict['native'] = native
    paired = []
    x_name, y_name = 'split_score', 'margin'
    for idx, target in enumerate(COVERAGES):
        x, y = sdict[x_name][idx]['risk'], sdict[y_name][idx]['risk']
        k_quota = sdict[x_name][idx]['quota']
        rx, ry = ranks[x_name][:k_quota], ranks[y_name][:k_quota]
        num = None if x['point'] is None or y['point'] is None else x['num'] - y['num']
        boot = (boots[x_name][:, idx] - boots[y_name][:, idx]) / max(k_quota, 1)
        estimate = with_interval(None if num is None else num / k_quota, num, k_quota if num is not None else None,
                                 int(np.union1d(rx // r, ry // r).size) if num is not None else 0, boot)
        paired.append(dict(target=target, quota=k_quota, achieved=sdict[x_name][idx]['achieved'],
                           risk_difference=estimate, shared_selected_episodes=int(np.intersect1d(rx, ry).size)
                           if num is not None else None))
    sdict['split_minus_margin'] = paired
    half_ok = C[:, :, 1:, -1] == 0
    split = dict(coverage=rate(s_disp, sched), strict_risk=rate(s_wrong, s_disp),
                 technical_rate=rate(~s_valid, sched), valid_zero_rate=rate(s_valid & ~s_disp, sched),
                 any_valid_zero_block=rate((half_ok[:, :, 0] & (sa_label == 0)) |
                                           (half_ok[:, :, 1] & (sb_label == 0)), sched),
                 both_blocks_valid=rate(s_valid, sched), signed_block_agreement=rate(s['split_agreement'] > 0, sched),
                 signed_block_disagreement_when_both_display=rate((sa_label != sb_label) & (sa_label != 0) &
                                                                   (sb_label != 0), (sa_label != 0) & (sb_label != 0)),
                 positive_box_fraction=rate((s['split_score'] > 0) & s_disp, s_disp))
    slots, unique, coldrows = C[:, :, 0, 0], C[:, :, 0, 1], C[:, :, 0, 2]
    split_slots = C[:, :, 1:, 0].sum(axis=-1)
    cap = B * (k + 1) + 1
    assert not np.any(coldrows > cap) and not np.any(split_slots > k)
    cost = dict(full_realized_masks=quantiles(slots), full_distinct_masks=quantiles(unique),
                full_logical_cold_rows=quantiles(coldrows), full_active_features=quantiles(C[:, :, 0, 4]),
                full_effective_mask_cap=quantiles(C[:, :, 0, 3]),
                full_hits_nominal_cap=rate(coldrows == cap, sched),
                split_realized_masks=quantiles(split_slots), split_distinct_masks=quantiles(split_uniq),
                split_logical_cold_rows=quantiles(B * (split_slots + 1) + 1),
                split_hits_nominal_cap=rate(split_slots == k, sched))
    vals = dict(cell=cell, dataset=dataset, model=cell.split('-')[1], estimator=method, k=k, d=d,
                score=fit['score'], nominal_cold_rows=cap, n_cases=n, repeats=r,
                full=one_call, pairs=pairs, by_gap=gaps, magnitude=magnitude, cost=cost,
                selectors=sdict, split=split, one_sided_seed0=pre, one_sided_pair01=cp_pair,
                primary_anchor=cell in ('german-rf', 'acs-rf') and k == 16 * (d - 1))
    episodes = dict(full_label=f_label, full_display=f_disp, full_wrong=f_wrong, full_correct=f_good,
                    full_regret=regret, full_regret_rel_l1=normregret, full_inf_error=inf,
                    full_rel_l1_error=relative_l1, full_top3_overlap=top3,
                    split_label=s_label, half_a_label=sa_label, half_b_label=sb_label,
                    split_wrong=s_wrong, split_correct=s_good, split_display=s_disp, split_regret=s_regret,
                    split_distinct=split_uniq, split_slots=split_slots, split_cold_rows=B * (split_slots + 1) + 1,
                    **s)
    bycase = dict(scheduled=sched, display=f_disp.sum(axis=1), wrong=f_wrong.sum(axis=1),
                  faithful=f_good.sum(axis=1), technical=(~valid).sum(axis=1), valid_zero=zero.sum(axis=1),
                  nondisplay=(~f_disp).sum(axis=1), missed=(zero & ~null[:, None]).sum(axis=1),
                  pair_denom=pp['pairs'], agreeing_pairs=pp['agree'], wrong_agreeing_pairs=pp['wrong_agree'],
                  both_wrong=pp['both_wrong'], faithful_wrong=pp['faithful_wrong'],
                  valid_vector_pairs=pp['valid_pairs'], cross_error_inner_sum=pp['cross_error_inner'],
                  run_diff_sq_sum=pp['run_diff_sq'], exact_status=info['status'])
    assert np.array_equal(sched, bycase['wrong'] + bycase['faithful'] + bycase['nondisplay'])
    assert np.array_equal(bycase['nondisplay'], bycase['technical'] + bycase['valid_zero'])
    return vals, episodes, bycase


def load_cases(runs, fits, stage, cell):
    records = []
    files_by_pos = dict()
    for run in sorted(runs.iterdir()):
        p = run / 'run.json'
        if not p.exists():
            continue
        config = json.loads(p.read_text())
        if config['cell'] != cell or config['mode'] != stage or config['reference_check_only']:
            continue
        done = json.loads((run / 'complete.json').read_text())
        records.append(dict(config=config, complete=done))
        for pos in config['positions']:
            if pos in files_by_pos:
                raise ValueError(f'Duplicate run output for {cell}/{pos}')
            files_by_pos[pos] = run / f'{pos:04}.npz'
    if not records:
        return None, []
    expected = np.load(fits / f"{cell.split('-')[0]}.npz")
    split = expected['test' if stage == 'test' else 'pilot']
    if stage == 'test':
        assert sorted(files_by_pos) == list(range(len(split))), f'incomplete study cell: {cell}'
    arr = {}
    for pos, p in sorted(files_by_pos.items()):
        a = dict(np.load(p))
        assert a['xraw'] == expected['raw_ids'][split[pos]]
        for k, v in a.items():
            arr.setdefault(k, []).append(v)
    A = {k: np.stack(v) for k, v in arr.items()}
    A['position'] = np.array(sorted(files_by_pos))
    if stage == 'test':
        assert A['phi'].shape[3] == REPEATS
    return A, records


def summarize(runs, fits, stage, out, reps):
    out.mkdir(parents=True, exist_ok=False)
    fit = {c: json.loads((fits / f'{c}.json').read_text()) for c in MODELS}
    dataset_meta = {d: json.loads((fits / f'{d}.json').read_text()) for d in FEATURES}
    summary = dict(schema_version=1, stage=stage, design=dict(background_rows=B, epsilon=EPS, coverage_grid=COVERAGES,
                                                             bootstrap_reps=reps, datasets=dataset_meta,
                                                             status_codes=STATUS, features=FEATURES),
                   fits=fit, references={}, cells=[], runs={})
    allcases, allcounts = [], []
    for cell in MODELS:
        A, rec = load_cases(runs, fits, stage, cell)
        if A is None:
            if stage == 'test':
                raise ValueError(f'Missing {cell}')
            continue
        dataset = cell.split('-')[0]
        C, P, truth = A['counts'], A['phi'], A['exact']
        N, _, _, R, _, _ = P.shape
        assert np.unique(A['group_id']).size == N
        weights = bootstrap(stage, dataset, N, reps)
        info = exact_info(truth)
        ref = {k: quantiles(A['check'][:, i]) for i, k in enumerate(REF_CHECKS)}
        ref.update(case_count=N, references_exact_status={key: counts(info['status'] == key)
                                                         for key in ('unique', 'tied', 'null')},
                   direct_verification_predictor_rows=counts(A['ref_direct_rows']))
        summary['references'][cell] = ref
        sum_case_cpu = float(A['case_time'][:, 1].sum())
        sum_ref_cpu = float(A['ref_time'][:, 1].sum())
        summary['runs'][cell] = dict(records=rec, sum_case_cpu_s=sum_case_cpu, sum_ref_cpu_s=sum_ref_cpu)
        fixed = dict(cell=np.repeat(cell, N), dataset=np.repeat(dataset, N), case_id=A['xraw'],
                     position=A['position'], cluster_id=A['group_id'])
        df = pd.DataFrame(fixed | dict(exact=list(truth), score=A['score'], baseline=A['baseline'],
                                       exact_status=info['status'], exact_abs_max=info['maxabs'],
                                       exact_l1=info['l1'], exact_abs_gap=info['gap'],
                                       reference_direct_rows=A['ref_direct_rows'],
                                       ref_wall_s=A['ref_time'][:, 0], ref_cpu_s=A['ref_time'][:, 1],
                                       case_wall_s=A['case_time'][:, 0], case_cpu_s=A['case_time'][:, 1]) |
                          {key: A['check'][:, j] for j, key in enumerate(REF_CHECKS)})
        allcases.append(df)
        episode_frames = []
        for mi, method in enumerate(METHODS):
            for ki, K in enumerate(A['caps'][0]):
                k = int(K)
                src = P[:, mi, ki]
                h = C[:, mi, ki]
                keys = A['tie_key'][:, mi, ki]
                ss, ep, bc = reduce_cell(cell, method, k, src, h, truth, info, keys, weights,
                                          A['split_unique'][:, mi, ki], dataset, fit[cell])
                summary['cells'].append(ss)
                allcounts.append(pd.DataFrame(fixed | bc | dict(estimator=method, k=k)))
                eframe = dict({i: np.repeat(j, R) for i, j in fixed.items()}, estimator=method,
                              k=k, replicate=np.tile(np.arange(R), N), tie_key=keys.ravel())
                for bi, name in enumerate(('full', 'half_a', 'half_b')):
                    eframe[f'{name}_phi'] = list(src[:, :, bi].reshape(N * R, -1))
                    eframe[f'{name}_seed_words'] = list(A['seed_words'][:, mi, ki, :, bi].reshape(N * R, -1))
                    for j, v in enumerate(COST_COLUMNS):
                        eframe[f'{name}_{v}'] = h[:, :, bi, j].ravel()
                eframe.update({i: j.ravel() for i, j in ep.items()})
                episode_frames.append(pd.DataFrame(eframe))
        pd.concat(episode_frames, ignore_index=True).to_parquet(out / f'episodes-{cell}.parquet',
                                                               compression='zstd', index=False)
        print(f'{cell}: {N} cases x {R} repeats reduced', flush=True)
    (out / 'summary.json').write_text(json.dumps(summary, indent=2, allow_nan=False, default=_numpy) + '\n')
    pd.concat(allcases, ignore_index=True).to_parquet(out / 'cases.parquet', compression='zstd', index=False)
    pd.concat(allcounts, ignore_index=True).to_parquet(out / 'case_counts.parquet', compression='zstd', index=False)


def _numpy(x):
    if isinstance(x, (np.integer, np.floating)):
        return x.item()
    raise TypeError(type(x))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runs', type=Path, required=True)
    p.add_argument('--fits', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--stage', choices=('pilot', 'test'), default='test')
    p.add_argument('--bootstrap', type=int, default=NBOOT)
    a = p.parse_args()
    if a.stage == 'test' and a.bootstrap != NBOOT:
        p.error('main-test bootstrap count is frozen')
    with threadpool_limits(1):
        summarize(a.runs, a.fits, a.stage, a.out, a.bootstrap)


if __name__ == '__main__':
    main()
