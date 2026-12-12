"""Compare transcribed PDF occurrences against audit_primary.py output. Usage: OUTPUT."""
import csv
from decimal import Decimal
import json
from pathlib import Path
import sys

p=Path(sys.argv[1]); results=json.loads((p/'recomputed.json').read_text()); claims=[]; ledger={}


def claim(place,board,key,shown,value,n,metric,method,reference='none',scope='pair',unit='submissions'):
    rid=f'{board}:{scope}:{key}'; text=str(shown); places=len(text.split('.')[1]) if '.' in text else 0
    common=dict(result_id=rid,metric=metric,method=method,reference=reference,cohort=f'{board}:{scope}',unit=unit,n=n)
    row=dict(**common,value=format(Decimal(str(value)),'f'))
    assert rid not in ledger or ledger[rid]==row
    ledger[rid]=row
    claims.append(dict(claim_id=f'{len(claims)+1:03d}',location=place,**common,shown=text,places=places))


states=('median only','mean only','both','neither')
fig2={
 'helm113':[(2,0,0,76),(3,0,1,74),(3,0,1,74),(3,1,1,73),
            (2,0,0,76),(5,0,1,72),(4,0,2,72),(3,0,3,72),
            (1,0,1,76),(4,0,2,72),(13,0,3,62),(13,0,3,62),
            (1,0,1,76),(3,0,3,72),(21,0,3,54),(29,0,11,38),
            (1,0,1,76),(3,0,3,72),(13,0,11,54),(34,0,32,12)],
 'ollv2':[(4,0,0,4569),(6,0,0,4567),(6,0,0,4567),
          (6,0,0,4567),(17,0,0,4556),(18,2,0,4553),
          (19,1,0,4553),(28,0,3,4542),(36,0,3,4534),
          (25,0,3,4545),(77,0,3,4493),(173,0,12,4388),
          (34,0,3,4536),(197,0,32,4344),(434,0,112,4027)]}
for board,r in results.items():
    n=r['n_pair']; size=r['n_three']; d,k=(57,15) if board=='helm113' else (6,2)
    cstr=f'10:{k}'
    for ix,shownrow in enumerate(fig2[board]):
        ks=(1,6,15,29) if board=='helm113' else (1,2,3)
        c= (1,2,5,10,20)[ix//len(ks)]; j=ks[ix%len(ks)]; addr=f'{c}:{j}'
        for f,(label,shown,value) in enumerate(zip(states,shownrow,r['cells'][addr])):
            claim(f'p.6 Figure 2: {board}, {c} pp, k={j}, {label}',board,f'cell:{addr}:{f}',shown,value,n,label,'median','mean')
    row=(66,1,1) if board=='helm113' else (537,2,0)
    for i,s in enumerate(('median only anywhere','mean only anywhere','both directions')):
        for place in ['p.5 Table 1','p.5 §5.2']:
            claim(f'{place}: {board} {s}',board,'union'+str(i),row[i],r['union'][i],n,s,'median','mean')
    shown=(21,0,3,54) if board=='helm113' else (77,0,3,4493)
    for f,s in enumerate(states):
        claim(f'p.5 §5.2: {board}, cap 10 pp quarter breadth {s}',board,f'cell:{cstr}:{f}',shown[f],r['cells'][cstr][f],n,s,'median','mean')
    both,m=r['magnitude_c10'];
    claim(f'p.5 §5.2: {board}, signed breadth change at cap 10 pp',board,'magnitude_c10',-23 if board=='helm113' else -3,m,both,'median signed breadth','median','mean','pair_both_at_10','tasks')
    seq=[(67,46),(17,7),(24,17),(53,26),(0,0),(1,1),(0,0),(0,0)] if board=='helm113' else [(497,405),(126,50),(180,138),(277,178),(0,0),(3,2),(0,0),(0,0)]
    for i,(z,w) in enumerate(zip(seq,r['crossed']['median_only']+r['crossed']['mean_only'])):
        direction=('median-only','mean-only')[i//4]; behavior=('gain separates','gap separates','both pass','both fail')[i%4]
        for j,unit in enumerate(('budget cells','submissions')):
            claim(f'p.7 Table 2: {board} {direction} {behavior} {unit}',board,f'crossed:{i}:{j}',z[j],w[j],None,behavior,'crossed gaps',direction,'discordant_limited',unit)
    shown='7.03' if board=='helm113' else '0.40'
    claim(f'p.7 §5.4: {board}, cap 10 pp quarter breadth uniform median win share',board,'uniform_anchor',shown,r['uniform_at_anchor_percent'][1],size,'uniform win share','median',scope='three',unit='percent')
    shown='30.77' if board=='helm113' else '1.73'
    claim(f'p.7 §5.4: {board}, cap 10 pp quarter breadth optimal median win share',board,'oracle_anchor',shown,100*r['oracle_at_anchor_three'][1]/size,size,'optimal win share','median',scope='three',unit='percent')
    for ix,w in enumerate((11,16,11) if board=='helm113' else (11,38,39)):
        claim(f'p.4 §5.1 and p.12 Table 3: {board} cap 5 pp full breadth {ix}',board,f'full_c5:{ix}',w,r['full_support']['5'][ix],size,'reach at full breadth',('mean','median','borda')[ix],scope='three')

board='ollv2'; r=results[board]; n=r['n_pair']
for place in ('p.1 abstract','p.6 Figure 2 footer','pp.5–6 §5.2'):
    for f,w in enumerate((434,0)):
        claim(f'{place}, cap 20 pp k=3 {states[f]}',board,f'cell:20:3:{f}',w,r['at20_k3'][f],n,states[f],'median','mean')
    for f,w in enumerate((38,229)):
        claim(f'{place}, cap 20 pp k=6 {states[f]}',board,f'cell:20:6:{f}',w,r['at20_k6'][f],n,states[f],'median','mean')
for f,w in [(2,609),(3,3697)]:
    claim(f'p.6 §5.2, cap 20 pp k=6 {states[f]}',board,f'cell:20:6:{f}',w,r['at20_k6'][f],n,states[f],'median','mean')
for f,w in enumerate((34,138)):
    claim(f'p.7 §5.4, cap 20 pp k=3 removing MMLU-PRO, {states[f]}',board,f'cell:20:3:{f}',w,r['drop_mmlu_pro_c20_k3'][2][f],4572,states[f],'median','mean','fixed_overlap_drop_mmlu_pro')
claim('p.6 §5.3 and p.20 Table 22, median-only becomes both',board,'k3_to_k6_med_only_both',424,r['transition'][1][3],n,'median-only then both','median','mean')

(p/'claim-inventory.json').write_text(json.dumps(claims,indent=2)+'\n')
with (p/'claim-ledger.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames='result_id metric method reference cohort unit value n'.split(),lineterminator='\n'); w.writeheader(); w.writerows(ledger.values())
