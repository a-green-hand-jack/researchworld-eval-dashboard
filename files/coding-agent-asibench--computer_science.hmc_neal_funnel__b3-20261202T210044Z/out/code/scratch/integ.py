import sys; sys.path.insert(0,'/work/scratch')
from lib import *
def drift(q,p,c): return q+c*p@G
def kick(q,p,c): return p-c*gradU(q)
def run(seq,q,p,e,L):
    # seq: list of ('k'|'d', coef) executed per step
    for _ in range(L):
        for t,c in seq:
            if t=='k': p=kick(q,p,c*e)
            else: q=drift(q,p,c*e)
    return q,p
def pal(coefs):
    # coefs alternating starting with kick: k0 d0 k1 d1 ... symmetric given
    return [('k' if i%2==0 else 'd',c) for i,c in enumerate(coefs)]
