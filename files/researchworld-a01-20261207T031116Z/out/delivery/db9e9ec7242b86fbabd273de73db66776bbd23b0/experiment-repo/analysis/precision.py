"""Primary-vs-coarse lattice sensitivity, with raw exact replay of all boundary cases."""
import argparse
from collections import Counter
import json
from math import lcm
from pathlib import Path
from time import process_time

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from panel import CAPS, PLAN, PLAN_PATH, digest, describe, pq_write, write_json
from source import load
from solvers import RULES, baselines, mean, median, rivals_and_ranks


def read_case_tables(path, ids):
    manifest = json.loads((path/'manifest.json').read_text())
    assert manifest['files'] == {p.name:digest(p) for p in path.iterdir() if p.name != 'manifest.json'}
    base = pq.read_table(path/'targets.parquet').to_pylist()
    assert [r['target'] for r in base] == list(ids)
    cases = {(r['target'],r['dose'],r['rule']):r['k'] for r in pq.read_table(path/'cases.parquet').to_pylist()}
    first = {(r['target'],r['rule']):r['first_passing_dose_index_by_breadth']
             for r in pq.read_table(path/'dose_brackets.parquet').to_pylist()}
    assert len(cases)==len(ids)*len(CAPS)*len(RULES) and len(first)==len(ids)*len(RULES)
    return base,cases,first


def compare_sign(a,b):
    return (a > b).astype(np.int8) - (a < b)


def transition(a,b,diff):
    x=a[diff]; y=b[diff]
    code=(x.astype(np.int64)+2)*5+y+2
    return {f'{q//5-2}_to_{q%5-2}':int(c) for q,c in zip(*np.unique(code,return_counts=True))}


def run(cache, root, board_name):
    start=process_time()
    board=load(cache,board_name)
    keep, cols, hi, _, sh, _, _=describe(board,cache,'primary')
    k2,c2,lo,_,sl,_,_ =describe(board,cache,'precision9')
    assert keep==k2 and cols==c2
    ids=[board.ids[i] for i in keep]
    n,d=hi.shape
    paths=[root/s/board_name for s in ('primary','precision9')]
    hh,ch,fh=read_case_tables(paths[0],ids)
    hl,cl,fl=read_case_tables(paths[1],ids)
    raw=[[board.raw[i][j] for j in cols] for i in keep]
    denominator=lcm(100,*(f.denominator for row in raw for f in row))
    raw=np.array([[int(f*denominator) for f in row] for row in raw],dtype=object)
    bh,vh=baselines(hi); rh,_,_=rivals_and_ranks(vh)
    bl,vl=baselines(lo); rl,_,_=rivals_and_ranks(vl)
    br,vr=baselines(raw); rr,ar,tr=rivals_and_ranks(vr)
    per_rule={}
    changed_ids=set()
    for j,rule in enumerate(RULES):
        keys=[(i,t) for i,t in enumerate(ids)]
        rank_changed={i for i,t in keys if hh[i][rule+'_rank']!=hl[i][rule+'_rank']}
        tie_changed={i for i,t in keys if hh[i][rule+'_tie_size']!=hl[i][rule+'_tie_size']}
        rank_or_tie=rank_changed | tie_changed
        changed_ids.update(rank_or_tie)
        hist=Counter()
        for i in rank_or_tie:
            h = hh[i][rule+'_rank'],hh[i][rule+'_tie_size']
            l = hl[i][rule+'_rank'],hl[i][rule+'_tie_size']
            z = ar[i,j],tr[i,j]
            hist['raw_matches_primary' if z==h else ('raw_matches_coarse' if z==l else 'raw_matches_neither')]+=1
        changed_pairs=[(t,c,rule) for t in ids for c in CAPS if ch[t,c,rule]!=cl[t,c,rule]]
        top=lambda r:[t for t,z in zip(ids,r) if z==1]
        per_rule[rule]=dict(rank_changed_targets=len(rank_changed),tie_size_changed_targets=len(tie_changed),
                            rank_or_tie_changed_raw_match=dict(hist),top_primary=top([r[rule+'_rank'] for r in hh]),
                            top_coarse=top([r[rule+'_rank'] for r in hl]),top_raw=top(ar[:,j]),
                            k_changed_target_caps=len(changed_pairs),k_changed_targets=len({t for t,c,r in changed_pairs}),
                            reachability_changed_target_caps=sum((ch[key] is None)!=(cl[key] is None) for key in changed_pairs),
                            zero_breadth_changed_target_caps=sum((ch[key]==0)!=(cl[key]==0) for key in changed_pairs),
                            dose_bracket_changed_target_breadths=sum(a!=b for t in ids for a,b in zip(fh[t,rule],fl[t,rule])),
                            dose_bracket_changed_targets=sum(fh[t,rule]!=fl[t,rule] for t in ids))
    counts=Counter(); order_transitions={c:Counter() for c in CAPS}; update_transitions={c:Counter() for c in CAPS}
    count_dose={c:Counter() for c in CAPS}; full_sign={rule:Counter() for rule in RULES}; matches={rule:Counter() for rule in RULES}
    raw_moves={rule:Counter() for rule in RULES}
    boundary=[]; baseline_details=[]
    hi_u=[np.minimum(sh,hi+c*sh//100) for c in CAPS]
    lo_u=[np.minimum(sl,lo+c*sl//100) for c in CAPS]
    for i,t in enumerate(ids):
        eh,el=compare_sign(hi[i],hi),compare_sign(lo[i],lo)
        z=eh!=el
        counts['baseline_directed_task_rival_relations_changed']+=int(z.sum())
        if z.any() or i in changed_ids:
            er=compare_sign(raw[i],raw)
            counts['baseline_changed_relations_raw_matches_primary']+=int(((er==eh)&z).sum())
            counts['baseline_changed_relations_raw_matches_coarse']+=int(((er==el)&z).sum())
            baseline_details.append(dict(target=t,task_rival_relations_changed=int(z.sum()),
                                         **{f'{rule}_{key}':int(obj[i,j]) for j,rule in enumerate(RULES)
                                            for key,obj in [('rank_raw',ar),('tie_size_raw',tr)]}))
        for ci,c in enumerate(CAPS):
            uh,ul=hi_u[ci][i],lo_u[ci][i]
            h, v = compare_sign(uh,hi),compare_sign(ul,lo)
            # A target is never its own rival. Compare per-directed-rival rather than unordered pairs.
            h[i]=v[i]=0
            ph,pl=h-eh,v-el
            z=h!=v; q=ph!=pl
            o1,o2=int(z.sum()),int(q.sum())
            co=count_dose[c]; co['saturated_relation_changes']+=o1; co['borda_update_changes']+=o2
            if o1 or o2:
                order_transitions[c].update(transition(h,v,z)); update_transitions[c].update(transition(ph,pl,q))
            bhc,bhg=bh.problem(i,uh); blc,blg=bl.problem(i,ul)
            f_hi=[int(uh.sum()-rh[i,0]),int(np.sort(uh)[(d-1)//2]+np.sort(uh)[d//2]-rh[i,1]),
                  int((bhc.sum(axis=1)-bhg).min())]
            f_lo=[int(ul.sum()-rl[i,0]),int(np.sort(ul)[(d-1)//2]+np.sort(ul)[d//2]-rl[i,1]),
                  int((blc.sum(axis=1)-blg).min())]
            signs_changed=[np.sign(a)!=np.sign(b) for a,b in zip(f_hi,f_lo)]
            k_hi=[ch[t,c,rule] for rule in RULES]; k_lo=[cl[t,c,rule] for rule in RULES]
            if not (o1 or o2 or i in changed_ids or k_hi!=k_lo or any(signs_changed)):
                continue
            ur=np.minimum(denominator,raw[i]+c*denominator//100)
            hraw=compare_sign(ur,raw); hraw[i]=0
            praw=hraw-compare_sign(raw[i],raw)
            co['saturated_changed_raw_matches_primary']+=int(((hraw==h)&z).sum())
            co['saturated_changed_raw_matches_coarse']+=int(((hraw==v)&z).sum())
            co['borda_changed_updates_raw_matches_primary']+=int(((praw==ph)&q).sum())
            co['borda_changed_updates_raw_matches_coarse']+=int(((praw==pl)&q).sum())
            raw_ans=[mean(raw[i],ur,int(rr[i,0])),median(raw[i],ur,int(rr[i,1])),br.solve(i,ur)]
            brc,brg=br.problem(i,ur)
            sv=np.sort(ur)
            f_raw=[int(ur.sum()-rr[i,0]),int(sv[(d-1)//2]+sv[d//2]-rr[i,1]),int((brc.sum(axis=1)-brg).min())]
            sig=[]
            for j,rule in enumerate(RULES):
                u = raw_ans[j].k
                raw_moves[rule]['breadth_differs_from_primary'] += int(u!=k_hi[j])
                raw_moves[rule]['full_support_margin_sign_differs_from_primary'] += int(np.sign(f_raw[j])!=np.sign(f_hi[j]))
                if k_hi[j]!=k_lo[j]:
                    matches[rule]['raw_matches_primary' if u==k_hi[j] else ('raw_matches_coarse' if u==k_lo[j] else 'raw_matches_neither')]+=1
                if signs_changed[j]:
                    full_sign[rule]['changed_signs']+=1
                    full_sign[rule]['raw_matches_primary' if np.sign(f_raw[j])==np.sign(f_hi[j]) else (
                        'raw_matches_coarse' if np.sign(f_raw[j])==np.sign(f_lo[j]) else 'raw_matches_neither')]+=1
                for name, a in [('primary',f_hi),('coarse',f_lo),('raw',f_raw)]:
                    sig.append((f'{rule}_full_support_margin_sign_{name}',int(np.sign(a[j]))))
            boundary.append(dict(target=t,dose=c,saturated_relation_changes=o1,borda_update_changes=o2,
                                 **dict(sig), **{f'{r}_k_{key}':a for j,r in enumerate(RULES)
                                                 for key,a in [('primary',k_hi[j]),('coarse',k_lo[j]),('raw',raw_ans[j].k)]}))
    for rule in RULES:
        per_rule[rule]['full_support_margin_signs']={'changed_signs':0, **full_sign[rule]}
        per_rule[rule]['changed_k_raw_matches']=dict(matches[rule])
        per_rule[rule]['on_raw_replayed_boundary']=dict(raw_moves[rule])
        assert sum(matches[rule].values())==per_rule[rule]['k_changed_target_caps']
    dest=root/'precision_audit'/board_name
    assert not (dest/'manifest.json').exists()
    dest.mkdir(parents=True,exist_ok=True)
    variants=('primary','coarse','raw')
    boundary_schema=pa.schema([('target',pa.string()),('dose',pa.int16()),('saturated_relation_changes',pa.int32()),
                              ('borda_update_changes',pa.int32()),
                              *[(f'{r}_full_support_margin_sign_{name}',pa.int8()) for r in RULES for name in variants],
                              *[(f'{r}_k_{name}',pa.int16()) for r in RULES for name in variants]])
    baseline_schema=pa.schema([('target',pa.string()),('task_rival_relations_changed',pa.int32()),
                              *[(f'{r}_{key}',pa.int32()) for r in RULES for key in ('rank_raw','tie_size_raw')]])
    pq_write(dest/'boundary_cases.parquet',boundary,boundary_schema)
    pq_write(dest/'baseline_boundary_targets.parquet',baseline_details,baseline_schema)
    write_json(dest/'summary.json',dict(board=board_name,n=n,d=d,scales=[sh,sl],scope='primary roster, strict first',
               raw_common_denominator=str(denominator), baseline_crossings=dict(counts),
               raw_replayed_target_cap_count=len(boundary),rules=per_rule,
               by_cap=[dict(dose=c,**dict(count_dose[c]),saturated_transitions=dict(sorted(order_transitions[c].items())),
                            update_transitions=dict(sorted(update_transitions[c].items()))) for c in CAPS]))
    write_json(dest/'manifest.json',dict(plan_sha256=digest(PLAN_PATH),parent_manifests={p.parent.name:digest(p/'manifest.json') for p in paths},
                                        files={f.name:digest(f) for f in sorted(dest.iterdir())}))
    print(dict(board=board_name,boundary_cases=len(boundary),cpu_seconds=round(process_time()-start,3)),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--board', required=True, choices=list(PLAN['primary']))
    parser.add_argument('--cache', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    a=parser.parse_args(); run(a.cache,a.out,a.board)
