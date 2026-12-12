#!/usr/bin/env python3
"""Generate the review-stage manifests and an explicitly proxy sizing exercise.

This is not the scientific experiment; it models independent paired-block
mean differences and within-block discordance to preflight the decision rule.
"""
from itertools import product
import json
from pathlib import Path

import numpy as np
from scipy.stats import t

OUT = Path(__file__).resolve().parent
N_BLOCKS = 256
CHOICE_BLOCKS = 768
N_TRIALS = 4000
TARGET_COVER = 'D10-P03-N399-FAR'
TARGET_BLIND = 'D10-P03-N099-FAR'
TARGET_FINITE = 'D10-P03-N1599-FAR'
TARGET_OVERLAP = 'D10-P03-N1599-OVERLAP'
CHOICE_CELLS = (TARGET_FINITE, TARGET_OVERLAP)
OVERLAP_CELLS = (TARGET_OVERLAP, 'D10-P03-N399-OVERLAP')


def dump(name, data):
    (OUT / name).write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')


def proxy_oc(rng, margin, shift, width, rows, boundary_size):
    # Bounded uniform dynamic between-block effects about the true mean.
    # Actual block variability and discordance are not yet measured.
    delta = margin + shift + rng.uniform(-width, width, (N_TRIALS, N_BLOCKS))
    if boundary_size:
        # Acceptance-change model is signed to allow a boundary cutoff to shrink
        # in some blocks, even though the least sparse regime often expands it.
        discordance = .65
    else:
        discordance = .55
    p_gain = .5 * (discordance + delta)
    p_loss = .5 * (discordance - delta)
    if not (p_gain.min() >= 0 and p_loss.min() >= 0):
        raise ValueError('infeasible discordance assumptions')
    positive = rng.binomial(rows, p_gain)
    negative = rng.binomial(rows - positive, p_loss / (1 - p_gain))
    pair = (positive - negative) / rows
    halfspan = t.ppf(.9875, N_BLOCKS - 1) * pair.std(axis=1, ddof=1) / np.sqrt(N_BLOCKS)
    reject = pair.mean(axis=1) - halfspan > margin
    return int(reject.sum()), float(np.quantile(halfspan, .95))


def choice_proxy(rng, scenario, include_plain):
    """Preflight full eligibility + equivalence + size rule on paired block summaries."""
    # Columns are C_I,C_B,V_I,V_B; rows are HX-S,HX-F,(HX-P).
    mean = np.array([[.906, .906, .24, .35]] * (3 if include_plain else 2))
    peer = 2 if include_plain else 1
    if scenario == 'null-ok-coverage-borderline-size':
        mean[1:, 3] -= .02
    elif scenario == 'null-unequal-coverage':
        mean[1:, 3] -= .04
        mean[1:, 1] -= .02
    elif scenario == 'null-opposite-reference-cost':
        mean[1:, 3] -= .04
        mean[1:, 2] += .01
    elif scenario == 'alternative-comparable-smaller':
        mean[peer, 3] -= .04
    elif scenario == 'alternative-one-eligible':
        mean[peer, 1] = .84
    else:
        raise ValueError(scenario)
    q = t.ppf(1 - .05 / 44, CHOICE_BLOCKS - 1) / np.sqrt(CHOICE_BLOCKS)

    def interval(x):
        ctr, w = x.mean(axis=1), q * x.std(axis=1, ddof=1)
        return ctr - w, ctr + w, w

    paired_widths, absolute_widths = [], []
    passes = 0
    for _ in range(N_TRIALS // 200):
        # Shared and arm-specific bounded fluctuations; no clipping or fitting on
        # test rows; fixed positive between-arm dependence at block level.
        common = rng.choice([-1., 1.], size=(200, CHOICE_BLOCKS, 1, 4)) * .025
        own = rng.choice([-1., 1.], size=(200, CHOICE_BLOCKS, len(mean), 4)) * .042
        x = mean + common + own
        if x.min() < 0 or x.max() > 1:
            raise ValueError('infeasible proxy range')
        lx, ux, wx = interval(x[..., :2])
        absolute_widths.extend(wx.max(axis=(1, 2)))
        meets = (lx > .88).all(axis=2)
        fails = (ux < .88).any(axis=2)
        size_call = np.zeros(200, dtype=bool)
        for j in range(1, len(mean)):
            lo, hi, width = interval(x[:, :, j] - x[:, :, 0])
            paired_widths.extend(width.max(axis=1))
            equivalent = ((lo[:, :2] >= -.02) & (hi[:, :2] <= .02)).all(axis=1)
            eligible = meets[:, j] & meets[:, 0] & equivalent

            def smaller(upper):
                return ((upper[:, 2] < -.02) & (upper[:, 3] <= .01) |
                        (upper[:, 3] < -.02) & (upper[:, 2] <= .01))

            size_call |= eligible & (smaller(hi) | smaller(-lo))
        event = (meets[:, 0] & fails[:, peer]) if scenario == 'alternative-one-eligible' else size_call
        passes += int(event.sum())
    return passes, float(np.quantile(absolute_widths, .95)), float(np.quantile(paired_widths, .95))


synth_main = [f'D{d}-P{p}-N{n}-{g}' for d, p, n, g in
              product((3, 10), ('03', '20'), ('099', '399', '1599'), ('NEAR', 'FAR'))]
controls = ['D3-P00-N399-INT', 'D10-P00-N399-INT']
real = [f'CIFAR10H-N{n}' for n in ('099', '399', '1599', '2499')]
cover = dict(id='C-COVER', kind='effect', target=TARGET_COVER,
             estimand='Mean within-block HX-S minus HX-P boundary whole-vector coverage.',
             unit='Independent fully redrawn simulation block.', endpoint='Coverage difference, probability units, denominator all boundary test cases.',
             intervention='Replace pooled cutoff with support-indexed cutoffs.', held_fixed='X, Y, fit, HX score, calibration cases and size, nominal target.',
             margin=.05, falsifier='Upper paired-block inference endpoint below .05 excludes the predeclared gain.',
             decision_rule='Primary: two-sided 97.5% paired-block t interval; support only if lower endpoint > .05.',
             failure_policy='Count infeasible cutoff as full stratum, not missing; unresolved missingness bounded as specified in protocol.')
blind = dict(id='C-BLIND', kind='mechanism', target=TARGET_BLIND,
             estimand='Mean within-block V_B(HX-B) minus V_B(HX-P); separately verify V_I difference is identically zero.',
             unit='Independent fully redrawn simulation block.', endpoint='Acceptance difference, probability units, denominator boundary reference probes for each X.',
             intervention='Replace threshold only for boundary candidates with threshold from HX-S.',
             held_fixed='Score, all cases, interior threshold, probe banks, predictor, denominators.', margin=.10,
             falsifier='If upper interval endpoint below .10, impractically small boundary-size change; nonzero interior change is an implementation failure.',
             decision_rule='Primary: exact zero interior membership difference and two-sided 97.5% paired-block t interval for boundary effect with lower endpoint > .10.',
             failure_policy='Retain full-stratum fallback. Reconcile exact-invariant failures before interpreting; bound unresolved missing cases.',
             rival='Ambient volume suffices practically because boundary-only changes in protection accept at most a negligible additional share of boundary candidates.',
             direct_readout='Separate candidate memberships for interior versus boundary and full-stratum fallback indicator.',
             signatures=[dict(cell=TARGET_BLIND, preferred=[.10, 1], rival=[-.05, .05], decisive=True)])
choice = dict(id='C-CHOICE', kind='effect', target='; '.join(CHOICE_CELLS),
             estimand='Equal-block method coverage means per group, paired A minus B coverage differences and paired A minus B size differences for each geometry.',
             unit='Independent fully redrawn simulation block.', endpoint='Conditional whole-vector coverage and normalized reference acceptance, probability units.',
             intervention='Change HX-S into HX-F with the same fit and support information, and compare plain pooling in OVERLAP.',
             held_fixed='Panel inputs, target, case/probe keys, predictor, score-fit and calibration training budgets, nominal 90% rule.',
             margin=.02, falsifier='At comparable reliability, interval excludes meaningful size gain or supports opposite preference; selectively larger sets or coverage gap block efficiency claim.',
             decision_rule='22 simultaneous intervals; joint group floors .88 and paired equivalence ±.02, then size superiority .02 and other-measure tolerance .01 (choice.md).',
             failure_policy='Retain all blocks including fallback/ties; classify unresolved or bound missing evidence with explicit denominators.')
shrink = dict(id='C-SHRINK', kind='effect', target='; '.join(CHOICE_CELLS),
              estimand='Equal-block HX-F2 minus HX-F20 paired differences in C_I, C_B, V_I, V_B.',
              unit='Independent fully redrawn simulation block.', endpoint='Observed whole-vector coverage by support and two reference acceptances, probability units.',
              intervention='Change only the fitted empirical CDF pseudo-count from 20 to 2.',
              held_fixed='Proper score-fit, calibration, evaluation, and probe keys; underlying HX score, candidate groups, calibration rank and tie rule.',
              margin=.02, falsifier='Boundary coverage gain below .02 in FAR or opposing interior/size changes qualify the material recovery account.',
              decision_rule='Descriptive paired 95% pointwise intervals, show HX-S for context, never select an arm into C-CHOICE.',
              failure_policy='Retain all blocks and track tied or saturated finite thresholds; unresolved missing evidence explicitly bounded.')
shift = dict(id='C-TRANSPORT', kind='effect', target='Main synthetic cells, separately by conditional law.',
             estimand='Paired target minus source coverage at altered prevalence (or altered boundary mechanism in stress).',
             unit='Independent fully redrawn simulation block.', endpoint='Marginal and per-support whole-vector coverage against known mixture weights.',
             intervention='Change mixture weights without within-support change; separately alter within-support face law.',
             held_fixed='Proper fit, calibration data, candidate score, cutoffs; within-group score law invariant for prevalence-only probe.',
             margin=.02, falsifier='Shift predictions and practical tradeoffs not seen within uncertainty; affine identity failure with matched estimates flags code.',
             decision_rule='Descriptive paired intervals, direct independent mixture verification and affine identity; no new confirmatory decision.',
             failure_policy='Absent positive group in frame is not zero coverage; report error codes and bound any unresolved missing cases.')
real_claim = dict(id='C-REAL', kind='effect', target='CIFAR-10H fixed image and vote-histogram benchmark splits.',
             estimand='Within-image variation in coverage and probe acceptance; split sample group counts and calibration fallbacks.',
             unit='Image, paired across methods, condition on fitted predictor and thresholds.', endpoint='Whole observed count-vector coverage and separate normalized reference-size functionals.',
             intervention='Apply alternative calibration/score configurations with same input predictor.',
             held_fixed='Data provenance, image IDs, shared fit and calibration budgets and size reference banks.',
             margin=.05, falsifier='No practically meaningful tradeoff in protected groups, including if competitors cover just as well at smaller sets.',
             decision_rule='Descriptive paired image intervals on frozen groups; no confirmatory pooling across real and simulation.',
             failure_policy='Record denominators, bound missingness, distinguish sparse outcomes from numeric failure; retain full-stratum fallbacks.')

dump('study_plan.json', dict(revision='design-v0.3', phase='pilot',
    split_unit='Synthetic independent block namespace or disjoint CIFAR10H image split; exact split enumeration in protocol.',
    splits=dict(pilot=[f'SYN-PILOT-{i:03}' for i in range(12)] + ['CIFAR10H-DEVELOPMENT'],
                evaluation=[f'SYN-EVAL-{i:03}' for i in range(CHOICE_BLOCKS)] + ['CIFAR10H-TEST']),
    contrasts=[cover, blind, choice, shrink, shift, real_claim]))

methods = [
    ('L1-P', 'competitive', 'TV with shared point predictor; pooled calibration', 'Javanmardi et al. Eq. (4)/Table 1; score-level reproduction'),
    ('H-P', 'isolation', 'Hellinger score; pooled calibration', 'protocol.md, fixed geometry baseline'),
    ('HX-P', 'isolation', 'feature-normalized Hellinger; pooled calibration', 'Angelopoulos & Bates §2.3 principle adapted to Hellinger'),
    ('MX-P', 'competitive', 'tangent Mahalanobis with regularized h-conditional second moment; pooled calibration', 'protocol.md, nonisotropic residual benchmark'),
    ('HX-X', 'competitive', 'feature-normalized Hellinger; feature-group calibration', 'Vovk §4 candidate taxonomy depending only on X'),
    ('HX-F', 'competitive', 'fixed pseudo-count 20 support-conditional CDF transform; pooled calibration; display HX-F20', 'protocol.md; residual standardization idea from Izbicki et al. §3.2; not HPD-split'),
    ('HX-F2', 'focal', 'fixed pseudo-count 2 support-conditional CDF transform; pooled calibration; descriptive sensitivity', 'choice.md; same score and calibration as HX-F except shrinkage'),
    ('H-S', 'isolation', 'Hellinger score; support-group calibration', 'Vovk §4 with candidate support taxonomy'),
    ('HX-S', 'focal', 'feature-normalized Hellinger; support-group calibration', 'Vovk §4 with candidate support taxonomy'),
    ('HX-B', 'focal', 'swap only boundary cutoff; diagnostic', 'protocol.md, geometry control, no recommended coverage guarantee'),
]
peer = [m[0] for m in methods if m[1] not in {'focal'}]
claims = [
    dict(id='C-COVER', mode='practical', status='active', focal='HX-S', references=peer, cells=synth_main + list(OVERLAP_CELLS) + controls),
    dict(id='C-BLIND', mode='component', status='active', focal='HX-B', references=['HX-P'], cells=synth_main + list(OVERLAP_CELLS) + controls),
    dict(id='C-CHOICE', mode='practical', status='active', focal='HX-S', references=['HX-F', 'HX-P'], cells=list(CHOICE_CELLS)),
    dict(id='C-SHRINK', mode='practical', status='active', focal='HX-F2', references=['HX-F'], cells=list(CHOICE_CELLS)),
    dict(id='C-TRANSPORT', mode='practical', status='active', focal='HX-S', references=peer, cells=synth_main),
    dict(id='C-REAL', mode='practical', status='active', focal='HX-S', references=peer, cells=real),
]
rows = [dict(claim=c['id'], cell=cell, method=method, status='planned',
             panel_id='common-inputs-v1', evaluator_id='wholevec-v1', budget_id='shared-cal-n-v1', config='design/protocol.md')
        for c in claims for cell in c['cells'] for method in [c['focal'], *c['references']]]
dump('baseline_matrix.json', dict(methods=[dict(id=i, role=r, variant=v, source=s) for i, r, v, s in methods], claims=claims, runs=rows))


def stage(name, count, minimum):
    return dict(name=name, input_units=count, min_units=minimum)


rng = np.random.default_rng(7328401)  # Original design proxies only.
choice_rng = np.random.default_rng(7328402)  # Fresh sizing after the 512-block joint-rule screen.
regimes = []
for cell in synth_main + list(OVERLAP_CELLS) + controls + real:
    is_real = cell in real
    ncal = int(cell.split('-N')[1].split('-')[0])
    role = 'decisive' if cell in {TARGET_BLIND, TARGET_COVER, *CHOICE_CELLS} else 'control' if cell in controls else 'stress'
    blocks = CHOICE_BLOCKS if cell in CHOICE_CELLS else N_BLOCKS
    row = dict(id=cell, role=role, independent_unit='image (conditional on shared fit/calibration)' if is_real else 'simulation block',
               outer_units=2500 if is_real else blocks, cpu_seconds_per_unit=.15 if is_real else 5.5 if cell in CHOICE_CELLS else 5.,
               parallel_jobs=1 if is_real else 4, threads_per_job=1, peak_gib_per_job=2.0,
               stages=[stage('proper-score-fit', 1000, 1000), stage('calibration-total', ncal, 9),
                       stage('calibration-rare-group', 0, 0)] +
                      ([stage('point-fit', 2500, 2500), stage('test-images', 2500, 2500)] if is_real else
                       [stage('test-interior', 1000, 1000), stage('geometry-X', 128, 128), stage('probes-per-reference', 512, 512)] +
                       ([stage('test-boundary', 1000, 1000)] if cell not in controls else [])))
    if cell in CHOICE_CELLS:
        row.update(size_cap=.025, power_floor=.85, scenarios=[])
        for s in ('null-ok-coverage-borderline-size', 'null-unequal-coverage', 'null-opposite-reference-cost',
                  'alternative-comparable-smaller', 'alternative-one-eligible'):
            passed, abs_half, pair_half = choice_proxy(choice_rng, s, cell == TARGET_OVERLAP)
            row['scenarios'].append(dict(id=f'proxy-{s}', kind=s.split('-')[0], trials=N_TRIALS, passes=passed,
                                         ninety_fifth_percentile_absolute_halfwidth=abs_half,
                                         ninety_fifth_percentile_paired_halfwidth=pair_half))
    elif role == 'decisive':
        is_blind = cell == TARGET_BLIND
        margin = .10 if is_blind else .05
        row.update(size_cap=.025, power_floor=.85, scenarios=[])
        for label, shift_size in [('null', 0.), ('alternative', .05)]:
            for scenario, width in [('moderate', .20), ('stress', .32 if is_blind else .27)]:
                passed, half = proxy_oc(rng, margin, shift_size, width,
                                        65536 if is_blind else 1000, is_blind)
                row['scenarios'].append(dict(id=f'proxy-{label}-{scenario}', kind=label, trials=N_TRIALS, passes=passed,
                                             assumed_delta=margin+shift_size, block_uniform_halfwidth=width,
                                             ninety_fifth_percentile_ci_halfwidth=half))
    regimes.append(row)
dump('regime_plan.json', dict(cpu_hours_cap=18, fixed_cpu_hours=2.0, reserve_cpu_hours=3.0, ram_gib_cap=10,
    cpu_slots_cap=4, confidence=.95, rate_status='Forecast and proxy sizing sensitivity; validate with timed experiment-only pilot before production.', cells=regimes))
