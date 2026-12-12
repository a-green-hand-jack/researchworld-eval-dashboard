"""Regenerate the paper evidence solely from complete analysis v1 test outputs."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from appendix import anchor_audit_tables, diagnostics_tables, ratio, reference_table, selector_tables, support_tables
from evidence_tables import (DesignRow, OneCallRow, PairRow, TimingRow, write_cpu, write_design,
                             write_cpu_anchors, write_one_call, write_pairs)
from heterogeneity import CaseFrequency, joint_frequency_figure
from primary import (CurvePoint, ESTIMATORS, SELECTORS, Fidelity, FidelityPanel, RerunPanel,
                     SelectorPanel, fidelity_figure, rerun_figure, selector_figure)
from result_input import read_summary

NAMES = {'german-rf': 'German Credit / RF', 'german-boost': 'German Credit / Boost',
         'acs-rf': 'ACSIncome / RF', 'acs-boost': 'ACSIncome / Boost', 'acs-mlp': 'ACSIncome / MLP'}
TITLES = {k: v.replace('German Credit', 'German').replace('ACSIncome', 'ACS') for k, v in NAMES.items()}
ANCHORS = ('german-rf', 'acs-rf')
FIT_ORDER = tuple(NAMES)
SOURCES = 'analysis/results/'
SUMMARY = SOURCES + 'summary.json'
TIMINGS = SOURCES + 'timing_summary.json'
CASES = SOURCES + 'case_counts.parquet'
PAIR_DIAGNOSTICS = SOURCES + 'paired_diagnostics.json'


def validate_summary(summary):
    if summary.get('schema_version') != 1 or summary.get('stage') != 'test':
        raise ValueError('only complete v1 test summaries may feed the paper; never pilot figures')
    n_bg = summary['design']['background_rows']
    rows = defaultdict(list)
    for c in summary['cells']:
        rows[c['cell']].append(c)
    if set(rows) != set(FIT_ORDER) or set(summary['fits']) != set(FIT_ORDER):
        raise ValueError('incomplete fitted-model test grid')
    for fit in FIT_ORDER:
        cs = rows[fit]
        dataset = fit.split('-')[0]
        d = len(summary['design']['features'][dataset])
        caps = [(d - 1) * x for x in (4, 16, 48)]
        if len(cs) != len(ESTIMATORS) * len(caps) or { (c['estimator'], c['k']) for c in cs } != {
                (m, k) for m in ESTIMATORS for k in caps}:
            raise ValueError(f'incomplete or duplicate grid in {fit}')
        for c in cs:
            if c['d'] != d or c['n_cases'] != summary['design']['datasets'][dataset]['n_test']:
                raise ValueError(f'feature or case count disagrees with metadata in {fit}')
            if c['nominal_cold_rows'] != n_bg * (c['k'] + 1) + 1:
                raise ValueError(f'wrong recorded row cap in {fit}')
            if c['primary_anchor'] != (fit in ANCHORS and c['k'] == caps[1]):
                raise ValueError(f'primary anchor disagrees with protocol in {fit}')
        cs.sort(key=lambda c: (list(ESTIMATORS).index(c['estimator']), c['nominal_cold_rows']))
    return rows


def anchor(rows, method):
    return next(c for c in rows if c['estimator'] == method and c['primary_anchor'])


def fidelity_input(fit, rows):
    marker = anchor(rows, 'kernel')['nominal_cold_rows'] if fit in ANCHORS else None
    return FidelityPanel(NAMES[fit], marker, [Fidelity(c['estimator'], c['nominal_cold_rows'],
                         ratio(c['full']['strict_risk']), ratio(c['full']['coverage'])) for c in rows])


def rerun_input(fit, rows):
    c = anchor(rows, 'kernel')
    p = c['pairs']
    title = f"{TITLES[fit]} · {c['nominal_cold_rows']:,} rows"
    return RerunPanel(title, ratio(p['agreement']), ratio(p['wrong_agreement_incidence']),
                      ratio(p['wrong_given_agreement']), ratio(c['full']['strict_risk']))


def selector_input(fit, rows):
    c = anchor(rows, 'permutation')
    source = c['selectors']
    curves = {}
    for key in SELECTORS:
        series = []
        for r in source[key]:
            cover = r['achieved'] if r['achieved'] is not None else r['target']
            tag = {0.5: '50%', 0.8: '80%'}.get(r['target'])
            series.append(CurvePoint(cover, ratio(r['risk']), tag))
        native = source['native'][key]
        if native['coverage']['point'] is not None:
            series.append(CurvePoint(native['coverage']['point'], ratio(native['risk']), 'accept-all'))
        curves[key] = series
    delta = next(r['risk_difference'] for r in source['split_minus_margin'] if r['target'] == 0.5)
    title = f"{TITLES[fit]} · {c['nominal_cold_rows']:,} rows"
    return SelectorPanel(title, curves, ratio(delta))


def case_input(path, fits):
    columns = ['cell', 'estimator', 'k', 'case_id', 'scheduled', 'faithful', 'wrong', 'technical',
               'valid_zero', 'exact_status', 'nondisplay']
    frame = pd.read_parquet(path, columns=columns)
    if frame.duplicated(['cell', 'estimator', 'k', 'case_id']).any():
        raise ValueError('duplicate full-call case in case_counts.parquet')
    pools = defaultdict(dict)
    for fit, rows in fits.items():
        f = frame[frame.cell == fit]
        for c in rows:
            key = c['estimator'], c['nominal_cold_rows']
            sub = f[(f.estimator == c['estimator']) & (f.k == c['k'])]
            if len(sub) != c['n_cases'] or not (sub.scheduled == c['repeats']).all():
                raise ValueError(f'case-count support disagrees with summary in {fit}: {key}')
            if not (sub.nondisplay == sub.technical + sub.valid_zero).all():
                raise ValueError(f'case-count nondisplay does not partition in {fit}: {key}')
            pools[fit][key] = [CaseFrequency(r.scheduled, r.faithful, r.wrong, r.technical, r.valid_zero,
                                            {'null': 'no_reason'}.get(r.exact_status, r.exact_status))
                               for r in sub.itertuples()]
    if len(frame) != sum(len(x) for fit in pools.values() for x in fit.values()):
        raise ValueError('unmatched case-count rows')
    return pools


def one_call_input(c):
    full = c['full']
    s = full['truth_disposition'].values()
    totals = {key: sum(row[key] for row in s) for key in
              ('scheduled', 'faithful', 'wrong', 'technical', 'valid_zero')}
    cp = c['one_sided_seed0']['risk']
    return OneCallRow(c['estimator'], c['nominal_cold_rows'], ratio(full['strict_risk']),
                      ratio(full['coverage']), c['cost']['full_logical_cold_rows']['p50'], c['n_cases'],
                      totals['scheduled'], totals['faithful'], totals['wrong'], totals['technical'],
                      totals['valid_zero'], cp['low_95'], cp['high_95'], cp['num'], cp['den'])


def pair_input(c):
    p = c['pairs']
    return PairRow(c['estimator'], c['nominal_cold_rows'], p['agreement']['den'], p['agreement']['num'],
                   p['wrong_agreement_incidence']['num'], ratio(p['agreement']),
                   ratio(p['wrong_agreement_incidence']), ratio(p['wrong_given_agreement']),
                   ratio(p['both_wrong']), ratio(p['faithful_wrong']))


def design_table(summary, fits, out):
    target = {'german': 'Bad credit', 'acs': 'Income over $50,000'}
    reference = {'german': 'Compiled exact tree paths', 'acs': 'Exact subset differences'}
    data = []
    for fit, rows in fits.items():
        first = rows[0]
        dataset = first['dataset']
        fit_score = summary['fits'][fit]['score']
        short_score = {'positive-class probability': 'prob.', 'positive-class raw margin': 'raw margin'}[fit_score]
        data.append(DesignRow(NAMES[fit], f'{target[dataset]} {short_score}', first['d'],
                              summary['design']['background_rows'], first['n_cases'], first['repeats'],
                              reference[dataset]))
    write_design(data, out, source=SUMMARY)


def timing_table(t, fits, out):
    if {run['cell'] for run in t['runs']} != set(fits) or any(run['mode'] != 'test' for run in t['runs']):
        raise ValueError('only complete designated test timing workloads may feed the CPU table')
    paired = {(r['cell'], r['method'], r['k'], r['regime']): r for r in t['rows']}
    if len(paired) != len(t['rows']):
        raise ValueError('duplicate timing condition')
    methods = {k: s.label for k, s in ESTIMATORS.items()} | {
        'structural_exact': 'Exact tree paths', 'blackbox_exact': 'Exact enumeration'}

    def ms(value):
        return None if value is None else 1000 * value

    main = defaultdict(dict)
    for fit, rows in fits.items():
        anchor_k = next(c['k'] for c in rows if c['k'] == 16 * (c['d'] - 1))
        lookup = {(c['estimator'], c['k']): c['nominal_cold_rows'] for c in rows}
        expected = set(lookup)
        if fit != 'acs-mlp':
            expected.add(('structural_exact', None))
        if fit.startswith('acs-'):
            expected.add(('blackbox_exact', None))
        for regime in ('warm', 'cold'):
            if {key[1:3] for key in paired if key[0] == fit and key[3] == regime} != expected:
                raise ValueError(f'incomplete {fit}/{regime} timings')
            full = []
            order = sorted(expected, key=lambda p: (list(methods).index(p[0]), p[1] or 0))
            for method, k in order:
                r = paired[fit, method, k, regime]
                cold = paired[fit, method, k, 'cold']
                if r['n_cases'] != 80:
                    raise ValueError(f'wrong timing sample in {fit}/{method}/{regime}')
                scope = r['access']
                if method == 'blackbox_exact':
                    scope = 'Queries, out of cap'
                cap = lookup.get((method, k))
                detail = scope if cap is None else f'{scope}, cap {cap:,}'
                fields = (r['actual_predictor_rows']['p50'], ms(r['wall_s']['p50']), ms(r['wall_s']['p95']),
                          ms(r['cpu_s']['p50']), ms(cold['setup_wall_s']['p50']), r['n_cases'], r['n_failures'])
                full.append(TimingRow(TITLES[fit], methods[method], detail, *fields))
                if fit in ANCHORS and (k is None or k == anchor_k):
                    main[fit, method][regime] = TimingRow(TITLES[fit], methods[method], scope, *fields)
            write_cpu(full, out, source=TIMINGS, stem=f'cpu_{fit}_{regime}')
    write_cpu_anchors([(r['warm'], r['cold']) for r in main.values()], out, source=TIMINGS)


def file_digest(path):
    with Path(path).open('rb') as f:
        return sha256(f.read()).hexdigest()


def render(result_root, out, *, tables_only=False):
    summary = read_summary(result_root)
    fits = validate_summary(summary)
    with (result_root / 'timing_summary.json').open() as f:
        timing = json.load(f)
    with (result_root / 'paired_diagnostics.json').open() as f:
        paired = json.load(f)
    pools = case_input(result_root / 'case_counts.parquet', fits) if not tables_only else None
    # Stage all files before promotion; a failed render cannot be mistaken for a complete one.
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.exhibits-', dir=out) as tmp:
        dest = Path(tmp)
        figures, tables = dest / 'figures', dest / 'tables'
        if not tables_only:
            fidelity_figure([fidelity_input(fit, fits[fit]) for fit in (*ANCHORS, 'acs-mlp')],
                            figures / 'fidelity_budget.pdf')
            for tag, names in [('boost', ('german-boost', 'acs-boost')), ('mlp', ('acs-mlp',))]:
                fidelity_figure([fidelity_input(fit, fits[fit]) for fit in names],
                                figures / f'fidelity_budget_{tag}.pdf')
            rerun_figure([rerun_input(fit, fits[fit]) for fit in ANCHORS], figures / 'rerun_agreement.pdf')
            selector_figure([selector_input(fit, fits[fit]) for fit in ANCHORS], figures / 'split_selection.pdf')
            for fit, values in pools.items():
                joint_frequency_figure(values, figures / f'case_frequencies_{fit}.pdf')
        design_table(summary, fits, tables)
        timing_table(timing, fits, tables)
        reference_table(summary['references'], NAMES, tables, SUMMARY)
        anchor_audit_tables(fits, paired, TITLES, tables, SUMMARY, PAIR_DIAGNOSTICS)
        for fit, rows in fits.items():
            write_one_call([one_call_input(c) for c in rows], tables, slug=fit, source=SUMMARY)
            write_pairs([pair_input(c) for c in rows], tables, slug=fit, source=SUMMARY)
            support_tables(rows, tables, fit, SUMMARY)
            diagnostics_tables(rows, tables, fit, SUMMARY)
            selector_tables(rows, tables, fit, SUMMARY)
        files = {}
        for file in sorted(dest.glob('*/*')):
            key = file.relative_to(dest).as_posix()
            sources = ([SUMMARY, CASES] if file.name.startswith('case_frequencies_') else
                       [TIMINGS] if file.name.startswith('cpu_') else
                       [SUMMARY, PAIR_DIAGNOSTICS] if file.name == 'anchor_audit.tex' else [SUMMARY])
            files[key] = dict(inputs=sources, sha256=file_digest(file))
        files_to_hash = sorted({p for rec in files.values() for p in rec['inputs']})
        manifest = dict(stage='test', tables_only=tables_only, generator='exhibits/render.py',
                        inputs={p: file_digest(result_root / Path(p).name) for p in files_to_hash}, files=files)
        for key in files:
            dst = out / key
            dst.parent.mkdir(parents=True, exist_ok=True)
            (dest / key).replace(dst)
        # A table-only run is for temporary audit output; do not overwrite the full exhibit manifest.
        (out / ('tables-manifest.json' if tables_only else 'manifest.json')).write_text(
            json.dumps(manifest, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, default=Path('analysis/results'))
    parser.add_argument('--out', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--tables-only', action='store_true', help='audit table generator in a temporary directory')
    args = parser.parse_args()
    render(args.results, args.out, tables_only=args.tables_only)


if __name__ == '__main__':
    main()