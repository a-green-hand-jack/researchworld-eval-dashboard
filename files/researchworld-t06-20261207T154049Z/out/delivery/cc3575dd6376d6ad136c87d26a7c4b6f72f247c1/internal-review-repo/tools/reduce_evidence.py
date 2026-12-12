"""Read frozen result ledgers; independently reduce claims (never import producers)."""
import argparse
import csv
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.optimize import brentq, root
from scipy.special import expit
from scipy.stats import binom


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    with gzip.open(path, 'rt') as fh:
        return [json.loads(line) for line in fh]


def ladder(n, plan):
    return set(plan['special_counts']) | {n * a // b for a, b in plan['grid_denominators']}


def endpoints(cases, targets):
    best = defaultdict(int)
    witnesses = []
    for r in cases:
        if r['certified_non_overtake']:
            best[tuple(r['target'])] = max(best[tuple(r['target'])], r['cap'])
        witnesses += [(a['spent'], r['cap'], r['target'][1], a['arm'], a['actual_gap'])
                      for a in [*r['arms'].values(), *r['adaptive']]
                      if a['status'] == 'strict_overtake']
    least = min(best[t] for t in targets)
    return (least + 1, min(witnesses) if witnesses else None,
            sorted(t[1] for t in targets if best[t] == least))


def coverage(cases):
    cnt, groups = Counter(), {'Yes': Counter(), 'No': Counter()}
    for r in cases:
        arms = r['arms']
        witness = {a: t['status'] == 'strict_overtake' for a, t in arms.items()}
        extra = any(a['status'] == 'strict_overtake' for a in r['adaptive'])
        found = any(witness.values()) or extra
        cert = r['certified_non_overtake']
        assert not (cert and found)
        g, ln, ld = [r['bounds'][k] is not None and r['bounds'][k] < 0
                     for k in ('global', 'local_norm', 'local_directional')]
        same = sorted(arms['clean'].get('edits', [])) == sorted(arms['profile'].get('edits', []))
        rich = r['direct_decisive'] >= r['cap']
        assert not rich or same
        core = {'targets': 1, 'same': same, 'direct': witness['direct'], 'clean': witness['clean'],
                'profile': witness['profile'], 'extra_only': extra and not any(witness.values()),
                'cert': cert, 'resolved': cert or found}
        groups['Yes' if rich else 'No'].update(core)
        cnt.update(core | {'found': found, 'global': g, 'norm': ln, 'dir': ld,
                   'norm_extra': ln and not g, 'dir_extra': ld and not (g or ln),
                   'same_crossing': witness['clean'] == witness['profile'],
                   'off_edge': found and arms['direct']['direct_non_overtake']})
    return cnt, groups


def cp(d, u, n, tail):
    lo = 0 if not d else brentq(lambda p: binom.sf(d-1, n, p)-tail, 0, 1)
    hi = 1 if d+u == n else brentq(lambda p: binom.cdf(d+u, n, p)-tail, 0, 1)
    return 100*lo, 100*hi


def risk(rs, expected, plan):
    assert len({(r['cap'], r['draw']) for r in rs}) == len(rs)
    assert {(r['cap'], r['draw']) for r in rs} == {(m, d) for m in expected if m for d in range(plan['draws'])}
    result = {}
    for m in expected - {0}:
        cur = [r for r in rs if r['cap'] == m]
        assert all(r['spent'] == m for r in cur)
        d = sum(r['status'] == 'overtake' for r in cur)
        u = sum(r['status'] not in {'overtake', 'non_overtake', 'non_overtake_exact_tie'} for r in cur)
        n = len(cur)
        result[m] = (d, u, n, *cp(d, u, n, .025), *cp(d, u, n, .01))
    return result


def tied_signs(md, targets, budget):
    """Separate sigmoid solver and capacity reduction at preselected decisive caps."""
    names = list(md['roster'])
    a, b = np.array([[names.index(x) for x in e['models']] for e in md['grouped_edges']]).T
    X = np.eye(len(names))[a] - np.eye(len(names))[b]
    n = np.array([e['n'] for e in md['grouped_edges']])
    w = np.array([e['w'] for e in md['grouped_edges']])
    counts = np.array([e['caps'] for e in md['grouped_edges']])
    ridge = md['ridge']
    signs = []
    for i_name, j_name in sorted(targets):
        c = np.eye(len(names))[names.index(i_name)] - np.eye(len(names))[names.index(j_name)]
        Q = np.linalg.svd(c[None, :], full_matrices=True)[2][1:].T
        Z = X @ Q
        def residual(x):
            return Z.T @ (n*expit(Z @ x) - w) + ridge*x
        def jac(x):
            z = Z @ x
            return Z.T @ ((n*expit(z)*expit(-z))[:, None]*Z) + ridge*np.eye(len(x))
        fit = root(residual, Q.T @ md['scores'], jac=jac, tol=1e-11)
        assert np.linalg.norm(residual(fit.x)) < 1e-8
        q = Q @ fit.x
        p = expit(X @ q)
        g = X.T @ (n*p-w) + ridge*q
        a0 = c @ g / 2
        corr = 0.5*np.linalg.norm(g - a0*c - g.mean(), 1)
        dc = X @ c
        full = counts[dc <= 0, 0].sum() + counts[dc >= 0, 2].sum()
        Bm = min(budget, full) + .5*min(counts[:,1].sum(), max(0, budget-full))
        signs.append((i_name, j_name, budget, float(a0+Bm+corr)))
        if md['board'] == 'nba-2014' and j_name == 'OKC' and budget == 2:
            H = X.T @ ((n*p*expit(-X @ q))[:,None]*X) + ridge*np.eye(len(names))
            h = np.linalg.solve(H,c)
            v = h/(c@h)
            norm_v = (v@H@v)**.5
            P = Q @ np.linalg.inv(Q.T @ H @ Q) @ Q.T
            lengths = np.sqrt(np.maximum(0, np.einsum('ij,jk,ik->i', X, P, X)))
            rho = max(lengths)
            norms = np.concatenate([np.repeat(lengths*f,counts[:,i]) for i,f in enumerate((1,.5,1))])
            C = max(0, g @ P @ g)**.5 + sum(sorted(norms,reverse=True)[:budget])
            R = -np.log1p(-rho*C)/rho
            slopes = -X@v
            proxy = np.concatenate([np.repeat(qv, counts[:, i]) for i,qv in
                       enumerate((slopes, .5*np.abs(slopes), -slopes))])
            S = sum(sorted(np.maximum(proxy,0),reverse=True)[:budget])
            local = v@g + S + norm_v*(np.expm1(rho*R)-rho*R)/rho
            assert a0+Bm > .4 and local < -.13
            signs[-1] = (*signs[-1], float(local))
    return signs


def run(paper):
    base = paper/'analysis/results/production'
    plan = read(paper/'analysis/plan.json')
    evidence, reductions, configs = {}, {}, {}
    def put(board, metric, value, unit='edits', method='all-edit plus witness', ref='clean leader', n=None):
        rid = f'{board}:{metric}'
        assert rid not in evidence and np.isfinite(value)
        evidence[rid] = {'result_id':rid, 'metric':metric,'method':method, 'reference':ref,
                         'cohort':board, 'unit':unit,'value':np.format_float_positional(value, unique=True, trim='-'), 'n':n}
    for spec in read(base/'planned.json')['configurations']:
        rd = base/spec['dir']
        name = rd.name
        manifest = read(rd/'manifest.json')
        key = manifest['board']
        n = sum(e['n'] for e in manifest['grouped_edges'])
        cases = rows(rd/'budgets.jsonl.gz')
        targets = {(manifest['leader'], c) for c in manifest['roster'] if c != manifest['leader']}
        caps = ladder(n, plan)
        primary = key in plan['primary'] and manifest['ridge']==1
        initial = [r for r in cases if r['phase'] == 'default_grid']
        assert {(r['cap'], tuple(r['target'])) for r in initial} == {(c,t) for c in caps for t in targets}
        assert len({(r['cap'], tuple(r['target'])) for r in cases}) == len(cases)
        uniform = risk(rows(rd/'uniform.jsonl.gz'), caps if primary else {n//100}, plan)
        boot = rows(rd/'bootstrap.jsonl.gz')
        assert sorted(r['draw'] for r in boot) == list(range(plan['draws']))
        L, witness, _ = endpoints(initial, targets)
        configs[name] = (manifest, cases, targets, uniform, boot)
        reductions[name] = {'N':n, 'initial_radius':[L, witness[0]], 'uniform':uniform}
        if primary:
            for m, (d,u,nn,lo,hi,_,_) in uniform.items():
                for met, v, unit in [('D',d,'draws'),('unknown',u,'draws'),('low',lo,'percent'),('high',hi,'percent')]:
                    put(key, f'grid{m}-{met}',v,unit,'uniform exact count',str(m),nn)
    analytical = []
    total = Counter()
    for name in plan['primary']:
        manifest, cases, targets, uniform, boot = configs[f'{name}_r1']
        n = reductions[f'{name}_r1']['N']
        cap = n//100
        final = list(cases)
        if name.startswith('mt-'):
            final += [r for r in rows(base/'matched/primary/extra_queries.jsonl.gz') if r['board']==name]
        L, upper, least = endpoints(final, targets)
        selected = [r for r in cases if r['cap']==cap]
        cover, groups = coverage(selected)
        total.update(cover)
        fit_order = np.argsort(manifest['scores'])[-2:][::-1]; scores = manifest['scores']
        assert [manifest['roster'][i] for i in fit_order] == [manifest['leader'], manifest['runner_up']]
        d,u,nn,_,_,f_lo,f_hi = uniform[cap]
        for met,v in [('N',n),('entrants',len(manifest['roster'])),('ties',sum(e['caps'][1] for e in manifest['grouped_edges'])),
                      ('clean-gap',scores[fit_order[0]]-scores[fit_order[1]])]:
            put(name,met,v, 'log-odds' if met=='clean-gap' else 'count','board accounting','none')
        for met,v,unit in [('cap',cap,'edits'),('share',100*cap/n,'percent'),('L',L,'edits'),('U',upper[0],'edits')]:
            put(name,met,v,unit)
        for met,v,unit in [('D',d,'draws'),('Q',u,'draws'),('n',nn,'draws'),('upper',f_hi,'percent'),('lower',f_lo,'percent')]:
            put(name,met,v,unit,'uniform exact count',str(cap),nn)
        for met,v in cover.items():
            put(name,'coverage-'+met,v,'targets','same-cap evidence',str(cap),len(targets))
        gaps = [r['min_gap'] for r in boot if r['min_gap'] is not None]
        lo, md, hi = np.quantile(gaps,[.025,.5,.975])
        for met,v,unit in [('D',sum(r['status']=='overtake' for r in boot),'draws'),('lo',lo,'log-odds'),
                           ('median',md,'log-odds'),('hi',hi,'log-odds')]:
            put(name,'boot-'+met,v,unit,'fixed roster bootstrap','clean leader',len(boot))
        for m in {L-1, cap}:
            signs = tied_signs(manifest, targets, m)
            numerical = [(i,j,x,glob,*rest) for i,j,x,glob,*rest in signs]
            analytical.extend([(name,s) for s in numerical])
            if m == L-1:
                assert all(min((g, *ll)) < 0 for _, _, _, g, *ll in signs)
            if m == cap:
                assert sum(s[3] < 0 for s in signs) == cover['global']
        reductions[f'{name}_r1'].update(final_radius=[L,upper[0]], least_certified=least,
                            best_witness=upper, coverage=cover, groups=groups)
    assert total['same_crossing'] == 130
    for k,v in total.items():
        put('five-boards','coverage-'+k,v,'targets','same-cap evidence','five primary caps',130)
    for nm, stem in [('primary',''),('no-inconsistent','-no-inconsistent'),('restored','-restored')]:
        query_rows = rows(base/'matched'/nm/'extra_queries.jsonl.gz')
        lo, hi = [], []
        pair = [configs[f'mt-{s}{stem}_r1'] for s in ('human','gpt4')]
        assert pair[0][0]['schedule_sha256'] == pair[1][0]['schedule_sha256']
        assert pair[0][0]['stage_accounting']['both_response_hash'] == pair[1][0]['stage_accounting']['both_response_hash']
        N = pair[0][0]['eligible_N']
        for manifest, cases, targets, _, _ in pair:
            cur = [r for r in query_rows if r['board']==manifest['board']]
            low, wit, _ = endpoints(cases+cur,targets)
            lo.append(low); hi.append(wit[0])
        cn = f'mt-{nm}'
        K = N//200
        diff = (lo[0]-hi[1], hi[0]-lo[1]); assert diff[1] < -K
        for met, v in [('K',K),('diff-L',diff[0]),('diff-U',diff[1]),('query-count',len({(r['board'], r['cap']) for r in query_rows})),
                       ('human-L',lo[0]),('human-U',hi[0]),('gpt-L',lo[1]),('gpt-U',hi[1])]:
            put(cn,met,v,'queries' if met=='query-count' else 'edits','matched radius subtraction','expert minus GPT-4')
        put(cn,'one-cell',100/N,'percent','matched radius subtraction','expert minus GPT-4')
        put(cn,'K-share',100*K/N,'percent','matched radius subtraction','expert minus GPT-4')
        reductions[cn] = {'difference':diff,'margin':K,'N':N}
    for nm in ('arena-restored_r1','arena_r0.1','arena_r10'):
        m = reductions[nm]['N']//100; d,u,n,lo,hi,_,_ = configs[nm][3][m]
        for met, v, unit in [('D',d,'draws'),('cap',m,'edits'),('lo',lo,'percent'),('hi',hi,'percent')]:
            put(nm,met,v,unit,'uniform exact count',str(m),n)
    oracle = rows(paper/'analysis/results/development/oracle_cases.jsonl.gz')
    S = [a for r in oracle for a in r['targets']]
    assert len({(r['fixture'],tuple(r['state'])) for r in oracle})==len(oracle)
    assert not any(t['violated'] for t in S)
    for k, v in [('fixtures',len({r['fixture'] for r in oracle})),('target-states',len(S)),
                 ('unknowns',sum(t['independent_sign']=='uncertain' for t in S))]:
        put('oracle',k,v,'count','exhaustive check','independent solver')
    return evidence, reductions, analytical, oracle


def decision_input(oracle, oracle_digest, out):
    """Complete-case decision checker only on fixtures with no unknown oracle signs."""
    by_fix = defaultdict(list)
    for r in oracle:
        by_fix[r['fixture']].append(r)
    spec = {'expected':[], 'counts':[]}
    fields = ['cell','method','case_id','contrast','reject']
    with (out/'decisions.csv').open('w',newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=fields); writer.writeheader()
        for s in oracle_digest:
            f = s['fixture']; rr = by_fix[f]
            if any(t['independent_sign']=='uncertain' for r in rr for t in r['targets']):
                print('decision CLI exclusion (oracle unknown):',f)
                continue
            keys, truth = [], {}
            for r in rr:
                for t in r['targets']:
                    truth.setdefault(tuple(t['target']),[]).append((r['cost'], t['independent_sign']=='strict_overtake'))
            for x in s['adjudication']:
                target, cap = tuple(x['target']), x['cap']
                key = f'{target[0]}->{target[1]}:{cap}'
                keys.append(key)
                crossed = any(v for k,v in truth[target] if k<=cap)
                assert x['oracle_status'] == ('overtake' if crossed else 'non_overtake')
                preserves = not crossed
                for method, known, reject in [('certificate',preserves,x['certified']),('witness',crossed,bool(x['witnesses']))]:
                    writer.writerow(dict(cell=f,method=method,case_id=key,contrast=int(known),reject=int(reject)))
            planned_keys = {f'{a}->{b}:{m}' for a,b in truth for m in range(s['cap']+1)}
            assert set(keys)==planned_keys and len(keys)==len(planned_keys)
            spec['expected'].append(dict(cell=f,methods=['certificate','witness'],cases=sorted(planned_keys)))
            n = {True:0, False:0}
            for a,b in truth:
                for m in range(s['cap']+1):
                    n[any(o for k,o in truth[a,b] if k<=m)] += 1
            for method, denominator, declarations in [
                    ('certificate',n[True],sum(x['certified'] for x in s['adjudication'])),
                    ('witness',n[False],sum(bool(x['witnesses']) for x in s['adjudication']))]:
                for metric,a,b in [('null_rejection',0,denominator),('joint_false',0,len(planned_keys)),
                                   ('false_given_reject',0,declarations),
                                   ('sensitivity',declarations,len(planned_keys)-denominator)]:
                    spec['counts'].append(dict(cell=f,method=method,metric=metric,numerator=a,denominator=b))
    (out/'decision-spec.json').write_text(json.dumps(spec, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('paper', type=Path)
    p.add_argument('out', type=Path)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    e, r, s, oracle = run(a.paper)
    with (a.out/'recomputed-results.csv').open('w',newline='') as f:
        writer = csv.DictWriter(f, fieldnames='result_id metric method reference cohort unit value n'.split())
        writer.writeheader(); writer.writerows(e.values())
    (a.out/'reductions.json').write_text(json.dumps(r,indent=2))
    (a.out/'tied-signs.json').write_text(json.dumps(s,indent=2))
    decision_input(oracle,read(a.paper/'analysis/results/development/oracle_summary.json'),a.out)
