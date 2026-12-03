"""Quick asymptotic-ceiling check for the idea review (not a study result).
Usage: python3 -I headroom_check.py DATADIR   (ppi-python==0.2.3 data, already downloaded)
Population = full pool; m(S) = 2-fold cross-fitted isotonic (f only) or HistGradientBoosting (f + X / PTM indicators).
Reports sqrt(V_eff / V_PPI++unpooled), V_eff = E Var(Y|S)/n + Var m(S)/(n+N); PPI++ unpooled = VarY/n - rho*Cov(Y,f)^2/(Var f * n), rho=N/(n+N).
ddof=0 throughout. Caveat: m is estimated on the same pool (cross-fitted, 2 folds), so ratios within ~1-2% are noise-level."""
import sys, numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.ensemble import HistGradientBoostingRegressor as H
from ppi_py.datasets import load_dataset
D=sys.argv[1]; rng=np.random.default_rng(0)
def ratio(Y,F,m,n,r):
    N=n*r; M=n+N; rho=N/M
    veff=np.mean((Y-m)**2)/n+np.var(m)/M
    cy=np.cov(Y,F,ddof=0)[0,1]; vunp=Y.var()/n-rho*cy**2/(F.var()*n)
    return np.sqrt(veff/vunp)
def crossfit(S,Y,fit):
    h=np.array_split(rng.permutation(len(Y)),2); m=np.zeros_like(Y)
    for a,b in [(0,1),(1,0)]: m[h[b]]=fit(S[h[a]],Y[h[a]],S[h[b]])
    return m
iso=lambda S,y,T: IsotonicRegression(out_of_bounds='clip').fit(S,y).predict(T)
gbm=lambda S,y,T: H(max_iter=200).fit(S,y).predict(T)
for nm in ['galaxies','forest','alphafold','gene_expression','census_healthcare','census_income','census_education']:
    d=load_dataset(D,nm); Y=d['Y'].astype(float); F=d['Yhat'].astype(float)
    res={'f-only isotonic':crossfit(F,Y,iso)}
    if 'X' in d: res['f+X gbm']=crossfit(np.c_[F,d['X']],Y,gbm)
    if nm=='alphafold': res['f+PTM gbm']=crossfit(np.c_[F,d['phosphorylated'],d['ubiquitinated'],d['acetylated']],Y,gbm)
    for k,m in res.items():
        print(nm,k,' '.join('n%d,N/n=%d: %.3f'%(n,r,ratio(Y,F,m,n,r)) for n,r in [(100,1),(500,10),(500,100)]))
