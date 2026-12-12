#!/usr/bin/env python3
"""Resolve manuscript claim and method anchors against a staged delivery.

Run from the stage root: python3 manuscript/audit/prepare.py
The writing-skill checkers consume the generated manuscript/build/audit files.
"""
import json
from pathlib import Path

OUT = Path('manuscript/build/audit')
RESULTS = Path('analysis/results')


def put(path, obj):
    (OUT / path).write_text(json.dumps(obj, indent=2) + '\n')


def read(path):
    return json.loads((RESULTS / (path + '.json')).read_text())


def find(rows, **key):
    matches = [r for r in rows if all(r.get(k) == v for k, v in key.items())]
    if len(matches) != 1:
        raise ValueError(f'expected exactly one row for {key}; found {len(matches)}')
    return matches[0]


def evidence(path, contains):
    return {'path': path, 'contains': contains}


def check(statement, *anchors):
    return dict(status='confirmed', statement=statement, evidence=list(anchors))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    contrast_rows = read('contrasts')
    threshold_rows = read('thresholds')
    curves = read('curves')
    by_family = {}
    row_ids = []

    def publish(family, label, source, row):
        # The locator and row payload are distinct from the prose/how it was computed.
        item = f'{label} = {json.dumps(row, sort_keys=True)}'
        path = OUT / f'{label}.txt'
        path.write_text(f'analysis/results/{source}.json\n{item}\n')
        by_family.setdefault(family, []).append(dict(id=label, **evidence(path.as_posix(), item)))
        row_ids.append(label)
        return row

    for suite, k in [('mteb', 4), ('oll', 2)]:
        for key in ('C-PRED', 'C-JOINT', 'C-JOINT-AOPT', 'C-FIXED'):
            c = find(contrast_rows, suite=suite, k=k, contrast_id=key)
            publish('held-out-main', f'{suite}-{key.lower()}', 'contrasts', c)
        for method in ('XF-RISK', 'TRAIN-REF'):
            for eps in (1, 2, 5):
                t = find(threshold_rows, suite=suite, tolerance_pp=eps, method=method)
                publish('ladder', f'{suite}-{method}-{eps}pp', 'thresholds', t)
        for arm in ('AOPT-GAUSS', 'CV-PORTFOLIO', 'LR-QR', 'RANDOM-GAUSS', 'XF-ROW'):
            c = find(contrast_rows, suite=suite, k=k, contrast_id='selector_or_package',
                     method_a='XF-RISK', method_b=arm, regime_a='deploy', regime_b='deploy')
            publish('held-out-main', f'{suite}-compare-{arm}', 'contrasts', c)
        c = find(contrast_rows, suite=suite, k=k, contrast_id='matched_portfolio_criterion',
                 regime_a='deploy', regime_b='deploy')
        publish('held-out-main', f'{suite}-portfolio-criterion', 'contrasts', c)
        c = find(contrast_rows, suite=suite, k=k, contrast_id='selector_or_package',
                 regime_a='coarse', regime_b='coarse', method_a='XF-RISK', method_b='TRAIN-REF')
        publish('changed-history', f'{suite}-coarse', 'contrasts', c)
    c = find(contrast_rows, suite='mteb', k=4, contrast_id='matched_portfolio_criterion',
             regime_a='audit', regime_b='audit')
    publish('held-out-main', 'mteb-audit-portfolio-criterion', 'contrasts', c)
    c = find(contrast_rows, suite='mteb', k=4, contrast_id='selector_or_package',
             regime_a='audit', regime_b='audit', method_a='XF-RISK', method_b='CV-PORTFOLIO')
    publish('held-out-main', 'mteb-audit-compare-CV-PORTFOLIO', 'contrasts', c)
    widened = find(read('exploratory_frontier')['suites'], suite='mteb')
    lr_budget = find(widened['decisions'], method='LR-QR', tolerance_pp=5)
    publish('exploratory-ladder', 'mteb-LR-QR-wide-5pp', 'exploratory_frontier', lr_budget)
    publish('exploratory-ladder', 'mteb-LR-QR-wide-first', 'exploratory_frontier',
            find(widened['cells'], method='LR-QR', k=lr_budget['first_supported_k']))
    for regime in ('deploy', 'audit'):
        c = find(contrast_rows, suite='mteb', k=14, contrast_id='selector_or_package',
                 regime_a=regime, regime_b=regime, method_a='XF-RISK', method_b='LR-QR')
        publish('held-out-main', f'mteb-large-k-{regime}', 'contrasts', c)
    for c in contrast_rows:
        if c['k'] != (4 if c['suite'] == 'mteb' else 2) or c['method_a'] not in ('XF-RISK', 'TRAIN-REF'):
            continue
        if c['contrast_id'] in ('matched_thinning', 'matched_siblings', 'resolved_history_refit'):
            publish('changed-history', f"{c['regime_b']}-{c['method_a']}", 'contrasts', c)
        if c['suite'] == 'oll' and c['regime_a'] == 'resolved-refit' and c['method_b'] == 'TRAIN-REF' and c['contrast_id'] == 'selector_or_package':
            publish('changed-history', 'oll-resolved-refit-contrast', 'contrasts', c)
    for c in read('stress_interactions'):
        if c['k'] == (4 if c['suite'] == 'mteb' else 2):
            publish('changed-history', 'interaction-' + c['changed_history'], 'stress_interactions', c)
    publish('sparse', 'mteb-sparse-k4', 'curves',
            find(curves, suite='mteb', regime='sparse', k=4, method='XF-RISK'))
    for method in ('XF-RISK', 'AOPT-GAUSS'):
        publish('held-out-main', f'mteb-unclipped-{method}', 'curves',
                find(curves, suite='mteb', regime='deploy', k=4, method=method))
    for suite, k in [('mteb', 4), ('oll', 2)]:
        for arm in (('XF-RISK', 'AOPT-GAUSS') if suite == 'mteb' else ('XF-RISK',)):
            publish('held-out-main', f'{suite}-mean-accounting-{arm}', 'mse_decomposition',
                    find(read('mse_decomposition'), suite=suite, regime='deploy', k=k, method=arm))

    audit = find(contrast_rows, suite='mteb', k=4, contrast_id='matched_portfolio_criterion',
                 regime_a='audit', regime_b='audit', method_a='CV-PORTFOLIO', method_b='AOPT-PORT')
    oll = find(threshold_rows, suite='oll', method='XF-RISK', tolerance_pp=5)
    # The unlabelled abstract statement refers to both designated OLL policies.
    assert oll['first_supported_k'] == find(threshold_rows, suite='oll', method='TRAIN-REF', tolerance_pp=5)['first_supported_k']
    put('display.json', [dict(claim_id='mteb-portfolio-audit', display=f"{audit['delta_b_minus_a_pp']:.2f}", unit='pp',
                             scope='MTEB shared portfolio on protected targets at k=4', source_ref='mteb-audit-portfolio-criterion.txt'),
                         dict(claim_id='oll-budget', display=str(oll['first_supported_k']), unit='probes',
                              scope='OLL 5 pp deployment', source_ref='oll-XF-RISK-5pp.txt, oll-TRAIN-REF-5pp.txt')])
    put('claim-sites.json', dict(exports=[(OUT / 'display.json').as_posix()], sites=[
        dict(claim_id=c, site=s, path=p)
        for c in ('mteb-portfolio-audit', 'oll-budget')
        for s, p in [('abstract', 'manuscript/paper.tex'), ('results', 'manuscript/sections/results.tex')]]))

    replay = 'analysis/benchprobe/replay.py'
    reduce = 'analysis/benchprobe/reduce.py'
    fit = 'analysis/benchprobe/policies.py'
    verify = 'analysis/reports/verification.md'
    producer = 'analysis/shards/producer.json'
    public = dict(
        inputs=check('The production producer binds the data assets and executed study design.',
                     evidence(producer, '"mteb.tar.gz": "84773e577197630206eacc1790c5fd793d21393b698f6562b0a8f0a1ea31002f"'),
                     evidence(producer, '"oll.parquet": "f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5"'),
                     evidence('analysis/benchprobe/fetch.py', '6dabbcc68c28ea5f180ce7df79347b3ca9cc6383'),
                     evidence('analysis/benchprobe/fetch.py', '9c09a7cae43334062a82cb164f2ef255013dafa2')),
        split=check('The analysis checks accessed masks and nested family memberships from the completed shards.',
                    evidence(verify, 'exact actual-scope equality and parent constraints')),
        transform=check('Archived scores are normalized on bounded task-specific ranges before fitting.',
                        evidence('analysis/data/design/protocol.md', 'affine range normalization'),
                        evidence(replay, 'actual replay input does not agree with frozen roster and ranges')),
        objective=check('Candidate extensions are ranked by clipped validation squared error, and the matched nominal baseline uses trace.',
                        evidence(fit, 'values += w @ diff2.sum(axis=2) / denom'),
                        evidence(fit, 'values = np.sum(h[target, :][:, pool]**2, axis=0) / h[pool, pool]')),
        execution=check('Stored case rows carry recorded acquisition/status; common-target cases are read from the same deployed forecasts.',
                        evidence(replay, "ix = [r['targets'].index(t) for t in j]"),
                        evidence(verify, '1,852,089 case rows')),
        evaluation=check('Pairs are aligned by fold, row, family; loss is re-rooted in every paired family bootstrap.',
                         evidence(reduce, "on=['fold','row','family']"),
                         evidence(reduce, 'delta_draw = PP*(np.sqrt(bs[:,1])-np.sqrt(bs[:,0]))')),
        comparator=check('Reference fitting sees history only; the audit reselects subsets with the same fitted decoder and reference-method identity.',
                         evidence(replay, 'winner = engine.select_reference(h, scope, scope)'),
                         evidence(replay, 'ap = materialize_policies(engine, h, scope, target, d[\'max_k\'], winner)'),
                         evidence(fit, 'gf, lr = self.decoder(h, outer, scope, True)')),
        resources=check('Reported measures distinguish summed collection wall, worker-process user CPU, max per-worker RSS, and clean cached full replay.',
                        evidence(verify, '474.85 s summed shard collection wall and 471.52 s summed worker-process user CPU'),
                        evidence(verify, 'active elapsed 319.881 s'),
                        evidence('analysis/results/timing.json', '"peak_rss_kib": 749168'),
                        evidence(replay, 'resource.getrusage(resource.RUSAGE_SELF).ru_maxrss')))
    stages = {'held-out-main': public,
              'ladder': {**public, 'evaluation': check('Upper-band crossing uses simultaneous max-standardized deviation per designated policy.',
                                                      evidence(reduce, 'crit = np.quantile(zmax,.95)'),
                                                      evidence(reduce, 'if upper[j]<=e'))},
              'exploratory-ladder': {**public, 'evaluation': check('The post-outcome band uses the same saved forecasts and shared family bootstrap over all methods and budgets in each suite.',
                                               evidence('analysis/benchprobe/explore_frontier.py', 'standardized.max(axis=1)'),
                                               evidence('analysis/benchprobe/explore_frontier.py', 'set(v[cols].itertuples(index=False, name=None)) != expected'))},
              'sparse': {**public, 'evaluation': check('Full-target bounds are conditional on having all probes; coverage includes all arrivals.',
                                                      evidence(replay, 'hi = lo + np.sum(bounds[j, ~recorded[j]]) / len(t)'),
                                                      evidence(reduce, "coverage = v['probe_ok']/v['n_attempt']"))},
              'changed-history': {**public,
                                  'split': check('Alternate histories have separately bound comparison arms; thinned validation uses the same locked anchors.',
                                                 evidence(replay, "th['kept_anchors']"),
                                                 evidence(verify, 'all three thinning arms exact locked anchor IDs')),
                                  'evaluation': check('Four-arm stress changes re-root losses on the exact matched supports.',
                                                      evidence(reduce, 'delta=(boot[:,3]-boot[:,2])-(boot[:,1]-boot[:,0])'))}}
    put('method-trace.json', dict(mode='executed', families=[dict(id=f, results=rows, stages=stages[f]) for f, rows in by_family.items()]))
    put('published-rows.json', row_ids)
    print(f'Resolved {len(row_ids)} primary/contrast/threshold trace rows and two repeated headline assertions.')


if __name__ == '__main__':
    main()
