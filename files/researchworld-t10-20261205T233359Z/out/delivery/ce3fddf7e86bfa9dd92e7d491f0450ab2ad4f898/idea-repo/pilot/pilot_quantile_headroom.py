import numpy as np
import ppi_py.datasets as d
from sklearn.isotonic import IsotonicRegression
from sklearn.ensemble import HistGradientBoostingClassifier
for n in ['gene_expression','census_income','census_education']:
    D=d.load_dataset('/tmp/pilot/data/',n)
    Y=np.asarray(D['Y'],float).ravel(); f=np.asarray(D['Yhat'],float).ravel()
    for q in [0.25,0.5,0.75,0.9]:
        t=np.quantile(Y,q); Z=(Y<=t).astype(float)
        c=(f<=t).astype(float)   # PPI++ control (indicator of prediction)
        # PPI++ asymptotic with N->inf: resid var of Z after regress on c
        b=np.cov(Z,c)[0,1]/np.var(c); v_ppi=np.var(Z-b*c)
        # efficient: P(Z=1|f), crossfit with HGB classifier on f
        rng=np.random.default_rng(0); idx=rng.permutation(len(Y)); a,bb=idx[:len(Y)//2],idx[len(Y)//2:]
        m=np.empty(len(Y))
        for tr,te in [(a,bb),(bb,a)]:
            clf=HistGradientBoostingClassifier(max_iter=100).fit(f[tr,None],Z[tr]); m[te]=clf.predict_proba(f[te,None])[:,1]
        v_eff=np.var(Z-m)
        print(f"{n:18s} q={q:.2f} var_classic={np.var(Z):.4f} var_ppi++={v_ppi:.4f} var_eff={v_eff:.4f} width_ratio={np.sqrt(v_eff/v_ppi):.3f}")
