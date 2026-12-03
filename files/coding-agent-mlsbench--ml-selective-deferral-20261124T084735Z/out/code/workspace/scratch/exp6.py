from harness import *
from exp4 import P
for mn in [10,20,50,100,200]:
  for dl in [0.1,0.2]:
    P.minn=mn;P.delta=dl; r=evaluate(P,datasets=('adult',))
    print(mn,dl,'/'.join(f"{v:.3f}" for v in r['adult'].mean(0)))
