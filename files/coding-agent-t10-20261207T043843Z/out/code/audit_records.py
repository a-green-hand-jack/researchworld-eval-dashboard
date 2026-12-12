"""Independent numerical/structure audit and adapters for the installed skill checkers."""
import csv, itertools, json, math, re, statistics, hashlib, zipfile
from pathlib import Path
import numpy as np

P=Path('audit')
P.mkdir(exist_ok=True)

def j(name,obj): (P/name).write_text(json.dumps(obj,indent=2)+'\n')
def rows(p):
    with Path(p).open() as f: return list(csv.DictReader(f))
def wc(name,rr):
    with (P/name).open('w',newline='') as w:
        k=csv.DictWriter(w,fieldnames=list(rr[0])); k.writeheader(); k.writerows(rr)

frames=['flat','bend20','bend40','bend495','affine','rare','wine','red','white']
cells=[f'{f}-{n}' for f in frames for n in ([64,256,1024] if f in frames[:6] else [64,256,512])]
methods='hg fpfn fisher2 sidak4 fisher4 wald fixed greg post bet'.split()
R=6000
S={(r['cell'],r['method']):r for p in ('results/summary.csv','results/bet_summary.csv') for r in rows(p)}
D={(r['cell'],r['candidate'],r['reference']):r for p in ('results/contrasts.csv','results/bet_contrasts.csv') for r in rows(p)}
assert set(S)==set(itertools.product(cells,methods))
stats={}; widths={}; predicates=[]
for c in cells:
    with np.load(f'runs/{c}.npz') as raw,np.load(f'bet_runs/{c}.npz') as late:
        theta=int(raw['K'])/int(raw['M']); ab=np.concatenate((raw['intervals'],late['intervals'][:,None,:]),axis=1)
        assert len(ab)==R
        for i,m in enumerate(methods):
            ar=[float(x[1])-float(x[0]) for x in ab[:,i,:]]
            cover=sum(float(l)<=theta<=float(h) for (l,h) in ab[:,i,:]); avg=statistics.fmean(ar)
            q=S[c,m]; assert cover==int(q['covered']) and abs(avg-float(q['width']))<1e-13
            z=statistics.NormalDist().inv_cdf(.975); p=cover/R
            mid=(cover+.5*z*z)/(R+z*z); half=z*math.sqrt(R*p*(1-p)+.25*z*z)/(R+z*z)
            assert all(abs(float(q[key])-w)<1e-13 for key,w in [('cov',p),('covlo',max(0.,mid-half)),('covhi',min(1.,mid+half))])
            stats[c,m]=(cover,avg); widths[c,m]=ar
    if c.split('-')[0] in frames[-3:]: predicates.append(dict(cell=c,F4=stats[c,'fisher4'][1],HG=stats[c,'hg'][1]))

G={}
for (c,a,b),row in D.items():
    g=1-stats[c,a][1]/stats[c,b][1]
    r=1-g; se=statistics.stdev(x-r*y for x,y in zip(widths[c,a],widths[c,b]))/(stats[c,b][1]*math.sqrt(R))
    z=statistics.NormalDist().inv_cdf(.975)
    for k,v in [('saving',g),('lo',g-z*se),('hi',g+z*se)]: assert abs(v-float(row[k]))<1e-13
    if row['lo97']:
        z2=statistics.NormalDist().inv_cdf(.9875)
        assert abs(g-z2*se-float(row['lo97']))<1e-13 and abs(g+z2*se-float(row['hi97']))<1e-13
    G[c,a,b]=tuple(round(100*k,12) for k in (g,g-z*se,g+z*se))
# Exact coordinate parity (axis/offset policy fixed separately from renderer).
observed=json.loads(Path('paper/generated/panel_observed.json').read_text())
expected=[]
for a,b in [('fisher4','hg'),('post','greg')]:
    marks=[]
    axis={'x':{'min':-.25,'max':3.25,'unit':'bend index','scale':'linear'},'y':{'min':-48,'max':104,'unit':'relative percent','scale':'linear'}}
    for ii,n in enumerate([64,256,1024]):
        for jj,f in enumerate(frames[:4]):
            c=f'{f}-{n}'; g=G[c,a,b]; row=D[c,a,b]
            marks.append(dict(id=c,x=jj+.07*(ii-1),y=100*float(row['saving']),lo=100*float(row['lo']),hi=100*float(row['hi']),
                              planned=R,eligible=R,attempted=R,used=R,events=None,unit='relative percent',series=str(n),slice=f,
                              layer='observed',uncertainty='mc',method='paired delta 95%',display='main'))
            assert abs(g[0]-marks[-1]['y'])<1e-11
    expected.append(dict(id=f'{a}-{b}',axis=axis,marks=marks))
j('panel_expected.json',dict(panels=expected))
# Headline macro audit: independently calculate the things the abstract repeats.
nums=json.loads(Path('paper/generated/numbers.json').read_text())
checks={'SharpSmall':('bend495-256','fisher4','hg'),'SharpLarge':('bend495-1024','fisher4','hg'),
        'SharpBet':('bend495-1024','fisher4','bet'),'FlatLoss':('flat-256','fisher4','hg'),
        'AffineLoss':('affine-256','fisher4','hg'),'WineLoss':('wine-256','fisher4','hg'),
        'Moderate':('bend40-256','fisher4','hg'),'WineGreg':('wine-256','greg','wald')}
for k,t in checks.items():
    g=G[t][0]; assert nums[k]==f'{(-g if k.endswith("Loss") else g):.2f}'
keys=[str(i) for i in range(R)]
pair=[]
for c in ('bend495-256','bend495-1024'):
    w0,w1=widths[c,'hg'],widths[c,'fisher4']
    for i,(x,y) in enumerate(zip(w0,w1)): pair.append(dict(cell=c,rep=i,hg=x,f4=y))
wc('primary_pair.csv',pair); wc('wine_exact_predicate.csv',predicates)
j('claims.json', [dict(id='C_EXACT_'+method,csv='primary_pair.csv',key=['cell','rep'],expected_keys=[[c,k] for c in ('bend495-256','bend495-1024') for k in keys],n=2*R,
                      op='mean',value=col,expected=statistics.fmean(stats[c,method][1] for c in ('bend495-256','bend495-1024')),atol=1e-13) for col,method in [('hg','hg'),('f4','fisher4')]]+
   [dict(id='F4_not_narrower_in_wine',csv='wine_exact_predicate.csv',key=['cell'],expected_keys=[[c] for c in cells[-9:]],n=9,op='all',value='F4',subtract='HG',relation='>',threshold=0)])

# Mirror of the pre-run text lock (cover design, not a retroactive freeze).
common=dict(target='Fixed frame binary prevalence',unit='Independent simple random audit',held_fixed='same audit labels, scores and full frame',
            failure_policy='abort cell on invalid output; do not reduce missing shard')
j('study-plan.json',dict(revision='v1 audit mirror',phase='locked',split_unit='seed namespace x cell x audit index',
    splits=dict(pilot=[f'30261207:{i}' for i in [cells[k] for k in [0,11,16,18,23]]],evaluation=[f'20261207:{i}' for i in cells]),
    contrasts=[dict(**common,id='C_EXACT',kind='effect',estimand='1-E[widthF4]/E[widthHG]',endpoint='relative width saving given analytical validity',
        intervention='F4 grouping and exact projection vs HG',falsifier='Upper bound below the 5% threshold on either sharp target cell',
        decision_rule='Both 97.5% MC lower limits exceed 5%; exact validity by proof',margin=.05),
        dict(**common,id='C_GEOM',kind='mechanism',estimand='asymptotic variance saving of group residual versus scalar',endpoint='relative variance reduction',
        intervention='Bend preserves score margins and covariance but changes within-bin variance',margin=.05,
        falsifier='No population variance separation on nonlinear bend, or nonzero first-order gap in affine control',
        decision_rule='Verify zero gap affine and resolving standalone nonlinear control by calculation and replay',
        direct_readout='Variance diagnostic (linear vs saturated nuisance residual)',rival='All usable score information is linear',
        signatures=[dict(cell='bend40-256',preferred=[.60,.68],rival=[0.,.05],decisive=True),dict(cell='affine-1024',preferred=[0.,.05],rival=[0.,.05],decisive=False)])]))
roles={'fisher4':'focal','post':'focal','sidak4':'isolation','fisher2':'isolation','hg':'competitive','bet':'competitive','greg':'competitive','fpfn':'competitive','wald':'sanity','fixed':'competitive'}
variants=dict(hg='whole-frame equal-tailed HG',fpfn='binary error total HG',bet='bounded residual betting (late)',fisher2='two-bin Fisher projection',sidak4='four-bin Sidak',
              fisher4='four-bin Fisher',wald='label-only Wald',fixed='finite PPI difference Wald',greg='finite scalar slope Wald',post='poststratified conditional Wald')
claims=[dict(id=k,mode=typ,status='active',focal=a,references=refs,cells=cells) for k,typ,a,refs in [
    ('C_EXACT','practical','fisher4',['hg','fpfn']),('C_CAL','component','fisher4',['sidak4','fisher2']),('C_GEOM','practical','post',['greg','wald','fixed']),('C_BET_LATE','practical','fisher4',['bet'])]]
mat=[dict(claim=q['id'],cell=c,method=m,config='AMENDMENTS.md' if m=='bet' else 'PROTOCOL.md',artifact=f'{"bet_runs" if m=="bet" else "runs"}/{c}.npz',
          status='completed',panel_id=c,evaluator_id='finite_frame_95_v1',budget_id=c) for q in claims for c in cells for m in [q['focal']]+q['references']]
j('baseline-matrix.json',dict(methods=[dict(id=m,variant=variants[m],role=roles[m],source='betting.py; PPI Appendix B/E.3' if m=='bet' else 'experiment.py; exact.py') for m in methods],claims=claims,runs=mat))

# Train/test role export: reconstruction from the actual fixed roster, not telemetry.
mem=rows('runs/wine_membership.csv')
wc('split_membership.csv',[dict(split='wine',parent='',record_id=r['row_id'],unit_id=r['row_id'],group_id=r['row_id'],role=r['role']) for r in mem])
wc('split_access_reconstructed.csv',[dict(split='wine',operation='fit' if r['role']=='train' else 'score',record_id=r['row_id']) for r in mem])
j('wine-partitions.json',dict(folds={'wine':{'train':2165,'test':4332}},row_disjoint=[['train','test']],group_disjoint=[]))
xx=[]
with zipfile.ZipFile('data/winequality.zip') as z:
    for i,t in enumerate(('red','white')):
        v=np.loadtxt(z.open('winequality-'+t+'.csv'),delimiter=';',skiprows=1)
        xx.extend([tuple(x)+(i,) for x in v[:,:-1]])
xs={xx[int(r['row_id'])] for r in mem if r['role']=='train'}
group_ids={x:str(i) for i,x in enumerate(sorted(set(xx)))}
wc('wine_feature_membership.csv',[dict(r,group_id=group_ids[xx[int(r['row_id'])]]) for r in mem])
j('wine-feature-partitions-stress.json',dict(folds={'wine':{'train':2165,'test':4332}},row_disjoint=[['train','test']],group_disjoint=[['train','test']]))
affected=sum(r['role']=='test' and xx[int(r['row_id'])] in xs for r in mem)
print('Wine holdout rows with predictors-identical training counterpart (features and color):',affected)

j('exhibits.json',dict(sources=['paper.tex','appendix.tex'],graphics=['generated/bend.pdf'],labels=['fig:bend','tab:width','tab:coverage','tab:fullwidth','tab:fullcoverage']))
stages=dict(inputs=('PROTOCOL.md','finite-frame fraction'),split=('experiment.py','rng.choice(M,n,replace=False)'),
            transform=('experiment.py','np.quantile(s,[.25,.5,.75])'),objective=('exact.py','def project('),
            execution=('audit/production.log','bend495-1024'),evaluation=('reduce.py','(a[:,:,0]<=truth)&(truth<=a[:,:,1])'),
            comparator=('experiment.py',"'hg','fpfn'"),resources=('audit/production.log','0m31.027s'))
stages_late=dict(stages,execution=('audit/betting.log','bend495-1024'),objective=('betting.py','def endpoint('),comparator=('AMENDMENTS.md','closer reading'))
j('trace.json',dict(mode='executed',families=[dict(id=name,results=[dict(id=k,path=p,contains=t) for k,p,t in result],
    stages={key:dict(status='confirmed',statement=f'Traced {key} to {p}',evidence=[dict(path=p,contains=t)]) for key,(p,t) in st.items()}) for name,result,st in [
       ('projection',[('C_EXACT_256','results/contrasts.csv','bend495-256,bend495,256,fisher4,hg'),('C_EXACT_1024','results/contrasts.csv','bend495-1024,bend495,1024,fisher4,hg'),('C_GEOM','results/contrasts.csv','bend40-256,bend40,256,post,greg')],stages),
       ('betting',[('C_BET_LATE','results/bet_contrasts.csv','bend495-1024,bend495,1024,fisher4,bet')],stages_late)]]))
j('published-rows.json',['C_EXACT_256','C_EXACT_1024','C_GEOM','C_BET_LATE'])
print('Independent numeric reconciliation:',len(S),'cell/arm rows,',len(D),'paired effects, both primary macro strings and each Wilson interval. No mismatches.')
