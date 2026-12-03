import sys; sys.path.insert(0,'/work/scratch')
from mech import *
def damp_variant(gam,where):
    def f(q,p,e,L=18):
        p=p-0.5*e*gradU(q)
        for l in range(L):
            q=q+e*p@G
            if l<L-1:
                p=p-e*gradU(q)
                if where=='mid': p=p*np.exp(-gam*e)
        p=p-0.5*e*gradU(q)
        if where=='end': p=p*np.exp(-gam*e*L)
        return q,p
    return f
def scale_variant(s):
    def f(q,p,e,L=18):
        p=p-0.5*e*s*gradU(q)
        for l in range(L):
            q=q+e*p@G
            if l<L-1: p=p-e*s*gradU(q)
        return q,p-0.5*e*s*gradU(q)
    return f
