import numpy as np, json
M=json.load(open('/work/data/target_manifest.json'))
S=json.load(open('/work/data/transition_schedule.json'))
ch=M['sampler_chart']; A=np.array(ch['matrix']); sh=np.array(ch['shift']); ws=ch['warp_strength']; ph=np.array(ch['warp_phase'])
G=np.array(M['kinetic_metric']['inverse_mass_matrix']); Mm=np.array(M['kinetic_metric']['mass_matrix'])
sv=M['sigma_v']; D=M['dimension']
def centered(q):
    u=(q-sh)@A.T
    c=u.copy(); c[...,1:]=u[...,1:]+ws*np.sin(u[...,:1]+ph); return c
def uncentered(c):
    u=c.copy(); u[...,1:]=c[...,1:]-ws*np.sin(c[...,:1]+ph); return u@np.linalg.inv(A).T+sh
def U(q):
    c=centered(q); v=c[...,0]; x=c[...,1:]
    return 0.5*(v/sv)**2+0.5*(D-1)*v+0.5*np.exp(-v)*(x**2).sum(-1)
def gradU(q):
    c=centered(q); u=(q-sh)@A.T; v=c[...,0]; x=c[...,1:]
    gc=np.empty_like(c)
    gc[...,0]=v/sv**2+0.5*(D-1)-0.5*np.exp(-v)*(x**2).sum(-1)
    gc[...,1:]=np.exp(-v)[...,None]*x
    gu=gc.copy(); gu[...,0]=gc[...,0]+ws*(gc[...,1:]*np.cos(u[...,:1]+ph)).sum(-1)
    return gu@A
def K(p): return 0.5*np.einsum('...i,ij,...j->...',p,G,p)
def H(q,p): return U(q)+K(p)
