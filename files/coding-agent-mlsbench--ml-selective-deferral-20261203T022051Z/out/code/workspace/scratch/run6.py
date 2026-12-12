import pickle,numpy as np
from pol import *; from custom_selective import TARGET_COVERAGE_DEFAULT
src=open("final_body.py").read().replace("            if best is None or obj","            print(width, round(float(risk.mean()),4), round(float(g_risk.max(axis=0).mean()),4), round(float((g_def.max(axis=0)-g_def.min(axis=0)).mean()),4))\n            if best is None or obj")
exec(src)
cache=pickle.load(open('cache.pkl','rb'))
c=cache[('adult',0)]
SelectivePolicy(random_state=0).fit(c['cp'],c['cy'],c['cg'])
print(np.bincount(c['cg']))
