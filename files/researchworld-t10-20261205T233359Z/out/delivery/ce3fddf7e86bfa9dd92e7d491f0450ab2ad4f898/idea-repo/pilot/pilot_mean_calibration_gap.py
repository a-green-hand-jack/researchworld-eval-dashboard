import numpy as np, sys
from sklearn.isotonic import IsotonicRegression
for n in ['galaxies','forest','alphafold','gene_expression','ballots','census_income','census_healthcare','census_education','plankton']:
    try:
        import ppi_py.datasets as d
        D=d.load_dataset('/tmp/pilot/data/',n)
    except Exception as e: print(n,'ERR',repr(e)[:100]); continue
    Y=np.asarray(D['Y'],float); f=np.asarray(D['Yhat'],float)
    if Y.ndim>1: Y=Y.ravel(); f=f.ravel()
    r2=np.corrcoef(Y,f)[0,1]**2
    # cross-fitted isotonic eta^2 (2-fold)
    rng=np.random.default_rng(0); idx=rng.permutation(len(Y)); a,b=idx[:len(Y)//2],idx[len(Y)//2:]
    m=np.empty(len(Y))
    for tr,te in [(a,b),(b,a)]:
        ir=IsotonicRegression(out_of_bounds='clip').fit(f[tr],Y[tr]); m[te]=ir.predict(f[te])
    eta2=1-np.var(Y-m)/np.var(Y)
    print(f"{n:20s} N={len(Y):7d} nuniq_f={len(np.unique(f)):6d} r2={r2:.4f} eta2_iso={eta2:.4f} width_ratio={np.sqrt((1-eta2)/(1-r2)):.4f} meanY={Y.mean():.3f} meanf={f.mean():.3f}")
