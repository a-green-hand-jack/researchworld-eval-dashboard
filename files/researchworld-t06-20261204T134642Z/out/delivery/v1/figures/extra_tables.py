"""Compact calibration/real-oracle and appendix uncertainty tables."""

from math import isfinite

from table_text import tex_text


def methods_tex(cal, oracle, predicted_slack):
    def line(*cells):
        return ' & '.join(map(str, cells)) + r' \\'

    def group(label):
        return rf'\multicolumn{{4}}{{@{{}}l}}{{\textbf{{{tex_text(label)}}}}} \\'

    methods = ['direct', 'static', 'adaptive', 'arithmetic', 'combined']
    if set(methods) - set(oracle):
        raise ValueError('Incomplete exact real-oracle benchmark')
    all_counts = {(r['all_cases'], r['attainable'], r['impossible']) for r in oracle.values()}
    [(all_cases, attainable, impossible)] = all_counts
    assert attainable + impossible <= all_cases
    lines = [r'\begin{tabular}{@{}lrrr@{}}', r'\toprule', group('Synthetic exhaustive audit'),
             line('Schedules / contrasts', '', '', f"{cal['schedules']} / {cal['cases']}"),
             line('Checks of integer-budget decisions', '', '', cal['case_budget_checks']),
             line('False strict / uniqueness certificates', '', '',
                  f"{cal['false_strict_certificates']} / {cal['false_nonstrict_certificates']}"),
             line('False witnesses / oracle discrepancies', '', '',
                  f"{cal['false_witnesses']} / {cal['oracle_discrepancies']}"),
             r'\midrule', group(f'Native MT-Bench GPT-4: {attainable} reachable strict radii / {all_cases} dyads'),
             line('Method', 'At oracle', 'Verified', 'Max excess (rows)')]
    names = {'direct': 'Head-to-head', 'static': 'Static influence', 'adaptive': 'Adaptive influence',
             'arithmetic': 'Arithmetic prefix', 'combined': 'Combined audit'}
    for method in methods:
        r = oracle[method]
        x = r['max_slack']
        lines.append(line(names[method], r['exact_attained'], r['verified_upper'],
                          int(x) if isfinite(x) else '--'))
    if len(predicted_slack):
        diff = f'{predicted_slack.min():g} to {predicted_slack.max():g} rows (median {predicted_slack.median():g})'
        lines.append(rf'\multicolumn{{4}}{{@{{}}l}}{{Oracle minus static linearized prediction: {diff}.}} \\')
    if len(predicted_slack) < attainable:
        lines.append(rf'\multicolumn{{4}}{{@{{}}l}}{{Finite static prediction for {len(predicted_slack)}/{attainable} radii.}} \\')
    lines += [r'\bottomrule', r'\end{tabular}']
    return '\n'.join(lines) + '\n'


def bootstrap_tex(by, pair_name):
    lines = [r'\begin{tabular}{@{}lrrr@{}}', r'\toprule',
             r'Fixed pair & Human & GPT-4 & Human $-$ GPT-4 \\', r'\midrule']
    judges = ('common_human', 'common_gpt', 'common_human_minus_gpt')
    pairs = sorted({(x, y) for _, x, y in by})
    for x, y in pairs:
        interval = []
        for j in judges:
            r = by[(j, x, y)]
            lo, hi = r['ci_lo'], r['ci_hi']
            if not (isfinite(lo) and isfinite(hi) and lo <= hi):
                raise ValueError(f'Invalid bootstrap interval: {j}, {x}, {y}')
            interval.append(f'[{lo:.3f}, {hi:.3f}]'.replace('-', '$-$'))
        lines.append(' & '.join([tex_text(pair_name(x, y)), *interval]) + r' \\')
    lines += [r'\bottomrule', r'\end{tabular}']
    return '\n'.join(lines) + '\n'


def discordance_tex(rows):
    labels = ["Second wins", "Tie", "First wins"]
    lines = [r'\begin{tabular}{@{}lrrr@{}}', r'\toprule',
             r'Human $\backslash$ GPT-4 & Second wins & Tie & First wins \\', r'\midrule']
    for i, label in enumerate(labels):
        counts = [str(rows[(i, j)]['count']) for j in range(3)]
        lines.append(' & '.join([label, *counts]) + r' \\')
    lines.extend([r'\bottomrule', r'\end{tabular}'])
    return '\n'.join(lines) + '\n'
