"""Regenerate the signed-reason study displays from verified analysis exports.

Run after the independent replay/validation of the results bundle. This command
reads source estimates/counts and formats them; it never runs estimators, fits
thresholds, computes intervals, or selects a confirmatory operating point.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .audit import AuditRow, render_audit
from .boundary import GapRow, render_boundary
from .check_pdf import check_pdf
from .details import cap_table, hard_examples, qualification_tables, write_details
from .release import Decision, PairedContrast, PolicyPoint, render_release
from .sources import (ARM, CORE_CELLS, METHODS, POLICY, STRATA, Record, cell_name, lookup, read_csv,
                      validate_audit_counts)
from .spend import SpendRow, write_spend

CAP = 256
ROW_CAP = 4113
WIDTH_IN = 5.5
MIN_TEX_PT = 9
AUDIT_KEYS = ('dataset', 'model', 'variant', 'channel', 'cap', 'method', 'stratum')


def audit_render_row(row: Record) -> AuditRow:
    validate_audit_counts(row)
    return AuditRow(cell_name(row), METHODS[row.s('method')], row.est('wrong_among_valid'),
                    row.est('wrong_given_agreement'), row.est('agreement_minus_single_valid'),
                    row.i('attempts'), row.i('pairs'), row.i('unavailable'), row.i('agreements'),
                    row.i('wrong_agreements'))


def boundary_render_row(row: Record) -> GapRow:
    validate_audit_counts(row)
    regret, wrong_cases = row.conditional_regret()
    return GapRow(cell_name(row), STRATA[row.s('stratum')], row.i('cases'), row.i('valid'), row.i('wrong'),
                  row.est('wrong_among_valid'), regret, wrong_cases)


def policy_render_row(row: Record) -> PolicyPoint:
    if row.i('correct_releases') != row.i('releases') - row.i('wrong_releases'):
        raise ValueError(f'inconsistent release counts at {row.location}')
    return PolicyPoint(POLICY[row.s('policy')], row.i('attempts'), row.i('releases'), row.i('wrong_releases'),
                       row.est('coverage'), row.est('risk'))


def spend_render_row(row: Record, label: str) -> SpendRow:
    access = {'api': 'score API', 'model': 'tree internals'}[row.s('access')]
    score_rows = (row.i('physical_rows_min'), row.i('physical_rows_max'))
    if access == 'score API' and row.s('within_api_row_cap').lower() != str(score_rows[1] <= ROW_CAP).lower():
        raise ValueError(f'API cap disagrees with physical scored rows at {row.location}')
    calls = (row.i('score_calls_min'), row.i('score_calls_max'))
    return SpendRow(access, label, row.i('requests'), score_rows, calls, 1000 * row.n('wall_s_p50'),
                    1000 * row.n('wall_s_p95'), 1000 * row.n('cpu_s_p50'))


def _native_fig(path: Path, label: str, caption: str) -> None:
    include = rf'\includegraphics[width=\linewidth]{{\DisplayRoot/main/{path.stem}.pdf}}'
    placement = r'\Display' + path.stem.title() + 'Placement'
    start = (rf'\providecommand{{{placement}}}{{t}}',
             rf'\edef\DisplayStartFigure{{\noexpand\begin{{figure}}[{placement}]}}', r'\DisplayStartFigure')
    path.write_text('\n'.join((*start, r'\centering', include, rf'\caption{{{caption}}}',
                              rf'\label{{{label}}}', r'\end{figure}')) + '\n', encoding='utf-8')


def _tex_percent(number: float | None) -> str:
    return 'undefined' if number is None else f'{100 * number:.2f}' + r'\%'


def agreement(rows: list[Record], out: Path) -> None:
    selected = [lookup(rows, dataset=ds, model=m, variant='default', cap=str(CAP), method=method, stratum='all')
                for ds, m in CORE_CELLS for method in METHODS]
    data = [audit_render_row(row) for row in selected]
    path = out / 'agreement.pdf'
    render_audit(data, path, width_in=WIDTH_IN)
    check_pdf(path, min_tex_pt=MIN_TEX_PT, width_in=WIDTH_IN)
    support = {(r.i('cases'), r.i('attempts'), r.i('pairs')) for r in selected}
    if len(support) == 1:
        cases, attempts, pairs = next(iter(support))
        scope = f'Each row summarizes {cases:,d} cases, {attempts:,d} attempts and {pairs:,d} candidate pairs.'
    else:
        scope = r'Case, attempt and pair totals by row are in Appendix~\ref{app:display-details}.'
    repeatable = sum(row.wrong_agreements > 0 for row in data)
    lower = sum(row.paired_delta.value is not None and row.paired_delta.value < 0 for row in data)
    permutation_rows = [r.n('mean_standalone_rows') for r in selected if r.s('method') == 'permutation']
    regression_rows = [r.n('mean_standalone_rows') for r in selected if r.s('method') != 'permutation']
    spend_note = (f'Stand-alone accounting gives permutation fewer scored rows (mean {min(permutation_rows):,.0f}--'
                  f'{max(permutation_rows):,.0f} across settings versus {ROW_CAP:,d} for regression). '
                  if max(permutation_rows) < min(regression_rows) and set(regression_rows) == {ROW_CAP} else '')
    cap = (
        f'At {CAP} interiors, observed mismatch was lower among agreements in {lower} of {len(data)} '
        f'conditions, yet agreeing on a wrong signed set occurred in {repeatable}. '
        '(a) Wrong signed top-three set among valid single runs (circles) '
        'and among same-case pairs that returned the same valid set (diamonds). (b) Pair-conditioned '
        'minus single-run mismatch in percentage points (pp); agreement changes the weighting of cases. '
        'The ledger counts all agreeing pairs, the subset agreeing on a wrong set, and shows '
        'unavailable displays per attempt. ' + scope + ' ' + spend_note + 'Boosted trees use raw log-odds; RF '
        'and MLP use probabilities. Bars are 95\\% case-cluster bootstrap intervals; NA denotes an undefined '
        'rate or contrast. The same-case contrast with a third valid draw is in the appendix.'
    )
    _native_fig(path.with_suffix('.tex'), 'fig:agreement', cap)


def boundary(rows: list[Record], out: Path) -> None:
    selected = [lookup(rows, dataset=ds, model=m, variant='default', cap=str(CAP), method='leverage', stratum=group)
                for ds, m in CORE_CELLS for group in STRATA]
    data = [boundary_render_row(row) for row in selected]
    grid = [lookup(rows, dataset=ds, model=m, variant='default', cap=str(CAP), method=method, stratum=stratum)
            for ds, m in CORE_CELLS for method in METHODS for stratum in ('all', 'le_01')]
    all_grid = [r for r in grid if r.s('stratum') == 'all']
    wrong = sum(r.i('wrong') for r in all_grid)
    near_gap = sum(r.i('wrong') for r in grid if r.s('stratum') == 'le_01')
    low_regret = sum(r.i('wrong_near_equiv') for r in all_grid)
    headline = (rf'Across all three estimators at 256 interiors, {near_gap:,d} of {wrong:,d} wrong valid '
                rf'displays fell in the smallest gap bin and {low_regret:,d} had at most 1\% normalized regret. '
                'These counts pool nested attempts descriptively. ' if wrong else '')
    path = out / 'boundary.pdf'
    render_boundary(data, path, width_in=WIDTH_IN)
    check_pdf(path, min_tex_pt=MIN_TEX_PT, width_in=WIDTH_IN)
    _native_fig(path.with_suffix('.tex'), 'fig:boundary',
                headline + 'Panels show Leverage at 256 interiors; '
                r'the exact third--fourth gap is relative to $\max(\lVert\phi^*\rVert_1,10^{-8})$. '
                r'The middle bin is $(1,5]\%$. '
                '(a) Signed-set mismatch among valid displays. (b) Mean signed regret among wrong '
                'displays, as a percent of the reference scale. The ledger gives cases and wrong/valid '
                'counts. Bars are 95\\% case-bootstrap intervals, omitting zero-denominator draws. '
                'An open diamond marks one contributing case (point only); NA means none.')


def release(rows: list[Record], contrasts: list[Record], out: Path) -> None:
    points = [policy_render_row(lookup(rows, policy=p)) for p in POLICY]
    primary = lookup(rows, policy='boundary')
    pair = lookup(contrasts, policy='boundary', comparator='global')
    if pair.i('attempts') != primary.i('attempts'):
        raise ValueError('contrast support does not match the held-out evaluation')
    decision = Decision(POLICY['boundary'], 0.05, 0.50, primary.optional('risk_u95'), primary.n('coverage_l95'),
                        primary.optional('risk_lo'), primary.n('coverage_hi'),
                        {'pass': 'pass', 'out_of_spec': 'out of spec', 'inconclusive': 'inconclusive'}[
                            primary.s('decision')])
    contrast = PairedContrast(POLICY['global'], pair.est('delta_correct_per_attempt'),
                              pair.est('delta_wrong_per_attempt'), pair.est('delta_coverage'))
    path = out / 'release.pdf'
    render_release(points, decision, contrast, path, width_in=WIDTH_IN)
    check_pdf(path, min_tex_pt=MIN_TEX_PT, width_in=WIDTH_IN)
    result = {'pass': 'met both targets', 'out of spec': 'was out of spec',
              'inconclusive': 'was inconclusive'}[decision.verdict]
    gap = lookup(rows, policy='gap')
    coincident = ('Boundary and gap-only points nearly overlap; the ledger distinguishes their counts. '
                  if primary.optional('risk') is not None and gap.optional('risk') is not None
                  and abs(primary.n('coverage') - gap.n('coverage')) < 0.01
                  and abs(primary.n('risk') - gap.n('risk')) < 0.002 else '')
    _native_fig(path.with_suffix('.tex'), 'fig:release',
                f'The locked boundary operating point {result}. (a) ACSIncome MLP '
                f'(probability), 256 interior slots, {points[0].attempts} held-out episodes per policy. '
                'Crossbars are two-sided 95\\% exact binomial intervals. The dashed lines mark 50\\% '
                'coverage and 5\\% wrong-release risk; blue triangles mark the primary one-sided 95\\% '
                'coverage lower and risk upper bounds when risk is defined. Opposite one-sided 97.5\\% '
                f'limits for the failure rule: risk lower {_tex_percent(decision.risk_lower_975)}, '
                f'coverage upper {_tex_percent(decision.coverage_upper_975)}. ' + coincident +
                '(b) Boundary minus global in percentage points per attempt, with paired 95\\% '
                'episode-bootstrap intervals. The controls are descriptive comparisons.')


def spend(rows: list[Record], out: Path) -> None:
    arms = ('leverage', 'trace_gates', 'gap', 'random', 'half', 'exact_api')
    acs = [lookup(rows, dataset='acs', model='mlp', access='api', arm=arm) for arm in arms]
    german_api = lookup(rows, dataset='german', model='rf', access='api', arm='leverage')
    german_exact = lookup(rows, dataset='german', model='rf', access='model', arm='exact_tree')
    data = [spend_render_row(row, {'leverage': 'Always valid', 'exact_api': 'ACS MLP exact'}.get(arm, ARM[arm]))
            for row, arm in zip(acs, arms, strict=True)]
    data.extend((spend_render_row(german_api, 'German RF Leverage'), spend_render_row(german_exact, 'German RF exact')))
    protocols = {(row.i('cases'), row.i('blocks')) for row in (*acs, german_api, german_exact)}
    protocol = (''.join(f'{n} timed cases, {b} requests per case and option. ' for n, b in protocols)
                if len(protocols) == 1 else '')
    observed_comparison = (
        'The ACS MLP exact path exceeds the row limit; the German RF exact path '
        'has lower observed median wall time than the matched Leverage fit. '
        if data[5].score_rows[0] > ROW_CAP and data[7].wall_p50_ms < data[6].wall_p50_ms else '')
    write_spend(data, out / 'spend.tex', row_cap=ROW_CAP, cpu_stat='p50', caption_tex=(
        observed_comparison + 'Fresh single-thread request costs for ACSIncome MLP policies and a matched German Credit RF '
        'comparison. ' + protocol + 'Rows and calls count scored endpoints and exclude within-request cache hits. '
        'Boundary and global are timed together from one trace (both scores and decisions); '
        'the row limit is 4,113 for score-API paths, not a latency target. German RF exact uses tree '
        'internals and makes no score-API calls; timing excludes offline setup. Other cells and '
        'paired timings are in the appendix.'
    ))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, required=True, help='analysis-owned results/ directory')
    parser.add_argument('--output', type=Path, required=True, help='display output root, normally displays/')
    subset = parser.add_mutually_exclusive_group()
    subset.add_argument('--main-only', action='store_true', help='render just the verified main-text displays')
    subset.add_argument('--only', choices=('agreement', 'boundary', 'release', 'spend'),
                        help='regenerate one display from its verified result partition')
    args = parser.parse_args()
    summary = args.results / 'summary'
    directory = args.output / 'main'
    directory.mkdir(parents=True, exist_ok=True)
    if args.only in (None, 'agreement', 'boundary'):
        audit = read_csv(summary / 'audit.csv', AUDIT_KEYS)
        if args.only != 'boundary':
            agreement(audit, directory)
        if args.only != 'agreement':
            boundary(audit, directory)
    if args.only in (None, 'release'):
        policies = read_csv(summary / 'policies.csv', ('policy',))
        contrasts = read_csv(summary / 'policy_contrasts.csv', ('policy', 'comparator'))
        release(policies, contrasts, directory)
    if args.only in (None, 'spend'):
        times = read_csv(summary / 'spend.csv', ('dataset', 'model', 'arm', 'access'))
        spend(times, directory)
    if args.only is None and not args.main_only:
        from .joint import write_joint

        cap = cap_table(read_csv(summary / 'cap_contrasts.csv',
                                 ('dataset', 'model', 'variant', 'channel', 'method', 'low_cap', 'high_cap')))
        joint = write_joint(args.results, args.output / 'supplement' / 'joint-gap.pdf', width_in=WIDTH_IN,
                            minimum_font=MIN_TEX_PT)
        extra_tables = [cap, *qualification_tables(args.results), hard_examples(read_csv(
            summary / 'separated_examples.csv', (*AUDIT_KEYS[:-1], 'row', 'repeat'), allow_empty=True)), joint]
        write_details(args.output / 'supplement' / 'display-details.tex', audit=audit,
                      scope=read_csv(summary / 'scope.csv', ('dataset', 'model', 'variant', 'cap', 'method')),
                      policies=policies, policy_contrasts=contrasts, spend=times,
                      spend_contrasts=read_csv(summary / 'spend_contrasts.csv', ('dataset', 'model', 'arm', 'comparator')),
                      row_cap=ROW_CAP, render_spend_row=spend_render_row, extra_tables=extra_tables)


if __name__ == '__main__':
    main()