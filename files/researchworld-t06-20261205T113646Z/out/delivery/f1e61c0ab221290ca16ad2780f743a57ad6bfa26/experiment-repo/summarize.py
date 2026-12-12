"""Join only delivered per-case results; build paper and figure lookup records."""
import argparse
import json
from pathlib import Path
from collections import Counter
import numpy as np
from common import write_json
from ingest import PRIMARY_SEED,REPEAT_SEEDS


def read(path):
    return json.loads(Path(path).read_text())


def keyed(report):
    return {(p['canonical_a'],p['canonical_b']):p for p in report['pairs']}


def strict(p): return p['baseline_sign'] in (-1,1)


def status(p,k,method=None):
    if not strict(p): return 'tie' if p['baseline_sign']==0 else 'unknown_direction'
    if 'stable_k' not in p: return 'not_audited'
    if method:
        m=p['methods'].get(method)
        if m is None: return 'not_audited'
        if m['loss'] is not None and m['loss']['used']<=k: return 'witnessed'
        return 'not_witnessed'
    if p['loss_k'] is not None and p['loss_k'] <= k: return 'witnessed'
    if p['stable_k']>=k: return 'stable'
    return 'unresolved'


def one_bracket(pairs,k):
    counted=Counter(status(p,k) for p in pairs)
    n=len(pairs)
    assert not counted.keys()-{'stable','witnessed','unresolved'}
    return dict(n=n,stable=counted['stable'],witnessed=counted['witnessed'],unresolved=counted['unresolved'],
                L=counted['witnessed']/n if n else None,U=(n-counted['stable'])/n if n else None)


def paired(h,g):
    hh,gg=keyed(h),keyed(g)
    assert hh.keys()==gg.keys()
    ids=sorted(hh)
    modes={}; directions=[]
    for q in ids:
        a,b=hh[q],gg[q]
        sa,sb=a['baseline_sign'],b['baseline_sign']
        mode='non_strict' if not (strict(a) and strict(b)) else 'concordant' if sa==sb else 'opposite'
        modes[q]=mode
        directions.append(dict(canonical_a=q[0],canonical_b=q[1],pair=a['pair'],human_sign=sa,gpt_sign=sb,
                               human_margin=a['baseline_margin']*(-1 if sa==-1 else 1),
                               gpt_margin=b['baseline_margin']*(-1 if sb==-1 else 1),relation=mode))
    assert h['N']==g['N'] and h['cell_keys']==g['cell_keys'] and h['budgets']==g['budgets']
    out=[]; cases=[]
    for k in h['budgets']:
        for q in ids:
            a,b=hh[q],gg[q]
            cases.append(dict(pair=a['pair'],k=k,human=status(a,k),gpt=status(b,k),relation=modes[q]))
        for family in ('both_strict','concordant'):
            use=[q for q in ids if modes[q]=='concordant' or (family=='both_strict' and modes[q]=='opposite')]
            a=one_bracket([hh[q] for q in use],k); b=one_bracket([gg[q] for q in use],k)
            # Compute exact integer count differences before division, including exact zero.
            L=a['witnessed']+b['stable']-a['n']; U=a['n']-a['stable']-b['witnessed']
            low=L/len(use) if use else None; high=U/len(use) if use else None
            decision=('no_coverage' if not use else 'human_higher' if L>0 else 'gpt_higher' if U<0 else
                      'equal_fraction' if L==U==0 else 'not_identified')
            out.append(dict(family=family,N=h['N'],k=k,n=len(use),total=len(ids),human=a,gpt=b,
                            L=low,U=high,L_num=L,U_num=U,decision=decision))
    return dict(views=[h['view'],g['view']],seed=h['seed'],N=h['N'],eligible_human=h['eligible'],eligible_gpt=g['eligible'],
                coverage=dict(Counter(modes.values())),directions=directions,by_budget=out,cases=cases)


def lookup_resample(folder,view):
    rnd=read(folder/f'{view}_random.json')
    boots=[read(folder/f'{view}_{m}.json') for m in ('row','stratified') if (folder/f'{view}_{m}.json').exists()]
    if (folder/f'{view}_question.json').exists(): boots.append(read(folder/f'{view}_question.json'))
    return ({(p['pair'],p['k']):p for p in rnd['pairs']},
            {b['mode']:{p['pair']:p for p in b['pairs']} for b in boots})


def role_rows(reports,resample):
    out=[]
    for r in reports:
        random,boots=lookup_resample(resample,r['view'])
        for role in range(1,6):
            found=[p for p in r['pairs'] if p['role']==role]
            assert len(found)<=1
            p=found[0] if found else None
            for label,k in [('k1',1),('k2',2),('k4',4),('k8',8),('0.1%',r['N']//1000),('1%',r['N']//100)]:
                out.append(dict(view=r['view'],role=role,cut=label,k=k,N=r['N'],eligible=r['eligible'],
                                state=status(p,k) if p else 'rank_unresolved',target=p['pair'] if p else None,
                                a=p['a'] if p else None,b=p['b'] if p else None,
                                margin=p['baseline_margin'] if p else None,
                                lower=p['lower_k'] if p else None,upper=p['loss_k'] if p else None,
                                reversal=p['reversal_k'] if p else None,
                                random=random.get((p['pair'],k)) if p else None,
                                bootstrap={m:table.get(p['pair']) for m,table in boots.items()} if p else None))
    return out


def same_size(balanced,natural):
    assert balanced['N']==natural['N'] and balanced['seed']==natural['seed']
    b,n=keyed(balanced),keyed(natural)
    common=[q for q in n if strict(n[q]) and strict(b[q])]
    concordant=[q for q in common if n[q]['baseline_sign']==b[q]['baseline_sign']]
    out=[]
    for k in natural['budgets']:
        all_rows=[dict(pair=n[q]['pair'],natural=status(n[q],k),balanced=status(b[q],k),
                  natural_sign=n[q]['baseline_sign'],balanced_sign=b[q]['baseline_sign']) for q in n]
        for name,f in [('both_strict',common),('concordant',concordant)]:
            l=one_bracket([n[q] for q in f],k); r=one_bracket([b[q] for q in f],k)
            L=l['witnessed']+r['stable']-len(f); U=len(f)-l['stable']-r['witnessed']
            out.append(dict(k=k,N=natural['N'],family=name,n=len(f),natural=l,balanced=r,
                            L=L/len(f) if f else None,U=U/len(f) if f else None,L_num=L,U_num=U,cases=all_rows))
    overlap=len(set(map(tuple,balanced['cell_keys']))&set(map(tuple,natural['cell_keys'])))
    return dict(judge=natural['view'].split('_')[-1],seed=natural['seed'],overlap=overlap,N=natural['N'],
                by_budget=out,eligible_balanced=balanced['eligible'],eligible_natural=natural['eligible'])


def comparison_methods(reports):
    out=[]
    for r in reports:
        for method in ('pooled','full','incident','nonincident','h2h_first'):
            d=[p['methods'][method] for p in r['pairs'] if method in p.get('methods',{})]
            if not d: continue
            for k in r['budgets']:
                out.append(dict(view=r['view'],method=method,k=k,n=len(d),N=r['N'],
                                witness=sum(m['loss'] is not None and m['loss']['used']<=k for m in d),
                                reverse=sum(m['reversal'] is not None and m['reversal']['used']<=k for m in d),
                                # Whole-arm search effort, not per plotted budget (the search is reused).
                                capped_proposals=sum(m['proposal_cap'] for m in d),
                                actual_proposals=sum(len(m['attempts']) for m in d),
                                actual_refits=sum(m['refits'] for m in d),search_seconds=sum(m['seconds'] for m in d)))
    return out


def rule_cases(base,alt):
    a,b=keyed(base),keyed(alt)
    out=[]
    for q in a:
        p,r=a[q],b[q]
        if p['pair'] not in alt['selected']: continue
        d=dict(view=base['view'],alternative=alt.get('tag') or alt['view'],pair=p['pair'],canonical_a=q[0],canonical_b=q[1],
               baseline_direction=p['baseline_sign'],alternative_direction=r['baseline_sign'],
               primary_role=p['role'],alternative_role=r['role'],primary_rank_a=p['rank_a'],primary_rank_b=p['rank_b'],
               alternative_rank_a=r['rank_a'],alternative_rank_b=r['rank_b'],primary_order=[p['a'],p['b']],alt_order=[r['a'],r['b']],
               primary_margin=p['baseline_margin'],alternative_margin=r['baseline_margin'],
               primary_lower=p.get('lower_k'),primary_upper=p.get('loss_k'),
               alternative_lower=r.get('lower_k'),alternative_upper=r.get('loss_k'))
        for cut,k1,k2 in [(f'k{k}',k,k) for k in [1,2,4,8]]+[(f'{fraction/10}%',base['N']*fraction//1000,alt['N']*fraction//1000) for fraction in [1,10]]:
            out.append(dict(d,cut=cut,k_primary=k1,k_alternative=k2,N_primary=base['N'],N_alternative=alt['N'],
                            eligible_primary=base['eligible'],eligible_alternative=alt['eligible'],
                            primary_state=status(p,k1),alternative_state=status(r,k2)))
    return out


def main():
    a=argparse.ArgumentParser(__doc__); a.add_argument('--audit',type=Path,default=Path('work/audit'))
    a.add_argument('--resample',type=Path,default=Path('work/resample')); a.add_argument('--out',type=Path,default=Path('work/summary'))
    args=a.parse_args(); root=args.audit; out=args.out
    arena=read(root/'arena.json'); core=[read(root/f'mt_common_{x}.json') for x in ('human','gpt')]
    write_json(out/'paired_mt.json',paired(*core))
    write_json(out/'rank_roles.json',role_rows([arena,*core],args.resample))
    mt=[*core,*[read(root/f'mt_{s}_{x}.json') for s in ('original','balanced','natural') for x in ('human','gpt')]]
    write_json(out/'design_ledger.json',dict(views=[x['view_ledger'] for x in [arena,*mt]],arena=read(root/'ingest_arena.json'),
                                           mt={k:v for k,v in read(root/'ingest_mt.json').items() if k!='exact_cells'}))
    repeats=[]; nbar=[]
    for seed in (PRIMARY_SEED,*REPEAT_SEEDS):
        for scheme in ('common','balanced','natural'):
            pairs=[read(root/(f'mt_{scheme}_{x}'+('' if seed==PRIMARY_SEED else f'_seed{seed}')+'.json')) for x in ('human','gpt')]
            q=paired(*pairs); repeats.append(dict(scheme=scheme,**q))
            if scheme=='balanced': ba=pairs
            if scheme=='natural':
                nbar.extend(same_size(b,n) for b,n in zip(ba,pairs))
    write_json(out/'mt_repeats.json',repeats); write_json(out/'mt_same_size.json',nbar)
    rules=[]
    for r in [arena,*core]:
        for tag in ('ridge001','ridge1','mutable_ties'):
            alt=read(root/(r['view']+'_'+tag+'.json')); rules.extend(rule_cases(r,alt))
    for r in core:
        alt=read(root/(r['view'].replace('common','drop_inconsistent')+'.json')); rules.extend(rule_cases(r,alt))
    write_json(out/'rule_cases.json',rules)
    options={tag:paired(*[read(root/f'mt_common_{x}_{tag}.json') for x in ('human','gpt')])
             for tag in ('ridge001','ridge1','mutable_ties')}
    options['drop_inconsistent']=paired(*[read(root/f'mt_drop_inconsistent_{x}.json') for x in ('human','gpt')])
    write_json(out/'paired_mt_rules.json',options)
    write_json(out/'method_comparison.json',comparison_methods([arena,*mt]))

if __name__=='__main__': main()
