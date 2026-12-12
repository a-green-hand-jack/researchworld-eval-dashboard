import pickle,numpy as np
from pol import *; from custom_selective import TARGET_COVERAGE_DEFAULT
exec(open('final_body.py').read())
from run4 import Band
c1=pickle.load(open('cache.pkl','rb')); c2=pickle.load(open('cache2.pkl','rb')); cache={**c1,**c2}
def J(res): return {d:(r[:,0]+r[:,1]+r[:,2]).mean() for d,r in res.items()}
rows={'conf':Conf,'group':Group,'final':SelectivePolicy}
out={}
for n,P in rows.items(): out[n]=evaluate(cache,P,range(16)); show(n,out[n]); print('  J',{k:round(v,4) for k,v in J(out[n]).items()})
for w in [0.03,0.06,0.1,0.15,0.25]:
    r=evaluate(cache,Band,range(16),w=w); show(f'band{w}',r); print('  J',{k:round(v,4) for k,v in J(r).items()})
