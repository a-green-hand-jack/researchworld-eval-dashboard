import sys; sys.path.insert(0,'/work/code')
import numpy as np, run_grid as G, samplers as S
for st in [("plankton","noshift"),("plankton","shift"),("binpred",),("pool","forest","raw")]:
    s=S.make(st)
    for n in (30,50):
        names=G.applicable(s,n); bad=0
        for t in range(40):
            rng=np.random.default_rng(t); Y,ZL,ZU=s(rng,n,10000)
            res={}
            for m in names:
                fn=G.METHODS[m][0]
                res[m]=fn(Y,ZL,ZU,rng=np.random.default_rng(t)) if getattr(fn,'needs_rng',False) else fn(Y,ZL,ZU)
                if not np.all(np.isfinite(res[m])): bad+=1
            if st[0]!="pool":
                for m in ("sp3_t","sp5_t","sp8_t","bin10_t"):
                    assert np.allclose(res[m],res["ppipp_t"]),(st,n,t,m,res[m],res["ppipp_t"])
        print(st,n,'ok nonfinite=',bad,flush=True)
