"""Complete named-cell supporting tables for the v1 analysis summaries."""

from pathlib import Path

from primary import ESTIMATORS, SELECTORS
from result_input import read_ratio
from tabular import count, estimate, tabular, tex_escape as tex
from display import format_value


def ratio(value):
    return read_ratio(value, value['interval']).estimate


def estimated(value, unit='percent', *, places=2, signed=False):
    return estimate(ratio(value), unit=unit, places=places, signed=signed)


def fmt(value, unit='native', places=2):
    return format_value(value, unit=unit, places=places, tex=True)


def _cells(c):
    return [ESTIMATORS[c['estimator']].label, count(c['nominal_cold_rows'])]


def _summary_table(out, slug, basename, spec, columns, rows, source):
    path = Path(out) / (basename + (f'_{slug}' if slug else '') + '.tex')
    tabular(path, '@{}' + spec + '@{}', columns, rows, comment=f'Input: {source}')


def _q(q, unit='native', places=2):
    if not q['n']:
        return fmt(None)
    return f"{fmt(q['p50'], unit, places)} [{fmt(q['min'], unit, places)}, {fmt(q['max'], unit, places)}]"


def support_tables(rows, out, slug, source):
    def table(basename, spec, columns, body):
        _summary_table(out, slug, basename, spec, columns, body, source)

    def by_method(metric, *keys, unit='percent'):
        return [_cells(c) + [estimated(c[metric][key], unit) for key in keys] for c in rows]

    def table_sparse(name, metric, keys):
        table(name, 'lrrrrrr', ['Estimator', 'Cap', 'Metric', 'Support', 'Cases', 'Empty', 'Degenerate'],
              [_cells(c) + [tex(label), fmt(c[metric][key]['den'], places=0), count(c[metric][key]['n_cases']),
                            count(c[metric][key]['empty_boot']), 'Yes' if c[metric][key]['degenerate'] else 'No']
               for c in rows for label, key in keys])

    table('one_call_status', 'lrlrrrrr',
          ['Estimator', 'Cap', 'Exact', 'Cases', 'Faithful', 'Wrong', 'Failed', 'Zero'],
          [_cells(c) + [label, count(s['cases']), count(s['faithful']), count(s['wrong']), count(s['technical']),
                        count(s['valid_zero'])]
           for c in rows for label, s in c['full']['truth_disposition'].items()])
    table('one_call_status_rates', 'lrrr', ['Estimator', 'Cap', r'Faithful (\%)', r'Wrong (\%)'],
          by_method('full', 'faithful_incidence', 'wrong_incidence'))
    table('one_call_absence_rates', 'lrrr', ['Estimator', 'Cap', r'Failed (\%)', r'Zero (\%)'],
          by_method('full', 'technical_rate', 'valid_zero_rate'))
    table('one_call_availability', 'lrrrrr',
          ['Estimator', 'Cap', r'Missed (\%)', r'Exact nonzero (\%)', 'Rank fail.', 'Other fail.'],
          [_cells(c) + [estimated(c['full']['missed_reason_rate']), estimated(c['full']['exact_nonzero_rate']),
                        count(c['full']['technical_status']['rank_deficient']),
                        count(c['full']['technical_status']['nonfinite'] + c['full']['technical_status']['endpoint_mismatch'])]
           for c in rows])
    table_sparse('one_call_interval_support', 'full', [('Risk', 'strict_risk'), ('Coverage', 'coverage')])
    table_sparse('pairs_interval_support', 'pairs', [('Agreement', 'agreement'),
                     ('Wrong / all', 'wrong_agreement_incidence'), ('Wrong / agree', 'wrong_given_agreement')])
    table('pair_vector', 'lrrr', ['Estimator', 'Cap', 'Mean cross-error inner product', 'Mean squared run diff.'],
          by_method('pairs', 'cross_error_inner', 'run_diff_sq', unit='native'))
    pair0 = [(c, metric, c['one_sided_pair01'][key]) for c in rows
             for metric, key in [('Agree / all', 'agreement'), ('Wrong / all', 'wrong_agreement_incidence'),
                                 ('Wrong / agree', 'wrong_given_agreement')]]
    table('pair_bounds', 'lrlrrr',
          ['Estimator', 'Cap', 'Pair event', 'Events / trials', r'Lower bound (\%)', r'Upper bound (\%)'],
          [_cells(c) + [m, f"{count(x['num'])} / {count(x['den'])}",
                        fmt(x['low_95'], 'percent'), fmt(x['high_95'], 'percent')] for c, m, x in pair0])
    table('one_call_coverage_bounds', 'lrrrr',
          ['Estimator', 'Cap', 'Shown / scheduled', r'Lower bound (\%)', r'Upper bound (\%)'],
          [_cells(c) + [f"{count(x['num'])} / {count(x['den'])}",
                        fmt(x['low_95'], 'percent'), fmt(x['high_95'], 'percent')]
           for c in rows for x in [c['one_sided_seed0']['coverage']]])
    table('mask_cost', 'lrrrr', ['Estimator', 'Cap', 'Realized masks', 'Distinct masks', 'Cold-equivalent rows'],
          [_cells(c) + [_q(c['cost'][m], places=0) for m in ('full_realized_masks', 'full_distinct_masks',
                                                            'full_logical_cold_rows')] for c in rows])
    table('split_mask_cost', 'lrrrr', ['Estimator', 'Cap', 'Realized masks', 'Distinct masks', 'Cold-equivalent rows'],
          [_cells(c) + [_q(c['cost'][m], places=0) for m in ('split_realized_masks', 'split_distinct_masks',
                                                            'split_logical_cold_rows')] for c in rows])


def diagnostics_tables(rows, out, slug, source):
    def table(basename, spec, columns, body):
        _summary_table(out, slug, basename, spec, columns, body, source)

    gaps = {'le_0.02': r'$\leq .02$', 'gt_0.02_le_0.10': r'$(.02,.10]$',
            'gt_0.10': r'$>.10$', 'exact_null': 'Null'}
    table('exact_gap', 'lrlrrrr', ['Estimator', 'Cap', 'Gap bin', 'Cases', 'Tied', r'Risk (\%)', r'Coverage (\%)'],
          [_cells(c) + [gaps[g['stratum']], count(g['cases']), count(g['tied_cases']),
                        estimated(g['strict_risk']), estimated(g['coverage'])]
           for c in rows for g in c['by_gap']])
    table('gap_error', 'lrlrrr', ['Estimator', 'Cap', 'Gap bin', r'Wrong / agree (\%)',
                                     r'Gap check (\%)', 'Median max. error'],
          [_cells(c) + [gaps[g['stratum']], estimated(g['wrong_given_agreement']),
                        estimated(g['guaranteed_via_half_exact_gap']), fmt(g['max_abs_vector_error']['p50'], places=3)]
           for c in rows for g in c['by_gap']])
    material = ('material_001_score_units', 'material_001_exact_l1', 'exact_null_displays')
    table('materiality', 'lrrrr', ['Estimator', 'Cap', r'Native $>.01$ (\%)',
                                  r'$L_1$ scaled $>.01$ (\%)', r'Exact-null shown (\%)'],
          [_cells(c) + [estimated(c['magnitude'][key]) for key in material] for c in rows])
    table('materiality_among_wrong', 'lrrr', ['Estimator', 'Cap', r'Native $>.01$ (\%)',
                                              r'$L_1$ scaled $>.01$ (\%)'],
          [_cells(c) + [estimated(c['magnitude'][m]) for m in ('material_among_wrong_001_score_units',
                                                                'material_among_wrong_001_exact_l1')] for c in rows])
    for name, keys, labels, units in [
        ('regret', ('regret_score_units', 'regret_exact_l1_scale'), ('Regret (score)', r'Regret ($L_1$ scaled)'),
         ('native', 'native')),
        ('vector_error', ('max_abs_vector_error', 'relative_l1_vector_error', 'signed_top3_overlap'),
         ('Max. error', r'Relative $L_1$ error', r'Top-3 overlap (\%)'), ('native', 'native', 'percent')),
    ]:
        table(name, 'lr' + 'r' * len(keys), ['Estimator', 'Cap', *labels],
              [_cells(c) + [estimated(c['magnitude'][k]['mean'], u, places=3 if u == 'native' else 1)
                            for k, u in zip(keys, units, strict=True)] for c in rows])


def selector_tables(rows, out, slug, source):
    def table(basename, spec, columns, body):
        _summary_table(out, slug, basename, spec, columns, body, source)

    def at(points, target):
        return next(p for p in points if p['target'] == target)

    def name(key):
        return SELECTORS[key].label if key != 'full_margin' else 'Single full fit margin'

    table('selector_delta', r'@{\hspace{4pt}}'.join('lrrrr'),
          ['Estimator', 'Cap', r'50\% risk diff. (pp)', r'80\% risk diff. (pp)',
                                    r'Native coverage (\%)'],
          [_cells(c) + [estimated(at(c['selectors']['split_minus_margin'], x)['risk_difference'], 'pp', signed=True)
                        for x in (.50, .80)] + [estimated(c['selectors']['native']['margin']['coverage'])] for c in rows])
    for method in ESTIMATORS:
        part = [c for c in rows if c['estimator'] == method]
        labels = list(SELECTORS) + ([] if method == 'permutation' else ['full_margin'])
        table(f'selector_{method}', 'rlrr', ['Cap', 'Score / output', r'50\% risk (\%)', r'80\% risk (\%)'],
              [[count(c['nominal_cold_rows']), name(key)] +
               [estimated(at(c['selectors'][key], x)['risk']) for x in (.50, .80)]
               for c in part for key in labels])
    table('selector_native', 'lrrrr', ['Estimator', 'Cap', 'Output', r'Native risk (\%)', r'Native cover (\%)'],
          [_cells(c) + [name] + [estimated(c['selectors']['native'][k][m]) for m in ('risk', 'coverage')]
           for c in rows for k, name in [('margin', 'Split'), ('full_margin', 'Full')]])
    table('split_disposition', 'lrrr', ['Estimator', 'Cap', r'Failed (\%)', r'Zero (\%)'],
          [_cells(c) + [estimated(c['split'][m]) for m in ('technical_rate', 'valid_zero_rate')] for c in rows])
    table('split_half_status', 'lrrr', ['Estimator', 'Cap', r'Any half zero (\%)', r'Halves agree (\%)'],
          [_cells(c) + [estimated(c['split'][m]) for m in ('any_valid_zero_block', 'signed_block_agreement')]
           for c in rows])


def anchor_audit_tables(fits, diagnostic, names, out, summary_source, pair_source):
    """Compact tables keyed to the result-led Outline's principal and boundary claims."""
    lookup = {(row['cell'], row['estimator'], row['k']): row for row in diagnostic['cells']}
    if diagnostic['stage'] != 'test' or len(lookup) != len(diagnostic['cells']):
        raise ValueError('invalid paired diagnostics input')
    anchors = [next(x for x in fits[k] if x['estimator'] == 'kernel' and x['primary_anchor'])
               for k in ('german-rf', 'acs-rf')]
    pairs = [lookup[c['cell'], c['estimator'], c['k']] for c in anchors]

    def support(r):
        return f"{count(r['num'])} / {count(r['den'])}" if r['point'] is not None else fmt(None)

    audit = [
        ('Cold-equivalent row cap', [count(c['nominal_cold_rows']) for c in anchors]),
        (r'One-call strict risk (\%)', [estimated(c['full']['strict_risk']) for c in anchors]),
        ('Wrong / displayed (one call)', [support(c['full']['strict_risk']) for c in anchors]),
        ('Seed-0 wrong / displayed', [support(c['one_sided_seed0']['risk']) for c in anchors]),
        (r'Seed-0 directional upper bound (\%)', [fmt(c['one_sided_seed0']['risk']['high_95'], 'percent') for c in anchors]),
        (r'Wrong / agreeing pairs (\%)', [estimated(c['pairs']['wrong_given_agreement']) for c in anchors]),
        ('Agreement vs one-call risk diff. (pp)', [estimated(p['estimate'], 'pp', signed=True) for p in pairs]),
        ('Cases with any wrong / tested', [f"{count(p['any_wrong_cases'])} / {count(c['n_cases'])}"
                                          for c, p in zip(anchors, pairs, strict=True)]),
        ('Cases always wrong; any nondisplay', [f"{count(p['all_wrong_cases'])}; {count(p['any_nondisplay_cases'])}"
                                              for p in pairs]),
        ('Both-wrong pairs / all pairs', [support(c['pairs']['both_wrong']) for c in anchors]),
        (r'Both-wrong pairs (\%)', [estimated(c['pairs']['both_wrong']) for c in anchors]),
        ('Faithful--wrong pairs / all pairs', [support(c['pairs']['faithful_wrong']) for c in anchors]),
        (r'Faithful--wrong pairs (\%)', [estimated(c['pairs']['faithful_wrong']) for c in anchors]),
        (r'Gap $\leq .02$ among wrong displays',
         [f"{count(next(g for g in c['by_gap'] if g['stratum'] == 'le_0.02')['strict_risk']['num'])} / "
          f"{count(c['full']['strict_risk']['num'])}" for c in anchors]),
        (r'Wrong with scaled regret $>.01$',
         [support(c['magnitude']['material_001_exact_l1']) for c in anchors]),
    ]
    _summary_table(out, '', 'anchor_audit', 'lrr', ['Dense KernelSHAP at anchor', 'German RF', 'ACS RF'],
                   [[title, *values] for title, values in audit], f'{summary_source}; {pair_source}')

    cells = [next(x for x in fits[k] if x['estimator'] == 'permutation' and x['primary_anchor'])
             for k in ('german-rf', 'acs-rf')]
    cells.extend(min((x for x in fits[fit] if x['estimator'] == method), key=lambda x: x['k']) for fit, method in
                 [('acs-mlp', 'permutation'), ('german-rf', 'leverage'), ('german-boost', 'leverage')])

    def row(c):
        s = c['selectors']
        by_target = lambda key: next(x for x in s[key] if x['target'] == 0.5)
        label = 'Perm.' if c['estimator'] == 'permutation' else 'Leverage'
        return [tex(names[c['cell']]), label, count(c['nominal_cold_rows']), support(by_target('split_score')['risk']),
                support(by_target('margin')['risk']),
                estimated(by_target('split_minus_margin')['risk_difference'], 'pp', signed=True),
                support(by_target('full_margin')['risk']) if label == 'Leverage' else 'Same']

    _summary_table(out, '', 'selector_examples', r'@{\hspace{4pt}}'.join('llrrrrr'),
                   ['Data / fit', 'Method', 'Cap', 'Split', 'Margin', r'$\Delta$ (pp)', 'Full margin'],
                   [row(c) for c in cells], summary_source)

    mlp = next(c for c in cells if c['cell'] == 'acs-mlp')
    s = mlp['selectors']
    native = s['native']['margin']
    rank = [next(p for p in s[k] if p['target'] == 0.5) for k in ('margin', 'split_score')]
    _summary_table(out, '', 'selector_mlp_tradeoff', 'lrrr',
                   ['Display rule', r'Coverage (\%)', 'Wrong / displayed', r'Strict risk (\%)'],
                   [[name, fmt(cov, 'percent'), support(risk), estimated(risk)] for name, cov, risk in
                    [('Accept all available', native['coverage']['point'], native['risk']),
                     ('Plain margin', rank[0]['achieved'], rank[0]['risk']),
                     ('Split score', rank[1]['achieved'], rank[1]['risk'])]], summary_source)


def reference_table(references, names, out, source):
    _summary_table(out, '', 'reference_checks', 'lrrrrr',
                   ['Data / fit', 'Cases', 'Score parity', 'Efficiency', 'Baseline', 'Path vs subset'],
                   [[tex(names[slug]), count(s['case_count'])] + [fmt(s[key]['max'], places=3) for key in
                    ('direct_mask_max_err', 'efficiency_err', 'empty_err', 'path_vs_enum_max_err')]
                    for slug, s in references.items()], source)