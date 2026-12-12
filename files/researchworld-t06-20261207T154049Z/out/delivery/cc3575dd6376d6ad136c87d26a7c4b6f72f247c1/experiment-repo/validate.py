"""Validate exact ledgers, parity, guards and key publication aggregates without refitting.

Use --data for expanded provenance and edit-feasibility replay on pinned raw inputs.
Use --replay for canonical scientific file comparison to a separate full run.
"""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path

from scipy.optimize import brentq
from scipy.stats import binom

from run import PLAN,initial_grid,read_rows,sha,checked_inventory,FILES
from boards import PRIMARY,MT,digest,load,dev,panel
from simulate import stream_key


def power():
    n, a = PLAN['draws'],PLAN['alpha']/len(PRIMARY)
    cells = [k for k in range(n+1) if binom.cdf(k,n,PLAN['risk_reference'])<a]
    t = max(cells)
    assert t == 42
    assert binom.cdf(t,n,.025) >= .986
    return dict(n=n,critical_possible_events=t,attained_null_rejection=float(binom.cdf(t,n,.05)),
                conditional_power_at_p025_no_unknowns=float(binom.cdf(t,n,.025)),
                purpose='single-board conditional uniform-draw decision, not paired superiority or dataset replication')


def cp_alt(D,U,n,alpha):
    l = brentq(lambda p:binom.sf(D-1,n,p)-alpha,0.,1.,xtol=1e-14) if D else 0.
    hi = D+U
    u = brentq(lambda p:binom.cdf(hi,n,p)-alpha,0.,1.,xtol=1e-14) if hi<n else 1.
    return l,u


def approx(a,b,err=1e-11):
    assert len(a)==len(b) and all(abs(x-y)<=err for x,y in zip(a,b,strict=True)), (a,b)


def jsonfile(path):
    return json.loads(path.read_bytes())


def check_budgets(m,g,expected_targets,phase_filter=None):
    result = Counter()
    targets = set()
    for r in g:
        if phase_filter is not None and r['phase']!=phase_filter:
            continue
        targets.add(tuple(r['target']))
        assert r['cap']==m, (m,r['cap'])
        assert set(r['arms'])==set(PLAN['protected_witness_arms'])
        assert len(r['adaptive'])<=PLAN['optional_refits']
        if r['adaptive']:
            assert not r['certified_non_overtake']
        for a in [*r['arms'].values(),*r['adaptive']]:
            result['attempted_refits'] += a['refits']
            if a['refits']==0:
                assert a['status']=='candidate_unavailable'
                continue
            assert a['cap']==m and 0<=a['spent']<=m
            assert len(a['edits'])==len({z[0] for z in a['edits']})==a['spent']==sum(a['incidence'].values())
            assert all(x[0]>=0 and x[1] in (0,2) for x in a['edits'])
            assert not (a['status']=='strict_overtake' and a['actual_gap']>=-a['gap_guard'])
            assert not (a['status']=='strict_lead' and a['actual_gap']<=a['gap_guard'])
            assert not (a['status']=='strict_overtake' and r['certified_non_overtake'])
            assert not (a['status'].startswith('exact_') and r['certified_strict_lead'])
            if a['arm']=='direct':
                assert a['incidence']['one']==a['incidence']['neither']==0
                assert a['spent']==min(m,r['direct_decisive']+r['direct_ties'])
            if r['direct_rich'] and a['arm'] in ('clean','profile'):
                assert a['spent']==a['incidence']['both']==m
            if a['status'] not in ('fit_failed',):
                assert a['fit']['status']=='ok'
        if r['direct_rich'] and 'edit_ids_sha256' in r['arms']['profile']:
            assert r['arms']['clean']['edit_ids_sha256']==r['arms']['profile']['edit_ids_sha256']
        if r['certified_strict_lead']:
            assert r['certified_non_overtake'] and r['best_bound']<0
        if r['certified_non_overtake']:
            assert r['best_bound']<=0
    assert targets==expected_targets, (targets,expected_targets)
    return result


def replay_edits(rows, raw):
    audit = Counter()
    for r in rows:
        x = raw[r['board']]
        for a in [*r['arms'].values(),*r['adaptive']]:
            if not a['refits']:
                continue
            eds = [(x.rows[k],new) for k,new in a['edits']]
            assert a['edit_ids_sha256']==digest(sorted([(rr.id,new) for rr,new in eds]))
            assert all(rr.y2!=new for rr,new in eds)
            touches = Counter(sum(b in r['target'] for b in (q.a,q.b)) for q,_ in eds)
            assert a['incidence']==dict(neither=touches[0],one=touches[1],both=touches[2])
            audit['checked_proposals'] += 1
            audit['checked_record_edits'] += len(eds)
    return audit


def lineage(protected, development):
    stats = {}
    for name,dev_name in [('arena','arena-dev'),('mt-human','mt-human-dev'),
                          ('mt-gpt4','mt-gpt4-dev')]:
        primary, dev_part = protected[name], development[dev_name]
        a, b = ({r.id for r in x.rows} for x in (primary,dev_part))
        assert not a & b
        restored = protected[name+'-restored']
        assert {r.id for r in restored.rows} > a
        assert restored.roster==primary.roster
        if primary.family=='mt-matched':
            q1,q2,q3 = ({r.group for r in x.rows} for x in (primary,dev_part,restored))
            assert not q1 & q2 and q1|q2==q3
            assert all(dev(int(q)) for q in q2) and all(not dev(int(q)) for q in q1)
            e = protected[name+'-no-inconsistent']
            assert {r.id for r in e.rows} < a
            assert len(primary.rows)-len(e.rows)==e.audit['inconsistent_gpt_excluded']
        stats[name] = dict(protected=len(a),development=len(b),same_units=0,restored=len(restored.rows))
    seasons = [development['nba-2013'],protected['nba-2014'],protected['nba-2015']]
    games = [{r.id for r in s.rows} for s in seasons]
    assert sum(len(x) for x in games)==len(set.union(*games))
    stats['nba'] = dict(same_games_across_seasons=0,seasons={s.name:len(s.rows) for s in seasons})
    return stats


def verify(root, raw=None):
    inventory = jsonfile(root/'inventory.json')
    for p,h in inventory['verified_files'].items():
        assert sha(root/p)==h, p
    assert inventory['verified_files'] and (root/'planned.json').is_file()
    plan = jsonfile(root/'planned.json')
    configs = plan['configurations']
    stage = plan['experiment']['stage']
    n_draw = PLAN['draws'] if stage=='production' else 40
    expected = set((b,1.) for b in (PRIMARY if stage=='production' else PLAN['development']))
    if stage=='production':
        expected |= set((b,float(rr)) for b in PRIMARY for rr in PLAN['ridge_sensitivity'])
        expected |= set((b,1.) for b in PLAN['sensitivity_boards'])
    assert {(x['board'],float(x['ridge'])) for x in configs}==expected and len(configs)==len(expected)
    keys = Counter()
    sims = {}
    manifest_map = {}
    conf_rows = {}
    rs = {}
    boot_pairs = {}
    for cfg in configs:
        bx = cfg['board'],float(cfg['ridge'])
        root_c = root/cfg['dir']
        assert checked_inventory(root_c,FILES,cfg['key']), cfg
        S,M = [jsonfile(root_c/f) for f in ('summary.json','manifest.json')]
        assert bx==(M['board'],M['ridge'])==(S['board'],S['ridge'])
        N = M['eligible_N']
        manifest_map[bx] = M
        assert len(M['roster'])==M['entrants'] and len(M['grouped_edges'])==M['scheduled_edges']
        assert sum(e['n'] for e in M['grouped_edges'])==N and sum(e['caps'][1] for e in M['grouped_edges'])==M['ties']
        assert sum(M['roster_degrees'].values()) == 2*N
        if raw:
            p = raw[M['board']]
            assert len(p.rows)==N and list(p.roster)==M['roster']
            perm = panel(p.name,p.family,reversed(p.rows),p.bootstrap_unit,p.audit,p.roster)
            assert perm.rows==p.rows
            assert digest([(r.id,r.a,r.b,r.group) for r in p.rows])==M['schedule_sha256']
            assert digest([(r.id,r.y2) for r in p.rows])==M['outcome_sha256']
            if p.family=='mt-matched' and p.name in MT:
                assert all(not dev(int(r.group)) for r in p.rows)
            if p.family=='nba' and stage=='production':
                assert p.audit['season_ending'] in (2014,2015)
        gs=initial_grid(N)
        assert {int(m):v for m,v in S['default_caps'].items()}==gs
        assert S['one_percent_cap']==N//100
        on_target = {(M['leader'],x) for x in M['roster'] if x!=M['leader']} if M['clean_unique'] else set()
        buckets = defaultdict(list)
        unique = set()
        rows = read_rows(root_c/'budgets.jsonl.gz')
        for r in rows:
            assert (r['board'],r['ridge'])==bx
            key = (r['cap'],tuple(r['target']))
            assert key not in unique
            unique.add(key)
            buckets[r['cap']].append(r)
        ex = {q['cap'] for q in S['non_mt_extra_log']}
        assert len(ex)==len(S['non_mt_extra_log'])<=PLAN['non_mt_extra_per_observed_primary']
        if M['clean_unique']:
            assert set(buckets)==set(gs)|ex
        for m in list(gs)+sorted(ex):
            phase = 'default_grid' if m in gs else 'non_mt_radius_tightening'
            assert all(r['phase']==phase for r in buckets[m])
            keys.update(check_budgets(m,buckets[m],on_target))
            c = S['budgets'][str(m)]['coverage']
            expected_direct = sum(bool(x['arms']['direct'].get('direct_non_overtake')) for x in buckets[m])
            assert type(c.get('direct_only_cannot_overtake',0)) is int
            assert c.get('direct_only_cannot_overtake',0)==expected_direct
        if raw:
            keys.update(replay_edits(rows,raw))
        conf_rows[bx] = rows
        rates = read_rows(root_c/'uniform.jsonl.gz')
        boot = read_rows(root_c/'bootstrap.jsonl.gz')
        cells = {m for m in (gs if S['primary'] or stage=='development' else {N//100}) if m}
        assert {(r['cap'],r['draw']) for r in rates}=={(m,k) for m in cells for k in range(n_draw)}
        assert len(rates)==len(cells)*n_draw
        assert len(boot)==n_draw and {r['draw'] for r in boot}==set(range(n_draw))
        streams = set()
        cts = defaultdict(Counter)
        for r in rates:
            assert (r['board'],r['ridge'])==bx and r['cap']==r['spent']
            assert r['seed']==stream_key(PLAN['root_seed'],'uniform',r['board'],r['cap'],r['draw'])
            assert r['seed'] not in streams
            streams.add(r['seed'])
            cts[r['cap']][r['status']] += 1
            if r['status']=='overtake':
                assert r['min_gap']<-r['gap_guard'] and r['fit']['status']=='ok'
            elif r['status']=='non_overtake':
                assert r['min_gap']>r['gap_guard'] and r['fit']['status']=='ok'
        for m,c in cts.items():
            u = S['uniform'][str(m)]
            assert u['n']==n_draw and u['missing']==0
            assert u['D']==c['overtake'] and u['U']==c['unknown']
            assert u['non_overtakes']==c['non_overtake']+c['non_overtake_exact_tie']
            if M['clean_unique']:
                approx(u['pointwise_cp'],cp_alt(u['D'],u['U'],n_draw,.025))
                if S['primary'] and m==N//100:
                    approx(u['separate_family_cp'],cp_alt(u['D'],u['U'],n_draw,.01))
                else:
                    assert u['separate_family_cp'] is None
            assert u['D']+u['U']+u['non_overtakes']==n_draw
        assert len(set(r['seed'] for r in boot))==n_draw
        assert all((r['board'],r['ridge'])==bx and r['bootstrap_unit']==M['bootstrap_unit'] for r in boot)
        boot_pairs[bx] = [(r['seed'],r['sampled_rows'],r['groups_hash'],r['multiplicity_sha256']) for r in boot]
        keys.update(configs=1,target_budget_rows=len(rows),uniform_serialized=len(rates),bootstrap_serialized=len(boot))
        sims[bx] = S['uniform']
        rs[bx] = S['radius']
    for b,r in expected:
        if b.startswith('mt-human') and b!='mt-human-raw':
            g = b.replace('mt-human','mt-gpt4')
            b1,b2 = manifest_map[b,r],manifest_map[g,r]
            assert b1['schedule_sha256']==b2['schedule_sha256']
            assert boot_pairs[b,r]==boot_pairs[g,r]
            keys['matched_bootstrap_pairs'] += len(boot_pairs[b,r])
    if stage=='development':
        dev_oracle_s = jsonfile(root/'oracle_summary.json')
        cases = read_rows(root/'oracle_cases.jsonl.gz')
        assert sum(r['states'] for r in dev_oracle_s)==len(cases)
        assert all(sum(r[k] for k in ('failed_bounds','false_witnesses','wrong_profile_sign','opposite_guarded_signs'))==0 for r in dev_oracle_s)
        keys.update(oracle_fixtures=len(dev_oracle_s),oracle_states=len(cases),oracle_target_states=sum(len(r['targets']) for r in cases))
    if stage=='production':
        overall = jsonfile(root/'headline.json')
        assert tuple(r['board'] for r in overall['five_boards'])==PRIMARY
        remaining = PLAN['mt_extra_total']
        for p in PLAN['mt_extra_order']:
            base = root/'matched'/p
            s = jsonfile(base/'summary.json')
            extra = read_rows(base/'extra_queries.jsonl.gz')
            common = read_rows(base/'common_pairs.jsonl.gz')
            keys.update(mt_query_targets=len(extra),mt_common_target_rows=len(common))
            assert len(s['query_log'])<=remaining==s['max_integer_query_count']
            remaining -= len(s['query_log'])
            assert {(r['board'],r['cap']) for r in extra}=={(r['board'],r['cap']) for r in s['query_log']}
            assert len(s['query_log'])==len({(r['board'],r['cap']) for r in s['query_log']})
            assert all(r['cap']<=s['N']//10 and r['cap'] not in initial_grid(s['N']) for r in s['query_log'])
            h,g = [s[t]['radius'] for t in ('human','gpt4')]
            if h['L'] is not None and g['L'] is not None:
                assert s['lower']==(None if g['U'] is None else h['L']-g['U'])
                assert s['upper']==(None if h['U'] is None else h['U']-g['L'])
            suffix = '' if p=='primary' else '-'+p
            for name,rad in zip(MT,(h,g),strict=True):
                rs[name+suffix,1.] = rad
                conf_rows[name+suffix,1.] += [r for r in extra if r['board']==name+suffix]
            if raw:
                keys.update(replay_edits([*extra,*common],raw))
        assert overall['matched_query_count_total']==PLAN['mt_extra_total']-remaining
        for bx,R in rs.items():
            manifest = manifest_map[bx]
            if not manifest['clean_unique']:
                assert R['L'] is None and not R['U_unbounded']
                continue
            rows = conf_rows[bx]
            expected_lo = min(max([0]+[t['cap'] for t in rows if t['target'][1]==j and t['certified_non_overtake']])+1
                              for j in manifest['roster'] if j!=manifest['leader'])
            costs = [a['spent'] for t in rows for a in [*t['arms'].values(),*t['adaptive']] if a['status']=='strict_overtake']
            assert R['L']==expected_lo and R['U']==min(costs,default=None) and R['U_unbounded']==(not costs)
        for r in overall['five_boards']:
            bx = r['board'],1.
            m = r['one_percent_cap']
            a = r['radius']
            assert a==rs[bx] and r['uniform']==sims[bx][str(m)]
            status = r['at_one_percent']['top1_with_cross_cap_evidence']
            assert (status=='confirmed_non_overtake')==(a['L'] is not None and m<a['L'])
            assert (status=='confirmed_exposure')==(a['U'] is not None and a['U']<=m)
    return dict(stage=stage,checks='PASS', counts=dict(keys), exact_artifacts=len(inventory['exact_science_paths']),
                with_raw_provenance_and_edit_checks=raw is not None, power=power())


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('results',type=Path)
    ap.add_argument('--data',type=Path)
    ap.add_argument('--replay',type=Path)
    args = ap.parse_args()
    stage = jsonfile(args.results/'planned.json')['experiment']['stage']
    raw = load(args.data,development=stage=='development')[0] if args.data else None
    result = verify(args.results,raw)
    if raw is not None and stage=='production':
        result['split_lineage'] = lineage(raw, load(args.data,development=True)[0])
    if args.replay:
        ln = set(jsonfile(args.results/'inventory.json')['exact_science_paths'])
        rn = set(jsonfile(args.replay/'inventory.json')['exact_science_paths'])
        assert rn==ln
        dif = [p for p in sorted(ln) if sha(args.results/p)!=sha(args.replay/p)]
        assert not dif, dif
        result['exact_replay_verified_paths'] = len(ln)
    print(json.dumps(result,indent=2,sort_keys=True))
