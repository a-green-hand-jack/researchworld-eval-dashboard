import pickle; from pol import *
cache=pickle.load(open('cache.pkl','rb'))
for n,P in BASE.items(): show(n,evaluate(cache,P))
import numpy as np
for d in ['adult','compas','law_school']:
    c=cache[(d,0)]; print(d,len(c['cy']),len(c['ty']),np.bincount(c['cg']),np.bincount(c['tg']))
