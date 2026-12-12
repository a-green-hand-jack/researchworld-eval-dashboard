"""Appendix table layout from the same experiment-owned summary records."""

from __future__ import annotations

from collections.abc import Sequence
import json
from pathlib import Path
from typing import Callable

from .sources import (ARM, CORE_CELLS, DS, METHODS, MODEL, POLICY, SCORE, Record, lookup,
                      validate_audit_counts, with_case_support)
from .spend import SpendRow, spend_tabular
from .style import Estimate

STRATA_TEX = {'le_01': r'$\le 1$', 'le_05': r'$(1,5]$', 'gt_05': r'$>5$', 'separated': 'Separated'}


def count(x: int) -> str:
    return f'{x:,d}'


def number(x: float | None, factor: float = 1, digits: int = 2) -> str:
    if x is None:
        return '--'
    val = x * factor
    if 0 < abs(val) < 0.5 * 10 ** -digits:
        comparison = '<' if val > 0 else '>'
        sign = '' if val > 0 else '-'
        return f'${comparison}{sign}{10 ** -digits:.{digits}f}$'
    return f'{val:.{digits}f}'


def interval(e: Estimate, factor: float = 100, digits: int = 2, *, suffix: str = '') -> str:
    val = number(e.value, factor, digits) + suffix
    if e.low is None:
        return val
    bounds = ', '.join(number(v, factor, digits) for v in (e.low, e.high))
    # Brace the bracket so TeX does not parse it as \\'s optional spacing.
    return r'\shortstack[r]{' + val + r'\\{[' + bounds + ']}}'


def table(label: str, caption: str, headings: Sequence[str], lines: Sequence[Sequence[str] | str]) -> str:
    """Small ordinary table with distinct group headings and no font scaling."""
    ncol = len(headings)
    tex = [r'\begin{table}[htbp]', r'\centering', rf'\caption{{{caption}}}', rf'\label{{{label}}}',
           r'\small', r'\setlength{\tabcolsep}{4pt}', r'\renewcommand{\arraystretch}{1.16}',
           r'\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}l' + 'r' * (ncol - 1) + '@{}}', r'\toprule',
           ' & '.join(headings) + r' \\', r'\midrule']
    for line in lines:
        if isinstance(line, str):
            tex.append(rf'\multicolumn{{{ncol}}}{{@{{}}l}}{{\emph{{{line}}}}} \\')
        else:
            if len(line) != ncol:
                raise ValueError(f'{label} cells do not match {ncol} column headers: {line!r}')
            tex.append(' & '.join(line) + r' \\')
    return '\n'.join((*tex, r'\bottomrule', r'\end{tabular*}', r'\end{table}', ''))


def _all_default(rows: list[Record], ds: str) -> list[Record]:
    order = {key: j for j, key in enumerate(CORE_CELLS)}
    available = [r for r in rows if r.s('dataset') == ds and r.s('variant') == 'default' and r.s('stratum') == 'all']
    for row in available:
        validate_audit_counts(row)
    return sorted(available, key=lambda r: (order[(ds, r.s('model'))], r.i('cap'), list(METHODS).index(r.s('method'))))


def _under_conditions(rows: Sequence[Record], build: Callable[[Record], Sequence[str]]) -> list[Sequence[str] | str]:
    lines: list[Sequence[str] | str] = []
    prior = None
    for r in rows:
        group = (r.s('model'), r.s('channel'), r.i('cap'))
        if group != prior:
            lines.append(f'{MODEL[group[0]]} ({SCORE[group[1]]}), {group[2]} interiors')
            prior = group
        lines.append(build(r))
    return lines


def audit_tables(rows: list[Record]) -> list[str]:
    tables: list[str] = []
    for ds, study in DS.items():
        data = _all_default(rows, ds)
        tables.append(table(f'tab:audit-counts-{ds}', f'{study}: audit count ledger, default game. Each pair '
                            'is an unordered pair of distinct attempts on the same case, including pairs with '
                            'unavailable outputs. Both valid sets must match to count as agreement.',
                            ('Estimator', 'Cases', 'Attempts', 'Wrong', 'Unavail.', 'Pairs', 'Agree', 'Agree wrong'),
                            _under_conditions(data, lambda r: (METHODS[r.s('method')], *(count(r.i(k)) for k in
                                              ('cases','attempts','wrong','unavailable','pairs','agreements','wrong_agreements'))))))
        tables.append(table(f'tab:audit-attempts-{ds}', f'{study}: rates in percent of all attempted single '
                            'runs or all candidate pairs as appropriate; default game. Wrong per attempt '
                            'requires a valid wrong set; not correct also includes unavailable. $A$ counts '
                            'valid agreements; $W$ counts valid agreements on a wrong set. Intervals reflect '
                            'case-mix sensitivity, not precision about a fixed census.',
                            ('Estimator', 'Wrong', 'Unavailable', 'Not correct', '$A$', '$W$'),
                            _under_conditions(data, lambda r: (METHODS[r.s('method')], *(interval(r.est(k)) for k in
                                              ('wrong_per_attempt','unavailable_rate','not_correct_per_attempt',
                                               'agreement_rate','wrong_agreement_rate'))))))
        tables.append(table(f'tab:audit-conditional-{ds}', f'{study}: conditional audit rates (percent) and '
                            'agreement-minus-single contrasts (pp); default game. The agreement condition '
                            'changes case mix. Undefined rates/intervals are shown as dashes. See the paired '
                            'same-case diagnostic separately.',
                            ('Estimator', 'Wrong $|$ valid', 'Wrong $|$ agree', r'$\Delta$ vs valid',
                             r'$\Delta$ vs all attempts'),
                            _under_conditions(data, lambda r: (METHODS[r.s('method')], *(interval(r.est(k)) for k in
                                              ('wrong_among_valid','wrong_given_agreement',
                                               'agreement_minus_single_valid','agreement_minus_single_attempt'))))))
    return tables


def same_case_tables(rows: list[Record]) -> list[str]:
    tables = []
    for ds, study in DS.items():
        data = _all_default(rows, ds)
        def cells(r: Record) -> tuple[str, ...]:
            cases, support, total, eligible, agreed_wrong, third_wrong = (
                r.i(k) for k in ('cases', 'triplet_cases', 'ordered_triplets', 'eligible_triplets',
                                 'agreed_wrong_triplets', 'third_wrong_triplets'))
            delta = r.est('same_case_agreed_minus_third')
            if (not 0 <= support <= cases or not 0 <= eligible <= total or
                    not all(0 <= x <= eligible for x in (agreed_wrong, third_wrong)) or
                    (eligible == 0) != (delta.value is None) or
                    (eligible and abs(delta.value - (agreed_wrong - third_wrong) / eligible) > 1e-8)):
                raise ValueError(f'inconsistent same-case support or contrast at {r.location}')
            return (METHODS[r.s('method')], count(support), count(eligible), count(agreed_wrong),
                    count(third_wrong), interval(delta))

        n = {r.i('ordered_triplets') for r in data}
        support_note = f' {count(next(iter(n)))} ordered distinct-seed triplets were possible per condition.' if len(n) == 1 else ''
        tables.append(table(f'tab:same-case-{ds}', study + ': agreement vs a third valid draw on the same case. '
                            'Triplets are eligible when the first two distinct draws return the same valid set '
                            'and a third distinct draw returns a valid set. Cases count rows with any eligible '
                            'triplet. The agreed wrong and third wrong counts both use the eligible denominator. '
                            'The difference is agreed minus third, in pp with a case-cluster interval.' + support_note,
                            ('Estimator', 'Cases', 'Eligible', 'Agreed wrong', 'Third wrong', 'Difference (pp)'),
                            _under_conditions(data, cells)))
    return tables


def cap_table(rows: list[Record]) -> str:
    lines = []
    for ds, model in (('german', 'rf'), ('acs', 'mlp')):
        lines.append(DS[ds] + ' ' + MODEL[model])
        for method, label in METHODS.items():
            for low, high in ((128, 256), (256, 512), (128, 512)):
                r = lookup(rows, dataset=ds, model=model, variant='default', method=method,
                           low_cap=str(low), high_cap=str(high))
                counts = (r.i('low_wrong_cases'), r.i('high_wrong_cases'))
                if not all(0 <= n <= r.i('cases') for n in counts):
                    raise ValueError(f'inconsistent contributing-case counts at {r.location}')
                support = min(counts)
                regret = with_case_support(r.est('delta_wrong_regret_mean'), support)
                lines.append((label, f'{low}--{high}', count(r.i('cases')),
                              interval(r.est('delta_wrong_among_valid')), interval(r.est('delta_wrong_agreement_rate')),
                              interval(r.est('delta_wrong_given_agreement')),
                              interval(regret, suffix=' (one case)' if support == 1 else '')))
    return table('tab:cap-contrasts', 'Higher minus lower cap on the same cases within each ladder, with '
                 'case-cluster intervals. Mismatch among valid fits, unconditional wrong agreement $W$, '
                 'and wrong among agreements $W/A$ use percentage-point differences. Wrong-display regret '
                 'difference is in percent of the reference scale, with no interval if either cap has only one '
                 'contributing case. Conditional intervals omit draws with zero denominator at either cap. '
                 'Caps count nominal interiors, not realized physical rows.',
                 ('Estimator', 'Caps', 'Cases', 'Mismatch', '$W$', '$W/A$', 'Regret'), lines)


def regret_cell(row: Record, *, agreement: bool = False) -> str:
    estimate, n = row.conditional_regret(agreement=agreement)
    return interval(estimate, suffix=f' ({count(n)})' if n else '')


def severity_tables(rows: list[Record]) -> list[str]:
    tables: list[str] = []
    diagnostics = []
    tie_counts = []
    for ds, model in CORE_CELLS:
        study = DS[ds] + ' ' + MODEL[model]
        lines = []
        diagnostics.append(study)
        for method, name in METHODS.items():
            lines.append(name)
            all_r = lookup(rows, dataset=ds, model=model, variant='default', method=method, cap='256', stratum='all')
            if method == 'leverage':
                tie_counts.append([study, *(count(all_r.i(k)) for k in ('cases', 'exact_ties', 'tol_ties',
                                                                             'selected_zeros', 'selected_near_zeros'))])
            diagnostics.append([name, interval(all_r.est('overlap_mean'), 1), interval(all_r.est('relative_linf_mean')),
                                interval(all_r.est('relative_l2_mean')), interval(all_r.est('sufficient_per_valid'))])
            for stratum, label in STRATA_TEX.items():
                row = lookup(rows, dataset=ds, model=model, variant='default', method=method, cap='256', stratum=stratum)
                validate_audit_counts(row)
                lines.append((label, count(row.i('cases')), f"{row.i('wrong'):,d}/{row.i('valid'):,d}",
                              interval(row.est('wrong_among_valid')), regret_cell(row),
                              number(row.optional('wrong_regret_p95'), 100),
                              f"{row.i('wrong_agreements'):,d}", regret_cell(row, agreement=True)))
        tables.append(table(f'tab:severity-{ds}-{model}', f'{study}: strict mismatch and normalized signed '
                            'regret at the 256-interior cap; all rates and severity in percent. Gap strata '
                            'use the reference scale; separated means gap above 1\\% and no selected near-zero '
                            'attribution at the same relative tolerance. It overlaps the two upper bins. '
                            'Regret means condition on wrong displays or wrong agreements; parentheses count '
                            'distinct contributing cases. One case gives a point only; a dash means none. '
                            'Conditional intervals omit zero-denominator draws. The p95 is descriptive.',
                            (r'Gap (\%)', 'Cases', 'Wrong/valid', 'Mismatch', 'Regret', 'p95', 'Wrong agree',
                             'Pair regret'), lines))
    tables.append(table('tab:audit-error', 'Mean overlap, relative vector errors and sufficient-boundary '
                        'fraction among valid fits at 256 interiors. Overlap is the number of shared signed '
                        'reasons out of three. Vector errors are in percent of the exact reference scale. '
                        'The sufficient condition is not necessary for a correct display.',
                        ('Estimator', 'Signed overlap', r'$L_\infty$ (\%)', r'$L_2$ (\%)', r'Sufficient (\%)'),
                        diagnostics))
    tables.append(table('tab:oracle-ties', 'Exact-reference cases at or near a tied third/fourth boundary or '
                        'a zero among the top three. Counts are by benchmark row, not repeat. Near-zero uses the '
                        '1\\% relative tolerance; numerical tolerance ties use $10^{-10}$ on the same scale.',
                        ('Condition', 'Cases', 'Exact tie', 'Tolerance tie', 'Zero', 'Near zero'), tie_counts))
    return tables


def scope_table(rows: list[Record]) -> str:
    lines = []
    for variant, title in [('background2', 'ACS MLP: second training background'),
                           ('probability', 'ACS boosting: probability instead of raw log-odds')]:
        lines.append(title)
        for method, label in METHODS.items():
            row = lookup(rows, dataset='acs', method=method, variant=variant, cap='256')
            lines.append((label, f"{row.i('changed_oracle_labels')}/{row.i('cases')}",
                          number(row.optional('default_wrong_among_valid'), 100),
                          number(row.optional('changed_wrong_among_valid'), 100),
                          interval(row.est('delta_wrong_among_valid')),
                          interval(row.est('delta_wrong_given_agreement'))))
    return table('tab:scope-display', 'Second game versus default on the same ACSIncome slice and draws '
                 'at 256 interiors. Each game has its own exact reference. Label changes count changes in '
                 'the exact signed set; mismatch is percent among valid displays. Contrasts are changed minus '
                 'default in pp; intervals resample the same cases in both games.',
                 ('Estimator', 'Label changes', 'Default', 'Changed', 'Mismatch $\\Delta$', 'Wrong $|$ agree $\\Delta$'), lines)


def policy_tables(rows: list[Record], contrasts: list[Record]) -> list[str]:
    decision_lines = []
    contrast_lines = []
    for p, label in POLICY.items():
        item = lookup(rows, policy=p)
        decision_lines.append((label, f"{item.i('releases')}/{item.i('attempts')}",
                               f"{item.i('wrong_releases')}/{item.i('releases')}",
                               interval(item.est('coverage')), interval(item.est('risk')),
                               number(item.optional('calibration_release_n'), digits=0),
                               number(item.optional('calibration_scorable_n'), digits=0)))
        if p != 'boundary':
            cp = lookup(contrasts, policy='boundary', comparator=p)
            contrast_lines.append((label, *(interval(cp.est('delta_' + k)) for k in
                                  ('coverage', 'correct_per_attempt', 'wrong_per_attempt', 'risk'))))
    return [table('tab:release-counts', 'All policies on the same held-out episodes of the ACSIncome MLP '
                  'score game, using Leverage at the 256-interior cap. Coverage and released risk are in '
                  'percent with exact two-sided 95\\% intervals. Calibration counts apply only to thresholded '
                  'policies calibrated to the release target.',
                  ('Policy', 'Released/All', 'Wrong/Rel.', 'Coverage', 'Risk', 'Cal. rel.', 'Cal. scorable'), decision_lines),
            table('tab:release-contrasts', 'Boundary minus each control (pp) at its locked rule, with '
                  'paired episode-bootstrap intervals. Correct/wrong release frequencies use all attempts. '
                  'The sum of their differences is the coverage difference. Risk conditions on release '
                  'separately for each policy. The all-zero resamples for the gap-only wrong-release and '
                  'risk differences do not bound the difference or establish equivalence.',
                  ('Comparator', 'Coverage', 'Correct/attempt', 'Wrong/attempt', 'Risk'),
                  contrast_lines)]


def timing_tables(rows: list[Record], contrasts: list[Record], row_cap: int,
                  render_row: Callable[[Record, str], SpendRow]) -> list[str]:
    tables = []
    comparison_lines = []
    for ds, model in CORE_CELLS:
        selected = [r for r in rows if r.s('dataset') == ds and r.s('model') == model]
        data = [render_row(r, ARM[r.s('arm')]) for r in selected]
        data.sort(key=lambda r: (r.access != 'score API', r.method))
        study = DS[ds] + ' ' + MODEL[model]
        setup = [r.n('tree_offline_setup_s') for r in selected if r.s('arm') == 'exact_tree']
        offline = (f' Tree internals make no score-API calls; {setup[0]:.3f} s offline setup is excluded.'
                   if setup else '')
        tables.append('\n'.join((r'\begin{table}[htbp]', r'\centering', r'\small',
                      f'\\caption{{{study}: measured single-request costs. Scored rows and calls are ranges.'
                      + offline + ' No latency threshold was set.}', f'\\label{{tab:spend-{ds}-{model}}}',
                      spend_tabular(data, row_cap=row_cap, cpu_stat='p50'), r'\end{table}', '')))
        comparison_lines.append(study)
        for arm in ('exact_api', 'exact_tree', 'trace_gates', 'half'):
            matches = [r for r in contrasts if r.s('dataset') == ds and r.s('model') == model and r.s('arm') == arm]
            if matches:
                (r,) = matches
                comparison_lines.append((ARM[arm], count(r.i('cases')), interval(r.est('paired_wall_ratio_median'), 1),
                                         interval(r.est('paired_wall_diff_s_median'), 1000)))
    tables.append(table('tab:spend-paired', 'Selected paired latency comparisons with one Leverage fit '
                        'on the same timed row and block. Medians of request-level ratios and differences are '
                        'not ratios/differences of marginal medians. Intervals resample cases with their blocks. '
                        'Tree access is different from score-API access.',
                        ('Option', 'Cases', 'Median ratio', 'Median difference (ms)'), comparison_lines))
    return tables


def qualification_tables(results: Path) -> list[str]:
    val_lines = []
    prediction_lines = []
    for ds, model in CORE_CELLS:
        study = DS[ds] + ' ' + MODEL[model]
        validation = json.loads((results / 'validation' / f'{ds}-{model}.json').read_text(encoding='utf-8'))
        details = validation['details']
        if not details or any(r['role'] != 'train' for r in details):
            raise ValueError(f'unexpected oracle validation sample: {study}')
        def max_error(key: str) -> str:
            present = [r[key] for r in details if key in r]
            return '--' if not present else f'{max(present):.2e}'

        val_lines.append((study, count(len(details)), max_error('exhaustive_efficiency'),
                          max_error('max_phi_difference'), max_error('max_sampled_coalition_difference'),
                          max_error('max_endpoint_difference')))
        manifest = json.loads((results / 'data-manifests' / f'{ds}-manifest.json').read_text(encoding='utf-8'))
        model_info = manifest['models'][model]
        train, cal, test = (model_info[split] for split in ('train', 'cal', 'test'))
        prediction_lines.append((study, count(train['n']), count(cal['n']), count(test['n']),
                                 count(test['positive_n']), f"{test['roc_auc']:.3f}",
                                 f"{test['accuracy']:.3f}", f"{test['brier']:.3f}"))
    return [table('tab:reference-checks', 'Training-only reference checks (maximum absolute discrepancy in '
                  'the fitted score units). Exhaustive efficiency uses the score API. Tree comparisons '
                  'use the per-feature attribution, sampled coalition values and endpoints from the grouped '
                  'tree solver versus exhaustive enumeration. MLP has only the exhaustive reference.',
                  ('Condition', 'Cases', 'Efficiency', 'Tree attr.', 'Tree coalition', 'Tree endpoint'), val_lines),
            table('tab:predictive-checks', 'Split sizes and descriptive prediction metrics on the full held-out '
                  'test frames, not just the explainer audit sample. Predictive metrics use positive-class '
                  'probabilities, including for boosted trees whose default explanation game uses raw log-odds.',
                  ('Condition', 'Train', 'Cal.', 'Test', 'Positive', 'AUROC', 'Accuracy', 'Brier'), prediction_lines)]


def hard_examples(rows: list[Record]) -> str:
    eligible = [r for r in rows if r.s('variant') == 'default' and r.i('cap') == 256]
    if not eligible:
        return (r'\paragraph{Separated cases.} No separated wrong display above 5\% normalized signed regret '
                'was observed at the default 256-interior settings in the separated-case export.')
    by_condition = {}
    for r in sorted(eligible, key=lambda row: -row.n('regret')):
        by_condition.setdefault((r.s('dataset'), r.s('model'), r.s('method')), r)
    lines = [(DS[r.s('dataset')] + ' ' + MODEL[r.s('model')], METHODS[r.s('method')], count(r.i('row')),
              count(r.i('repeat')), number(r.n('relative_gap'), 100), number(r.n('relative_linf'), 100),
              number(r.n('regret'), 100)) for r in by_condition.values()]
    return table('tab:separated-examples', 'Highest regret observed among separated wrong displays exceeding '
                 '5\\% normalized signed regret in each default 256-interior condition with such an example. '
                 'Gap, sup-norm error and regret use the reference scale (percent). Zero-based row and repeat '
                 'indices identify the exact vectors and signed outputs in the delivered per-run files.',
                 ('Condition', 'Estimator', 'Row', 'Repeat', 'Gap', 'Error', 'Regret'), lines)


def write_details(path: Path, *, audit: list[Record], scope: list[Record], policies: list[Record],
                  policy_contrasts: list[Record], spend: list[Record], spend_contrasts: list[Record],
                  row_cap: int, render_spend_row: Callable[[Record, str], SpendRow],
                  extra_tables: Sequence[str] = ()) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join((
        r'\clearpage', r'\section{Detailed display evidence}', r'\label{app:display-details}',
        r'Unless noted, the cells below show a point estimate and a two-sided 95\% interval. '
        'Audit intervals resample whole case blocks with their repeated fits. For German Credit this '
        'describes sensitivity to case mix, not uncertainty about the census of held-out rows. Observed '
        'zeros do not bound rare-event risk. Conditional audit intervals omit draws in which the '
        'conditioning denominator is zero. A dash denotes an undefined or inapplicable entry.',
        *audit_tables(audit), *same_case_tables(audit), *extra_tables, *severity_tables(audit), scope_table(scope),
        *policy_tables(policies, policy_contrasts), *timing_tables(spend, spend_contrasts, row_cap, render_spend_row),
        r'\clearpage',
    )) + '\n', encoding='utf-8')