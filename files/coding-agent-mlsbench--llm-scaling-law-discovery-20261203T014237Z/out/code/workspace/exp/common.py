import json,numpy as np
from scipy.optimize import least_squares
def load(n):
    r=[json.loads(l) for l in open(f'/workspace/scaling-law-lab/observed_trials/sld_{n}_train.jsonl')]
    keys=[k for k in r[0] if k!='group']
    a=np.array([[x[k] for k in keys] for x in r],float)
    return a[:,:-1],a[:,-1],keys
def r2(y,p): return 1-np.sum((y-p)**2)/np.sum((y-y.mean())**2)
