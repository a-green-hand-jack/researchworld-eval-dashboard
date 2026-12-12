"""Render a concise evidence handoff from the validated summary (no reruns)."""

import argparse
import json
from pathlib import Path


def p(x):
    return 'NA' if x is None else f'{100 * x:.2f}'


def interval(q):
    return f"{p(q['point'])} [{p(q['low'])}, {p(q['high'])}]"


def freqs(q):
    if q['num'] is None or q['den'] is None:
        return f'{interval(q)} (unavailable)'
    return f"{interval(q)} ({q['num']:.0f}/{q['den']:.0f})"


def cp(q):
    return f"{p(q['point'])}; separate directional limits {p(q['low_95'])}, {p(q['high_95'])} ({q['num']}/{q['den']})"


def brief(folder):
    d = json.loads((folder / 'summary.json').read_text())
    lines = ['# Held-out analysis handoff', '',
             'Unless noted, quantities below are percentages, intervals are 95% paired person/household bootstrap percentiles, and parentheses give observed numerators/denominators. Risk differences are percentage points. Intervals condition on the fitted models, finite empirical game and case sampling; repeat seeds and within-case pairs do not increase the number of independent cases.', '']
    bycell = {(x['cell'], x['estimator'], x['k']): x for x in d['cells']}
    q = folder / 'paired_diagnostics.json'
    diagnostic = {(x['cell'], x['estimator'], x['k']): x for x in json.loads(q.read_text())['cells']} if q.exists() else {}
    for cell, k in (('german-rf', 304), ('acs-rf', 144)):
        x = bycell[cell, 'kernel', k]
        y = bycell[cell, 'permutation', k]
        f, pp = x['full'], x['pairs']
        compare = next(z for z in y['selectors']['split_minus_margin'] if z['target'] == .50)
        split = next(z for z in y['selectors']['split_score'] if z['target'] == .50)
        marg = next(z for z in y['selectors']['margin'] if z['target'] == .50)
        lines.extend([f"## {cell}: {x['n_cases']} cases, {x['repeats']} full calls/case, {k} interior masks / {x['nominal_cold_rows']} logical cold rows", '',
                      '- P1 (dense KernelSHAP): strict display risk ' + freqs(f['strict_risk']) + '; coverage ' + freqs(f['coverage']) + '; wrong/all ' + freqs(f['wrong_incidence']) + '; technical/all ' + freqs(f['technical_rate']) + '; valid zero/all ' + freqs(f['valid_zero_rate']) + '.',
                      '- P1 scheduled seed-0 exact binomial check (not repeated-seed bounds): ' + cp(x['one_sided_seed0']['risk']) + f"; 5% judgment: **{x['one_sided_seed0']['judgments']['0.05']}**.",
                      '- P2 (dense KernelSHAP, two independent full calls): signed agreement ' + freqs(pp['agreement']) + '; wrong agreement/all ' + freqs(pp['wrong_agreement_incidence']) + '; wrong agreement/agreeing ' + freqs(pp['wrong_given_agreement']) + '.',
                      '- P2 scheduled pair (0,1) exact check for wrong agreement/agreeing: ' + cp(x['one_sided_pair01']['wrong_given_agreement']) + '.',
                      '- Heterogeneity (all pairs): both wrong, signed labels need not match, ' + freqs(pp['both_wrong']) + '; faithful↔wrong ' + freqs(pp['faithful_wrong']) + '.',
                      '- P3 (one same-output permutation schedule, 50% all scheduled): split-score risk ' + freqs(split['risk']) + '; plain-margin risk ' + freqs(marg['risk']) + '; paired split minus margin ' + interval(compare['risk_difference']) + f" pp ({compare['shared_selected_episodes']} jointly selected episodes; native coverage {p(y['full']['coverage']['point'])}%).",
                      '- Material sensitivity (KernelSHAP, all displays on non-null truth): strict wrong with signed regret >1% of exact L1 ' + freqs(x['magnitude']['material_001_exact_l1']) + '; >0.01 in probability units ' + freqs(x['magnitude']['material_001_score_units']) + '.', ''])
        if (cell, 'kernel', k) in diagnostic:
            e = diagnostic[cell, 'kernel', k]
            lines.extend([f"Secondary: {e['any_wrong_cases']}/{x['n_cases']} cases had at least one wrong display; {e['all_wrong_cases']} had all scheduled displays wrong, and {e['any_nondisplay_cases']} had any nondisplay. These are observed repeat frequencies, not precisely classified individuals. The paired cross-workload P2 conditional risk minus P1 single-call risk was {interval(e['estimate'])} pp (not a same-cap policy contrast).", ''])
    lines.extend(['## Full protected grid', '',
                  '| Cell | Method | K | Strict risk [CI] % | Coverage % | Wrong/agreement % | P1 seed-0 5% judgment | P3-like Δ at 50% [CI] (pp) |',
                  '|---|---|---:|---:|---:|---:|---|---:|'])
    for e in d['cells']:
        delta = next(z for z in e['selectors']['split_minus_margin'] if z['target'] == .50)['risk_difference']
        f, g = e['full'], e['pairs']
        lines.append(f"| {e['cell']} | {e['estimator']} | {e['k']} | {interval(f['strict_risk'])} | "
                     f"{p(f['coverage']['point'])} | {p(g['wrong_given_agreement']['point'])} | "
                     f"{e['one_sided_seed0']['judgments']['0.05']} | {interval(delta)} |")
    lines.extend(['', 'P3 is prespecified only on permutation in the two anchor RF cells. Other ranking contrasts are descriptive; regression selector contrasts hold the split aggregate fixed. A 95% interval including zero is not equivalence. A degenerate interval at 0 or 1 does not certify reliability, and ranked policies have no binomial check.'])
    path = folder / 'timing_summary.json'
    if path.exists():
        rt = json.loads(path.read_text())
        lines.extend(['', '## Fresh local CPU (structural exact, ACS exhaustive, middle cap)', '',
                      'Times are median/p95 wall milliseconds, measured per method, mode and 80 cases. Structural exact requires tree internals; ACS exhaustive is prediction-only and out of cap. Cold has in-memory initialization; timing excludes fit/loads/process startup and a network. Permutation includes split scoring, unlike regression fits.', '',
                      '| Cell | Method | Regime | Wall p50 / p95 (ms) | CPU p50 (ms) | Median predictor rows | Failures |',
                      '|---|---|---|---:|---:|---:|---:|'])
        for x in rt['rows']:
            if x['k'] is None or x['k'] == (304 if x['cell'].startswith('german') else 144):
                w, c, n = x['wall_s'], x['cpu_s'], x['actual_predictor_rows']
                rows = 'structural' if n['p50'] is None else f"{n['p50']:.0f}"
                lines.append(f"| {x['cell']} | {x['method']} | {x['regime']} | {1000*w['p50']:.3f} / {1000*w['p95']:.3f} | {1000*c['p50']:.3f} | {rows} | {x['n_failures']}/{x['n_cases']} |")
    return '\n'.join(lines) + '\n'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('out', type=Path)
    a = p.parse_args()
    a.out.write_text(brief(a.folder))


if __name__ == '__main__':
    main()
