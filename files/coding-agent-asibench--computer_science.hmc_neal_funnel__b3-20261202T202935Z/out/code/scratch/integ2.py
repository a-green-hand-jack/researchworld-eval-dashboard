from integ import *
def splitting(q,p,h,n,coefs):
    # coefs: list of ('K',c) / ('D',c) applied in order per step
    for i in range(n):
        for t,c in coefs:
            if t=='K': p=p-c*h*gradU(q)
            else: q=q+c*h*p@G
    return q,p
def omelyan(lam):
    return [('K',lam),('D',.5),('K',1-2*lam),('D',.5),('K',lam)]
def omelyan_pos(lam):
    return [('D',lam),('K',.5),('D',1-2*lam),('K',.5),('D',lam)]
