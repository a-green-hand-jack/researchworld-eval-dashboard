from vocab5 import *
import json
T=np.array([[json.loads(l)[k] for k in ['non_vocab_parameters','vocab_size','num_characters']] for l in open('/data/scaling_law/sldbench__vocab_scaling_law__test.jsonl')])
P={}
for nm in ['B','G','J','K','B2']:
    pred,unp,u00=F[nm]
    rng=np.random.default_rng(0)
    u0s=[u00+rng.normal(size=len(u00))*.4 for _ in range(8)]
    p,u=fit(X,y,pred,u0s,unp)
    P[nm]=pred(T,p)
    # also prediction at V=64512 same N,D for comparison
    T2=T.copy();T2[:,1]=64512
    P[nm+'_64']=pred(T2,p)
np.set_printoptions(precision=3,suppress=True,linewidth=200)
for nm in ['B','G','J','K','B2']:
    print(nm,'rms diff vs B',np.sqrt(np.mean((P[nm]-P['B'])**2)),' mean delta(96k-64k)',np.mean(P[nm]-P[nm+'_64']))
for i in range(0,120,10): print(T[i,0]/1e6,T[i,2]/1e9,[round(P[nm][i],3) for nm in ['B','G','J','K','B2']],[round(P[nm][i]-P[nm+'_64'][i],3) for nm in ['B','G','J','K','B2']])
