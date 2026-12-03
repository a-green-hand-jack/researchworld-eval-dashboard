import numpy as np
def nelder_mead(f,x0,step=0.05,iters=200,tol=1e-12):
    n=len(x0); P=[np.array(x0,float)]
    for i in range(n):
        x=np.array(x0,float); x[i]+=step; P.append(x)
    F=[f(x) for x in P]
    for _ in range(iters):
        o=np.argsort(F); P=[P[i] for i in o]; F=[F[i] for i in o]
        if abs(F[-1]-F[0])<tol: break
        c=np.mean(P[:-1],0); xr=c+(c-P[-1]); fr=f(xr)
        if fr<F[0]:
            xe=c+2*(c-P[-1]); fe=f(xe)
            if fe<fr: P[-1],F[-1]=xe,fe
            else: P[-1],F[-1]=xr,fr
        elif fr<F[-2]: P[-1],F[-1]=xr,fr
        else:
            xc=c+0.5*(P[-1]-c); fc=f(xc)
            if fc<F[-1]: P[-1],F[-1]=xc,fc
            else:
                for i in range(1,n+1): P[i]=P[0]+0.5*(P[i]-P[0]); F[i]=f(P[i])
    i=int(np.argmin(F)); return P[i],F[i]
