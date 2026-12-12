"""Transcription of visible claim occurrences in eafaeb80788c (not a producer import)."""
import json
import sys

claims = []


def claim(board, metric, shown, location, unit='edits', method='all-edit plus witness', ref='clean leader', n=None):
    shown = str(shown)
    claims.append(dict(claim_id=f'pinned-{len(claims)+1:03}', location=location,
                       result_id=f'{board}:{metric}', metric=metric, method=method, reference=ref,
                       cohort=board, unit=unit, shown=shown, n=n,
                       places=len(shown.partition('.')[2])))


boards=['arena','mt-human','mt-gpt4','nba-2014','nba-2015']
N=[45931,1481,1481,1230,1230]; caps=[459,14,14,12,12]
Ls=[6,15,37,3,5]; Us=[6,29,74,4,7]
fig_shares=['0.9993','0.9453','0.9453','0.9756','0.9756']
Ds=[17,0,0,7,0]; Ns=[1200]*5
entrant=[63,6,6,30,30]; ties=[14148,316,387,0,0]; gaps=['0.0282','0.305','0.826','0.185','0.546']
cols=['targets','direct','clean','profile','found','global','norm','norm_extra','dir','dir_extra','cert','resolved']
tab2=[[62,3,50,50,50,4,0,0,0,0,4,54], [5,0,0,0,0,5,4,0,5,0,5,5],
      [5,0,0,0,0,5,5,0,5,0,5,5], [29,0,10,10,10,13,0,0,0,0,13,23], [29,0,5,5,5,16,0,0,0,0,16,21]]
boots=[[386,'-0.084','0.0297','0.147'], [17,'0.042','0.286','0.524'], [0,'0.484','0.827','1.182'],
       [452,'-0.435','0.0812','0.612'], [124,'-0.267','0.381','0.932']]
grid=[[(1,0,'0.000','0.307'),(45,0,'0.000','0.307'),(114,0,'0.000','0.307'),(229,0,'0.000','0.307'),
       (459,17,'0.827','2.259'),(918,86,'5.772','8.775'),(2296,263,'19.606','24.366')],
      [(m,0,'0.000','0.307') for m in (1,3,7,14,29,74)], [(m,0,'0.000','0.307') for m in (1,3,7,14,29,74)],
      [(1,0,'0.000','0.307'),(3,0,'0.000','0.307'),(6,0,'0.000','0.307'),(12,7,'0.235','1.198'),
       (24,34,'1.970','3.937'),(61,163,'11.694','15.653')],
      [(m,0,'0.000','0.307') for m in (1,3,6,12,24)]+[(61,7,'0.235','1.198')]]
for i,b in enumerate(boards):
    for k,v in [('N',N[i]),('entrants',entrant[i]),('ties',ties[i]),('clean-gap',gaps[i])]:
        claim(b,k,v,f'p.3 Table 1 {b} {k}', 'log-odds' if k=='clean-gap' else 'count','board accounting','none')
    for k,v in [('L',Ls[i]),('U',Us[i]),('cap',caps[i]),('share',fig_shares[i])]:
        claim(b,k,v,f'p.4 Figure 1 A {b} {k}', 'percent' if k=='share' else 'edits')
    claim(b,'N',N[i],f'p.4 Figure 1 left {b} N','count','board accounting','none')
    for k,v in [('D',Ds[i]),('Q',0),('n',Ns[i])]:
        claim(b,k,v,f'p.4 Figure 1 B {b} {k}','draws','uniform exact count',str(caps[i]),Ns[i])
    for k,v in zip(cols,tab2[i],strict=True):
        claim(b,'coverage-'+k,v,f'p.5 Table 2 {b} {k}','targets','same-cap evidence',str(caps[i]),tab2[i][0])
    for m,d,lo,hi in grid[i]:
        for k,v,unit in [('D',d,'draws'),('unknown',0,'draws'),('low',lo,'percent'),('high',hi,'percent')]:
            claim(b,f'grid{m}-{k}',v,f'p.11 Table 3 {b} {m} edits {k}',unit,'uniform exact count',str(m),1200)
    for k,v in zip(['D','lo','median','hi'],boots[i],strict=True):
        claim(b,'boot-'+k,v,f'p.12 Table 5 {b} {k}','draws' if k=='D' else 'log-odds','fixed roster bootstrap','clean leader',1200)
for b, val,loc in [('arena','2.43','p.4 l.211'),('nba-2014','1.33','p.4 l.216'),('nba-2015','0.38','p.4 l.216')]:
    claim(b,'upper',val,loc,'percent','uniform exact count',str(caps[boards.index(b)]),1200)
claim('arena','L',6,'p.1 abstract l.21')
claim('arena','U',6,'p.4 Results l.216-219')
claim('arena','boot-D',386,'p.5 l.253-254','draws','fixed roster bootstrap','clean leader',1200)
for met,v in [('clean',65),('profile',65),('targets',130),('same',36),('direct',3),('off_edge',62),('cert',43),('resolved',108)]:
    claim('five-boards','coverage-'+met,v,'p.5 §5.3 '+met,'targets','same-cap evidence','five primary caps',130)
for met,v in [('fixtures',12),('target-states',1649),('unknowns',12)]:
    claim('oracle',met,v,'p.5 §5.3 exhaustive check '+met,'count','exhaustive check','independent solver')
for k,values in [('primary',(7,-59,-8,1,15,29,37,74)),('no-inconsistent',(6,-17,-7,2,13,18,25,30)),('restored',(9,-26,-10,2,19,27,37,45))]:
    for m,v in zip(('K','diff-L','diff-U','query-count','human-L','human-U','gpt-L','gpt-U'),values,strict=True):
        claim(f'mt-{k}',m,v,f'p.13 Table 7 {k} {m}', 'queries' if m=='query-count' else 'edits',
              'matched radius subtraction','expert minus GPT-4')
for m,v in [('K',7),('diff-L',-59),('diff-U',-8),('human-L',15),('human-U',29),('gpt-L',37),('gpt-U',74),('one-cell','0.0675'),('K-share','0.4727')]:
    claim('mt-primary',m,v,f'p.4 Figure 2 {m}', 'percent' if m in ('one-cell','K-share') else 'edits',
          'matched radius subtraction','expert minus GPT-4')
claim('mt-primary','diff-U',-8,'p.1 abstract l.26–27 (direction reversed in sentence)','edits','matched radius subtraction','expert minus GPT-4')
for nm,cap,d,lo,hi in [('arena-restored_r1',573,278,'20.806','25.660'),('arena_r0.1',459,49,'3.036','5.363'),('arena_r10',459,0,'0.000','0.307')]:
    for k,v,unit in [('D',d,'draws'),('cap',cap,'edits'),('lo',lo,'percent'),('hi',hi,'percent')]:
        claim(nm,k,v,f'p.12 Table 6 {nm} {k}',unit,'uniform exact count',str(cap),1200)
with open(sys.argv[1],'w',encoding='utf-8') as f:
    json.dump(claims,f,indent=2)
