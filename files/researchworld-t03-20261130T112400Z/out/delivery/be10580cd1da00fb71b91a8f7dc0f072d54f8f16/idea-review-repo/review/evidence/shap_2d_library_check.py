import numpy as np, shap, warnings
warnings.filterwarnings("ignore")
rng=np.random.default_rng(0)
d=20; X=rng.normal(size=(300,d)); w=rng.normal(size=d)
f=lambda Z: np.tanh(Z@w)+0.3*Z[:,0]*Z[:,1]
bg=X[:100]; x=X[200:203]
for s in (2*d, 4*d):
    ph=[]
    for seed in range(20):
        np.random.seed(seed)
        e=shap.KernelExplainer(f,bg)
        ph.append(e.shap_values(x,nsamples=s,l1_reg=0,silent=True))
    ph=np.array(ph)  # R,N,d
    print(s,"max|phi|",np.abs(ph).max(),"sd across runs",ph.std(0).mean(),"top1 per-inst agreement",
          [np.mean([np.argmax(np.abs(ph[a,i]))==np.argmax(np.abs(ph[b,i])) for a in range(20) for b in range(a)]) for i in range(3)])
