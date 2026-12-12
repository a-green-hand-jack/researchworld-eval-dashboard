from dc import *
import dc
def runm(nm,mask,seeds=6,**kw):
    pred,unp,u00=F[nm]
    rng=np.random.default_rng(0)
    u0s=[u00+rng.normal(size=len(u00))*.5 for _ in range(seeds)]
    out=[]
    for sn,tr in splits().items():
        tr2=tr&mask
        p=fit(X[tr2],y[tr2],pred,u0s,unp,**kw)
        ps=pred(X[~tr],p)
        out.append((sn,round(r2(y[~tr],ps),4),round(np.sqrt(np.mean((y[~tr]-ps)**2)),4),round(np.mean(ps-y[~tr]),4)))
    return out
if __name__=='__main__':
    for nm in ['mu','mu0']:
      for mn,mask in [('all',D>0),('D>=1e9',D>=1e9),('D>=1e9&y<4.6',(D>=1e9)&(y<4.6)),('y<4.6',y<4.6), ('D>=2e9',D>=2e9)]:
        for loss,fs in [('soft_l1',0.05),('linear',1),('soft_l1',0.02)]:
            print(nm,mn,loss,fs,runm(nm,mask,loss=loss,fs=fs),flush=True)
