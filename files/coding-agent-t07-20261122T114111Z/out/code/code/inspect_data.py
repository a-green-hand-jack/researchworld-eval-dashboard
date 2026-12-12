import joblib, sys, numpy as np, glob, os
d=sys.argv[1]
for f in sorted(glob.glob(d+'/*.jbl')):
    o=joblib.load(f)
    n=os.path.basename(f)
    if hasattr(o,'shape'): print(n,type(o).__name__,o.shape,o.dtype, np.unique(o)[:6] if o.size<5e8 else '')
    elif isinstance(o,dict): print(n,'dict',list(o.keys())[:5], len(o))
    else: print(n,type(o).__name__,len(o), str(o[:3])[:150])
