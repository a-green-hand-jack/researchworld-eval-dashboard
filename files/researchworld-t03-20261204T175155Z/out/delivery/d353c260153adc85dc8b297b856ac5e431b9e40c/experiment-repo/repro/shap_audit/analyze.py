"""Analyze complete six-cell SHAP audit; never pool seeds as independent rows."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from .data import SOURCES
from .estimate import METHODS, REPEATS
from .run import MODELS

BOOT_SEED = 2308
N_BOOT = 4000
ATOL_REASON = 1e-10
FLOOR_L1 = 1e-10
REL_TOL = .10
TIE_TOL = .01
TARGET = .95
TOLERANCES = (.05, .10, .20)
GAP_BOUNDS = (0., .02, .10, np.inf)
LABELS = dict(german='German Credit', acs='ACSIncome (CA 2024)', pima='Pima Diabetes',
              forest='Random forest', mlp='MLP', kernel='Optimized KernelSHAP',
              leverage='LeverageSHAP', permutation='Permutation SHAP')


def reason(phi):
    """Integer means (feature, sign); 2d is the no-nonzero-reason sentinel."""
    mag = np.abs(phi)
    max_mag = np.max(mag, axis=-1)
    top = np.argmax(mag >= max_mag[..., None] - ATOL_REASON, axis=-1)
    v = np.take_along_axis(phi, top[..., None], axis=-1)[..., 0]
    return np.where(max_mag <= ATOL_REASON, 2 * phi.shape[-1], 2 * top + (v > 0))


def top_signed(phi, k=3):
    mag = np.abs(phi)
    top = np.argsort(-mag, axis=-1, kind='stable')[..., :k]
    val = np.take_along_axis(phi, top, axis=-1)
    return np.where(np.abs(val) <= ATOL_REASON, 2 * phi.shape[-1], 2 * top + (val > 0))


def gap(phi):
    mag = np.abs(phi)
    top = np.sort(mag, axis=-1)[..., -2:]
    return (top[..., 1] - top[..., 0]) / np.maximum(FLOOR_L1, mag.sum(axis=-1))


def errors(estimate, reference):
    """Broadcast reference over repetitions (and any leading condition axes)."""
    mass = np.maximum(FLOOR_L1, np.abs(reference).sum(axis=-1))
    signed = reason(estimate)
    ref_signed = reason(reference)
    abs_l1 = np.abs(estimate - reference).sum(axis=-1)
    rel_l1 = abs_l1 / mass
    d = estimate.shape[-1]
    rr = np.broadcast_to(reference, estimate.shape)
    winner = np.minimum(d - 1, signed // 2)
    corresponding = np.take_along_axis(rr, winner[..., None], axis=-1)[..., 0]
    reason_match = signed == ref_signed
    near_tie_match = reason_match | ((signed != 2 * d) & (ref_signed != 2 * d) &
                                    (np.abs(corresponding) > ATOL_REASON) &
                                    ((signed % 2) == (corresponding > 0)) &
                                    (np.max(np.abs(reference), axis=-1) - np.abs(corresponding)
                                     <= TIE_TOL * mass + ATOL_REASON))
    est3, ref3 = top_signed(estimate), top_signed(reference)
    eligible = ref3 != 2 * d
    recovered = np.any(ref3[..., :, None] == est3[..., None, :], axis=-1) & eligible
    valid = eligible.sum(axis=-1)
    recall_at3 = np.where(valid > 0, recovered.sum(axis=-1) / np.maximum(1, valid), reason_match)
    return dict(signed_top1=reason_match, rel_l1=rel_l1, abs_l1_pp=100 * abs_l1, signed_top3_recall=recall_at3,
                vector_pass=rel_l1 <= REL_TOL, joint=reason_match & (rel_l1 <= REL_TOL),
                near_tie_signed_top1=near_tie_match,
                near_tie_joint=near_tie_match & (rel_l1 <= REL_TOL)), signed, ref_signed


def symmetric_distance(a, b):
    ma, mb = np.abs(a).sum(axis=-1), np.abs(b).sum(axis=-1)
    return np.abs(a - b).sum(axis=-1) / np.maximum(FLOOR_L1, .5 * (ma + mb))


def pair_counts(signed, signed_ok):
    """Exact U-statistic counts over all unordered distinct seed pairs per case."""
    n = signed.shape[-1]
    ii, jj = np.triu_indices(n, k=1)
    agreement = signed[:, ii] == signed[:, jj]
    agrees = agreement.sum(axis=1)
    wrong = (agreement & ~signed_ok[:, ii]).sum(axis=1)
    return agrees, wrong, len(ii)


@lru_cache(maxsize=None)
def boot_weights(n):
    return np.random.default_rng(np.random.SeedSequence([BOOT_SEED, n])).multinomial(
        n, np.full(n, 1 / n), size=N_BOOT).astype(np.float64)


def interval(case_mean, bounded=False):
    v = np.asarray(case_mean, dtype=np.float64)
    n = len(v)
    if n == 0:
        return np.nan, np.nan, np.nan
    point = float(v.mean())
    if n < 5:
        return point, np.nan, np.nan
    # Boundary intervals: at all-success/all-failure, a percentile cluster
    # bootstrap degenerates. The exact zero-event binomial bound on observing
    # an imperfect/perfect case is conservative for the fractional case mean.
    if bounded and np.all(v == 1):
        return point, .025 ** (1 / n), 1.
    if bounded and np.all(v == 0):
        return point, 0., 1. - .025 ** (1 / n)
    bs = boot_weights(n) @ v / n
    lo, hi = np.quantile(bs, [.025, .975])
    return point, float(lo), float(hi)


def ratio(num, den, max_per_case):
    """Ratio of equal-case means; resample numerator AND denominator together."""
    n = len(num)
    if den.sum() == 0:
        return np.nan, np.nan, np.nan
    point = float(num.sum() / den.sum())
    if n < 5:
        return point, np.nan, np.nan
    w = boot_weights(n)
    dn = w @ den
    bs = (w @ num)[dn > 0] / dn[dn > 0]
    lo, hi = np.quantile(bs, [.025, .975])
    # When no wrong agreement (or no correct agreement) was observed, the
    # bootstrap has no variation at that boundary. Bonferroni-combine a
    # Clopper-Pearson zero-event bound and a Hoeffding lower bound on coverage.
    coverage_lcb = den.mean() / max_per_case - np.sqrt(np.log(40.) / (2 * n))
    if point in (0., 1.):
        rare = min(1., (1. - .025 ** (1 / n)) / coverage_lcb) if coverage_lcb > 0 else 1.
        if point == 0.:
            hi = rare
        else:
            lo = 1. - rare
    return point, float(lo), float(hi)


def error_difference(single_error, wrong, agree, pair_n):
    """Ungated error minus conditional gated error with paired case weights."""
    if agree.sum() == 0:
        return np.nan, np.nan, np.nan
    n = len(agree)
    ungated = float(np.mean(single_error))
    gated = float(wrong.sum() / agree.sum())
    point = ungated - gated
    if n < 5:
        return point, np.nan, np.nan
    if (np.all(single_error == 0.) and gated == 0.) or (np.all(single_error == 1.) and gated == 1.):
        # Three Bonferroni bounds: the zero event for each policy's numerator
        # and the gate's coverage, also valid for two caps with different seeds.
        tail = .05 / 3
        u = 1 - tail ** (1 / n)
        coverage_lcb = agree.mean() / pair_n - np.sqrt(np.log(1 / tail) / (2 * n))
        g = min(1., u / coverage_lcb) if coverage_lcb > 0 else 1.
        return (point, -g, u) if ungated == 0. else (point, -u, g)
    w = boot_weights(n)
    dn = w @ agree
    with_agreement = dn > 0
    bs = (w @ single_error / n)[with_agreement] - (w @ wrong)[with_agreement] / dn[with_agreement]
    lo, hi = np.quantile(bs, [.025, .975])
    return point, float(lo), float(hi)


def with_interval(metric, ci):
    return dict(metric=metric, estimate=ci[0], lo=ci[1], hi=ci[2])


def cell_keys(meta, method=None, cap=None, pairs=None):
    ds, md = meta['dataset'], meta['model']
    out = dict(dataset=ds, model=md, dataset_label=LABELS[ds], model_label=LABELS[md])
    if method is not None:
        out.update(method=method, method_label=LABELS.get(method, method))
    if cap is not None:
        b = meta['b_size']
        out.update(cap_interior=int(cap), path_pairs_nominal=int(pairs), b_size=b,
                   cap_rows=int(b * (int(cap) + 1) + 1))
    return out


def validate_run(f, z, meta, phi, ref, active, sampled, unique, exact):
    """Check identity, full sizes, leakage, accounting and exact branch claims."""
    if f.stem != f"{meta['dataset']}_{meta['model']}":
        raise ValueError(f'Mislabeled cell {f.name}')
    caps = z['caps']
    if not np.array_equal(z['methods'], np.array(METHODS)) or not np.array_equal(caps, 2 * (len(z['feature'])-1) * z['pairs']):
        raise ValueError(f'Unexpected method or cap axis: {f.name}')
    cell_shape = (192, len(caps), len(METHODS), REPEATS)
    if phi.shape != (*cell_shape, len(z['feature'])) or ref.shape != (192, len(z['feature'])):
        raise ValueError(f'Invalid audit shape: {f.name}')
    if z['phi_panel'].shape != (48, 3, 4, len(z['feature'])) or z['cpu_ms'].shape != (12, len(caps), len(METHODS), 3):
        raise ValueError(f'Incomplete sensitivity or timing fixture: {f.name}')
    if not (np.isfinite(phi).all() and np.isfinite(ref).all() and np.isfinite(z['phi_panel']).all()):
        raise ValueError(f'Nonfinite attribution: {f.name}')
    fit, test, case = (z[k] for k in ('fit_row_id', 'test_row_id', 'row_id'))
    if (np.intersect1d(fit, test).size or not np.all(np.isin(case, test)) or len(np.unique(case)) != 192
        or not np.all(np.isin(z['b_row_id'], fit)) or not np.all(np.isin(z['panel_row_id'], fit))):
        raise ValueError(f'Invalid sample IDs: {f.name}')
    cap = caps[None, :, None, None]
    if np.any(unique > sampled) or np.any(sampled > cap):
        raise ValueError(f'Interior query cap violated: {f.name}')
    full_masks = np.maximum(0, (1 << active.astype(np.int64)) - 2)
    if not np.all(exact == (full_masks[:, None, None, None] <= cap)):
        raise ValueError(f'Invalid exact fallback gating: {f.name}')
    row_cap = meta['b_size'] * (caps + 1) + 1
    if np.any(z['timing_rows'] > row_cap[None, :, None, None]):
        raise ValueError(f'Timing run exceeds charged ceiling: {f.name}')
    predicted_delta = z['fx'] - z['base']
    if (np.max(np.abs(phi.sum(axis=-1) - predicted_delta[:, None, None, None])) > 5e-9
        or np.max(np.abs(ref.sum(axis=-1) - predicted_delta)) > 5e-9):
        raise ValueError(f'Invalid efficiency identity: {f.name}')
    if np.any(exact):
        deviations = np.abs(phi - ref[:, None, None, None, :])
        if np.max(deviations[exact]) > 5e-9:
            raise ValueError(f'Exact branch disagrees with independent reference: {f.name}')


def analyze_cell(f):
    summary, contrasts, strata, timings, panel, gate, average, diagnostics, profiles, vector_pairs, variability, releases = (
        [] for _ in range(12))
    z = np.load(f, allow_pickle=False)
    m = json.loads(str(z['meta']))
    if m['pilot'] or m['n_audit'] != 192 or z['phi'].shape[3] != REPEATS:
        raise ValueError(f'Not a complete audit cell: {f}')
    ref = z['phi_ref']
    n, d = ref.shape
    ref_gap = gap(ref)
    score = z['phi']
    phis_panel = z['phi_panel']
    covers = z['row_id']
    assert len(np.unique(covers)) == n
    n_panel = phis_panel.shape[0]
    ai, bi = np.array(list(itertools.combinations(range(phis_panel.shape[2]), 2))).T
    b32 = phis_panel[:, list(z['panel_sizes']).index(32)]
    exact_b_flip = (reason(b32[:, ai]) != reason(b32[:, bi])).mean(axis=1)
    exact_b_dist = symmetric_distance(b32[:, ai], b32[:, bi]).mean(axis=1)
    keys0 = cell_keys(m)
    b = m['b_size']
    n_masks, n_unique, active, rank, is_exact = (z[k] for k in
        ('n_masks', 'n_unique', 'n_active', 'rank', 'exact_fallback'))
    validate_run(f, z, m, score, ref, active, n_masks, n_unique, is_exact)
    cases_ref = dict(ref_tie_n=int((ref_gap <= TIE_TOL).sum()), ref_no_reason_n=int((reason(ref) == 2*d).sum()),
                     ref_norm_floor_n=int((np.abs(ref).sum(axis=-1) <= FLOOR_L1).sum()),
                     max_ref_efficiency_error=float(np.max(np.abs(ref.sum(axis=-1) - z['fx'] + z['base']))),
                     max_run_efficiency_error=float(np.max(np.abs(score.sum(axis=-1) -
                                                                  z['fx'][:, None, None, None] + z['base'][:, None, None, None]))))
    for k, (cap, pairs) in enumerate(zip(z['caps'], z['pairs'])):
        for j, method in enumerate(z['methods']):
            x = score[:, k, j]
            stats, label, true_label = errors(x, ref[:, None, :])
            signed_ok = stats['signed_top1']
            agreed, wrong, pair_n = pair_counts(label, signed_ok)
            keys = cell_keys(m, method, cap, pairs)
            d_in = n_masks[:, k, j]
            u_in = n_unique[:, k, j]
            ar = b * (u_in + 1) + 1
            rs = rank[:, k, j]
            is_exact0 = is_exact[:, k, j]
            diagnostics.append(dict(**keys, cases=n, repeats=REPEATS,
                                    exact_fallback_runs=int(is_exact0.sum()),
                                    rank_deficient_runs=int(((rs >= 0) & (rs < active[:, None]-1)).sum()),
                                    unique_rows_mean=float(ar.mean()), unique_rows_min=int(ar.min()),
                                    unique_rows_median=float(np.median(ar)), unique_rows_max=int(ar.max()),
                                    interior_draws_mean=float(d_in.mean()),
                                    repeated_interiors_mean=float((d_in - u_in).mean()), **cases_ref))
            coverage = dict(cases=n, repeats=REPEATS, pairs_per_case=pair_n,
                            agree_n=int(agreed.sum()), wrong_agreement_n=int(wrong.sum()),
                            pair_n=n * pair_n, cases_any_agreement=int(np.sum(agreed > 0)),
                            cases_any_wrong_agreement=int(np.sum(wrong > 0)))
            all_ci = {metric: interval(v.mean(axis=-1), bounded=v.dtype == bool) for metric, v in stats.items()}
            all_ci['signed_top1_error'] = interval((~signed_ok).mean(axis=-1), bounded=True)
            all_ci['signed_repeat_agreement'] = interval(agreed / pair_n, bounded=True)
            all_ci['wrong_given_agreement'] = ratio(wrong, agreed, pair_n)
            all_ci['wrong_and_agreement'] = interval(wrong / pair_n, bounded=True)
            all_ci['single_minus_gated_signed_error'] = error_difference(
                (~signed_ok).mean(axis=-1), wrong, agreed, pair_n)
            all_ci['rel_gap_guarantee'] = interval((stats['rel_l1'] < ref_gap[:, None]).mean(axis=-1), bounded=True)
            all_ci['signed_accuracy_gap'] = interval(agreed / pair_n - signed_ok.mean(axis=-1))
            for metric in ('joint', 'signed_top1', 'vector_pass'):
                per = stats[metric].sum(axis=-1)
                for k_lo, k_hi in ((0, REPEATS//2), (REPEATS//2+1, REPEATS-2),
                                   (REPEATS-1, REPEATS-1), (REPEATS, REPEATS)):
                    ci = interval((k_lo <= per) & (per <= k_hi), bounded=True)
                    profiles.append(dict(**keys, cases=n, repeats=REPEATS, min_pass_draws=k_lo,
                                         max_pass_draws=k_hi, **with_interval(metric, ci)))
            for t in TOLERANCES:
                ok = stats['rel_l1'] <= t
                all_ci[f'vector_pass_{t:.2f}'] = interval(ok.mean(axis=-1), bounded=True)
                all_ci[f'joint_{t:.2f}'] = interval((ok & signed_ok).mean(axis=-1), bounded=True)
            for metric, ci in all_ci.items():
                rule = 'not_applicable'
                if metric == 'joint':
                    rule = 'above' if ci[1] > TARGET else 'below' if ci[2] < TARGET else 'not_resolved'
                summary.append(dict(**keys, **coverage, **with_interval(metric, ci), target_95_rule=rule))
            ii, jj = np.triu_indices(REPEATS, k=1)
            pair_dist = symmetric_distance(x[:, ii], x[:, jj])
            vector_ok = pair_dist <= REL_TOL
            for rule, accepted, one_ok in (
                ('vector_only', vector_ok, stats['vector_pass']),
                ('joint', vector_ok & (label[:, ii] == label[:, jj]), stats['joint']),
            ):
                n_acc = accepted.sum(axis=1)
                fail_i = accepted & ~one_ok[:, ii]
                fail_j = accepted & ~one_ok[:, jj]
                n_fail_tokens = fail_i.sum(axis=1) + fail_j.sum(axis=1)
                n_both_fail = (fail_i & fail_j).sum(axis=1)
                for name, ci in (
                    ('agreement', interval(n_acc / pair_n, bounded=True)),
                    ('random_member_fails_given_agreement', ratio(n_fail_tokens, 2 * n_acc, 2 * pair_n)),
                    ('both_members_fail_given_agreement', ratio(n_both_fail, n_acc, pair_n)),
                    ('symmetric_rel_l1', interval(pair_dist.mean(axis=1))),
                ):
                    vector_pairs.append(dict(**keys, rule=rule, cases=n, repeats=REPEATS, pair_n=n*pair_n,
                                             agree_n=int(n_acc.sum()), bad_members_n=int(n_fail_tokens.sum()),
                                             both_bad_n=int(n_both_fail.sum()), cases_any_agree=int(np.sum(n_acc > 0)),
                                             **with_interval(name, ci)))
            for name, eb, es in [('signed_flip', exact_b_flip, 1-agreed[:n_panel]/pair_n),
                                 ('symmetric_rel_l1', exact_b_dist, pair_dist[:n_panel].mean(axis=1))]:
                e_b = interval(eb, bounded=name == 'signed_flip')
                e_s = interval(es, bounded=name == 'signed_flip')
                variability.append(dict(**keys, cases=n_panel, panel_b=32, panel_pairs=len(ai),
                                        seed_pairs=pair_n, background_mean=e_b[0], background_lo=e_b[1],
                                        background_hi=e_b[2], seed_mean=e_s[0], seed_lo=e_s[1], seed_hi=e_s[2],
                                        **with_interval(name, interval(eb-es))))
            for g, (low, high) in enumerate(zip(GAP_BOUNDS[:-1], GAP_BOUNDS[1:])):
                ix = (ref_gap >= low) & (ref_gap < high)
                for metric in ('signed_top1', 'joint', 'near_tie_signed_top1', 'vector_pass'):
                    ci = interval(stats[metric][ix].mean(axis=-1), bounded=True)
                    strata.append(dict(**keys, gap_bin=g, gap_low=low, gap_high=high, cases=int(ix.sum()),
                                       repeats=REPEATS, **with_interval(metric, ci)))
            empirical_gap = gap(x)
            for t in (.02, .10, .20):
                accepted = empirical_gap >= t
                count = accepted.sum(axis=-1)
                for s in ('signed_top1', 'joint'):
                    correct = (accepted & stats[s]).sum(axis=-1)
                    ci = ratio(correct, count, REPEATS)
                    cv = interval(count / REPEATS, bounded=True)
                    gate.append(dict(**keys, gate_gap=t, cases=n, repeats=REPEATS,
                                     accepted_n=int(count.sum()), correct_n=int(correct.sum()),
                                     coverage=cv[0], coverage_lo=cv[1], coverage_hi=cv[2],
                                     **with_interval(s + '_given_gate', ci)))
            if k > 0:
                short = score[:, k-1, j]
                short_labels = reason(short)
                short_ok = short_labels == true_label
                ag, wa, nev = pair_counts(short_labels, short_ok)
                coverage_ci = interval(ag / nev, bounded=True)
                wrong_ci = ratio(wa, ag, nev)
                long_err = all_ci['signed_top1_error']
                # With the same charged ceiling as one long run, two short
                # runs may abstain; do not impute a failure to abstentions.
                release_ci = error_difference((~signed_ok).mean(axis=-1), wa, ag, nev)
                releases.append(dict(**keys, gated_interior_cap_per_run=int(z['caps'][k-1]), cases=n,
                                     pairs_per_case=nev, pair_n=n*nev, agree_n=int(ag.sum()), wrong_agree_n=int(wa.sum()),
                                     gate_rows_mean=float(b * (2 * n_unique[:, k-1, j].mean() + 1) + 1),
                                     single_rows_mean=float(ar.mean()),
                                     cases_any_agree=int((ag > 0).sum()), gate_coverage=coverage_ci[0],
                                     gate_coverage_lo=coverage_ci[1], gate_coverage_hi=coverage_ci[2],
                                     gate_error=wrong_ci[0], gate_error_lo=wrong_ci[1], gate_error_hi=wrong_ci[2],
                                     single_error=long_err[0], single_error_lo=long_err[1], single_error_hi=long_err[2],
                                     **with_interval('single_minus_gated_signed_error', release_ci)))
                avg = .5 * (short[:, 0::2] + short[:, 1::2])
                compare, _, _ = errors(avg, ref[:, None, :])
                short_unique = n_unique[:, k-1, j]
                avg_rows = b * (short_unique[:, 0::2] + short_unique[:, 1::2] + 1) + 1
                for s in ('signed_top1', 'vector_pass', 'joint', 'rel_l1'):
                    aa = compare[s].mean(axis=1)
                    bb = stats[s].mean(axis=1)
                    ci = interval(aa - bb)
                    sa = interval(aa, bounded=compare[s].dtype == bool)
                    sb = interval(bb, bounded=stats[s].dtype == bool)
                    average.append(dict(**keys, lower_cap=int(z['caps'][k-1]), cases=n, paired_averages=REPEATS//2,
                                        longer_repeats=REPEATS, avg_rows=float(avg_rows.mean()),
                                        longer_rows=float(ar.mean()), avg_estimate=sa[0], avg_lo=sa[1], avg_hi=sa[2],
                                        longer_estimate=sb[0], longer_lo=sb[1], longer_hi=sb[2],
                                        **with_interval(s, ci)))
            ct, wt, tr = (z[name][:, k, j] for name in ('cpu_ms', 'wall_ms', 'timing_rows'))
            timings.append(dict(**keys, n_cases=len(ct), reps=ct.shape[1],
                                cpu_median_ms=float(np.median(ct)), cpu_p90_ms=float(np.quantile(ct, .9)),
                                wall_median_ms=float(np.median(wt)), wall_p90_ms=float(np.quantile(wt, .9)),
                                rows_mean=float(tr.mean())))
    for metric in ('joint', 'signed_top1', 'vector_pass', 'rel_l1'):
        case_grid = np.stack([errors(score[:, k, j], ref[:, None, :])[0][metric].mean(axis=-1)
                              for k in range(len(z['caps'])) for j in range(len(METHODS))]).reshape(
                                  len(z['caps']), len(METHODS), n)
        for k, (cap, pairs) in enumerate(zip(z['caps'], z['pairs'])):
            for a, c in ((1, 0), (1, 2), (0, 2)):
                contrasts.append(dict(**cell_keys(m, METHODS[a], cap, pairs), other_method=METHODS[c],
                                      other_cap=int(cap), contrast_kind='method_minus_method', cases=n,
                                      **with_interval(metric, interval(case_grid[k, a] - case_grid[k, c]))))
            if k > 0:
                for j in range(len(METHODS)):
                    for base_index, kind in ((0, 'cap_minus_lowest'), (k-1, 'cap_minus_previous')):
                        if kind == 'cap_minus_previous' and k == 1:
                            continue
                        contrasts.append(dict(**cell_keys(m, METHODS[j], cap, pairs), other_method=METHODS[j],
                                              other_cap=int(z['caps'][base_index]), contrast_kind=kind, cases=n,
                                              **with_interval(metric, interval(case_grid[k, j] - case_grid[base_index, j]))))
    ct, wt = z['exact_cpu_ms'], z['exact_wall_ms']
    timings.append(dict(**cell_keys(m, 'exact_reference'), n_cases=len(ct), reps=1,
                        cpu_median_ms=float(np.median(ct)), cpu_p90_ms=float(np.quantile(ct, .9)),
                        wall_median_ms=float(np.median(wt)), wall_p90_ms=float(np.quantile(wt, .9))))
    for q, s in enumerate(z['panel_sizes']):
        a = phis_panel[:, q]
        n_panel, n_b = a.shape[:2]
        # All unordered pairs of independent panel draws at the same size.
        ai, bi = np.array(list(itertools.combinations(np.arange(n_b), 2))).T
        af, bf = a[:, ai], a[:, bi]
        r = reason(af) != reason(bf)
        abs_err = np.abs(af - bf).sum(axis=-1)
        for metric, mat in [('exact_signed_flip', r), ('symmetric_rel_l1', symmetric_distance(af, bf)),
                            ('exact_abs_l1_pp', 100 * abs_err)]:
            pms = mat.mean(axis=0)
            ci = interval(mat.mean(axis=1), bounded=mat.dtype == bool)
            panel.append(dict(**keys0, size=int(s), n_cases=n_panel, panels=n_b, pairs=len(ai),
                              min_panel_pair_mean=float(pms.min()), max_panel_pair_mean=float(pms.max()),
                              **with_interval(metric, ci)))
    context = dict(**keys0, **{k: v for k, v in m.items()
                             if k not in ('dataset', 'model', 'model_metrics', 'model_parameters', 'fit_warnings')},
                   **m['model_metrics'], warnings='; '.join(m['fit_warnings']), **cases_ref)
    return dict(summary=summary, contrasts=contrasts, gap_strata=strata, timing=timings,
                background=panel, gap_gate=gate, averaging=average, diagnostics=diagnostics,
                case_profiles=profiles, vector_pairs=vector_pairs, variability_contrast=variability,
                matched_release=releases, models=[context])


def paired_models(run_directory, dataset):
    """Same case and budget, different fitted model and exact target."""
    a, b = (np.load(run_directory / f'{dataset}_{name}.npz', allow_pickle=False)
            for name in ('mlp', 'forest'))
    if not np.array_equal(a['row_id'], b['row_id']) or not np.array_equal(a['b_row_id'], b['b_row_id']):
        raise ValueError('Model contrast requires identical case and background IDs')
    a_phi, b_phi = a['phi'], b['phi']
    a_ref, b_ref = a['phi_ref'][:, None, :], b['phi_ref'][:, None, :]
    metadata = json.loads(str(a['meta']))
    rows = []
    for k, (cap, p) in enumerate(zip(a['caps'], a['pairs'])):
        for j, method in enumerate(METHODS):
            ae = errors(a_phi[:, k, j], a_ref)[0]
            be = errors(b_phi[:, k, j], b_ref)[0]
            for metric in ('joint', 'signed_top1', 'vector_pass', 'rel_l1'):
                ci = interval(ae[metric].mean(axis=1) - be[metric].mean(axis=1))
                rows.append(dict(**cell_keys(metadata, method, cap, p), other_model='forest',
                                 cases=len(a_ref), **with_interval(metric, ci)))
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runs', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    results = {}
    manifest = {}
    a.out.mkdir(parents=True, exist_ok=True)
    with threadpool_limits(limits=1):
        for ds, model in itertools.product(SOURCES, MODELS):
            f = a.runs / f'{ds}_{model}.npz'
            with f.open('rb') as handle:
                digest = hashlib.file_digest(handle, 'sha256').hexdigest()
            manifest[f.name] = dict(sha256=digest, bytes=f.stat().st_size)
            for table, rows in analyze_cell(f).items():
                results.setdefault(table, []).extend(rows)
        results['model_contrasts'] = [row for ds in SOURCES for row in paired_models(a.runs, ds)]
    joints = pd.DataFrame(results['summary']).query('metric == "joint"')
    overview = []
    for p, group in joints.groupby('path_pairs_nominal', sort=True):
        rules = group.target_95_rule.value_counts()
        overview.append(dict(path_pairs_nominal=int(p), configurations=len(group),
                             above=int(rules.get('above', 0)), below=int(rules.get('below', 0)),
                             not_resolved=int(rules.get('not_resolved', 0)),
                             joint_min=float(group.estimate.min()), joint_max=float(group.estimate.max()),
                             min_rows_cap=int(group.cap_rows.min()), max_rows_cap=int(group.cap_rows.max())))
    results['budget_overview'] = overview
    for table, rows in results.items():
        pd.DataFrame(rows).to_csv(a.out / f'{table}.csv', index=False, float_format='%.10g')
    context = pd.DataFrame(results['models'])
    resources = dict(cells=len(context), audit_cpu_hours=float(context.run_cpu_sec.sum() / 3600),
                     elapsed_sum_hours=float(context.run_wall_sec.sum() / 3600),
                     longest_cell_hours=float(context.run_wall_sec.max() / 3600),
                     audit_rows=int(context.n_audit.sum()),
                     audit_dataset_cases=int(context.groupby('dataset').n_audit.first().sum()),
                     solver_repeats=REPEATS,
                     audit_seed_estimates=int((joints.cases * joints.repeats).sum()),
                     signed_seed_pair_comparisons=int(joints.pair_n.sum()), boot_repeats=N_BOOT,
                     pointwise_interval_level=.95, joint_target=TARGET, vector_threshold=REL_TOL,
                     near_tie_threshold=TIE_TOL)
    (a.out / 'resource-summary.json').write_text(json.dumps(resources, indent=2) + '\n')
    (a.out / 'run-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(resources), flush=True)


if __name__ == '__main__':
    main()
