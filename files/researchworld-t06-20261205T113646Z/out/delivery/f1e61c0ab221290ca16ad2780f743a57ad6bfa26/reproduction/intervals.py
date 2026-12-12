"""IEEE binary64 closed enclosures. No library exp or solver in a proof.

Elementwise operations round outward via nextafter. Matrix products use a
conservative operation-count roundoff bound; see NUMERICS.md for assumptions.
"""
from dataclasses import dataclass
from math import factorial
import numpy as np

U = 2.**-53
TINY = np.finfo(float).tiny

def down(x): return np.nextafter(x,-np.inf)
def up(x): return np.nextafter(x,np.inf)

@dataclass
class I:
    lo: np.ndarray
    hi: np.ndarray
    __array_priority__ = 1000

    def __getitem__(self, item): return I(self.lo[item],self.hi[item])
    @property
    def T(self): return I(self.lo.T,self.hi.T)
    def __neg__(self): return I(-self.hi,-self.lo)
    def __add__(self, other):
        o = exact(other)
        return I(down(self.lo+o.lo),up(self.hi+o.hi))
    __radd__ = __add__
    def __sub__(self, other): return self+-exact(other)
    def __rsub__(self, other): return exact(other)+-self
    def __mul__(self, other):
        o = exact(other)
        a,b,c,d = self.lo*o.lo,self.lo*o.hi,self.hi*o.lo,self.hi*o.hi
        return I(down(np.minimum(np.minimum(a,b),np.minimum(c,d))),up(np.maximum(np.maximum(a,b),np.maximum(c,d))))
    __rmul__ = __mul__
    def __matmul__(self, other):
        o = exact(other)
        a,ar = center(self); b,br = center(o)
        x = a@b
        s = upper_dot(np.abs(a),np.abs(b))
        err = up(up(up(upper_dot(np.abs(a),br)+upper_dot(ar,np.abs(b)))+upper_dot(ar,br))+dot_error(s,a.shape[-1]))
        return I(down(x-err),up(x+err))
    def __rmatmul__(self, other): return exact(other)@self
    def absmax(self): return np.maximum(np.abs(self.lo),np.abs(self.hi))
    def sum(self, axis=None):
        if axis is None:
            return exact(np.ones(self.lo.size))@I(self.lo.ravel(),self.hi.ravel())
        lo,hi = np.moveaxis(self.lo,axis,-1),np.moveaxis(self.hi,axis,-1)
        return I(lo,hi)@np.ones(lo.shape[-1])


def exact(x):
    if isinstance(x,I): return x
    a = np.asarray(x,dtype=np.float64)
    return I(a,a)


def center(x):
    a = x.lo*0.5+x.hi*0.5
    return a, np.maximum(up(a-x.lo),up(x.hi-a))


def dot_error(absolute_upper,n):
    return up(up((8*U*(n+2))*absolute_upper)+8*TINY*(n+2))


def upper_dot(a,b):
    """Upper bound dot of entrywise nonnegative arrays (IEEE binary64)."""
    n = a.shape[-1]
    val = a@b
    return up(val+dot_error(val,n))


def sigpoint(x):
    """Sigmoid enclosing each exact binary64 x, via positive exp series."""
    x = np.asarray(x,dtype=float)
    a = np.minimum(np.abs(x),64.)
    # Scale exactly by powers of two (bound underflow separately).
    scale = max(0, int(np.frexp(a.max(initial=0.))[1])+4) if a.max(initial=0.) > .0625 else 0
    z = np.ldexp(a,-scale)
    z = I(np.maximum(0,down(z)),up(z))
    c = 1./factorial(14)
    p = I(down(c),up(c))
    for j in range(13,-1,-1):
        c = 1./factorial(j)
        p = I(down(c),up(c)) + z*p
    # 2*(1/16)^15/15! < 2^-98; use a deliberately larger outward slack.
    p = I(p.lo,up(p.hi+2.**-96))
    for _ in range(scale):
        p = I(down(p.lo*p.lo),up(p.hi*p.hi))
    p = 1+p
    # sigmoid(-abs(x)) = 1/(1+exp(abs(x)))
    lo,hi = down(1/p.hi),up(1/p.lo)
    lo = np.where(x < -64.,0.,lo)
    left = np.where(x<=0,lo,down(1-hi))
    right = np.where(x<=0,hi,np.where(x>64.,1.,up(1-lo)))
    return I(np.maximum(left,0.),np.minimum(right,1.))


def sigmoid(x):
    return I(sigpoint(x.lo).lo,sigpoint(x.hi).hi)


def sigprime(x):
    near = np.where((x.lo<=0)&(x.hi>=0),0.,np.minimum(np.abs(x.lo),np.abs(x.hi)))
    far = np.maximum(np.abs(x.lo),np.abs(x.hi))
    l,h = sigpoint(-far),sigpoint(-near)
    return I(np.maximum(0.,(l*(1-l)).lo),np.minimum(.25,(h*(1-h)).hi))


def remainder(z,p,w,box):
    """Enclose range sigma(z+v)-sigma(z)-sigma'(z)*v for each component.

    The two interior stationary points in v are 0 and -2*z.
    """
    v = I(np.stack([box.lo,box.hi]),np.stack([box.lo,box.hi]))
    val = sigmoid(z+v)-p-w*v
    lo,hi = np.min(val.lo,axis=0),np.max(val.hi,axis=0)
    zero = (box.lo<=0)&(box.hi>=0)
    lo,hi = np.where(zero,np.minimum(lo,0.),lo),np.where(zero,np.maximum(hi,0.),hi)
    at = -2*z
    other = (box.lo<=at.hi)&(box.hi>=at.lo)
    if np.any(other):
        alt = 1-2*p-w*at
        lo,hi = np.where(other,np.minimum(lo,alt.lo),lo),np.where(other,np.maximum(hi,alt.hi),hi)
    return I(lo,hi)


def inv_enclosure(h,m):
    """Verified enclosure from M and the infinity-norm Neumann defect."""
    d = np.eye(len(m))-exact(m)@h
    eta = float(np.max(upper_dot(d.absmax(),np.ones(len(m)))))
    if not eta < 1:
        return None,eta
    norm = float(np.max(upper_dot(np.abs(m),np.ones(len(m)))))
    e = up(up(norm*eta)/down(1-eta))
    return I(down(m-e),up(m+e)),eta


def mat_range(a,x):
    """Matrix times independent component intervals, with interval matrix a."""
    # Choose a centered matrix. This is much tighter than multiplying both abs maxima.
    m,e = center(a)
    p,n = np.maximum(m,0),np.minimum(m,0)
    # Precomputed sign split can be used when repeatedly checking boxes.
    return rangedot(p,n,e,x)


def rangedot(p,n,e,x):
    lo = down((exact(p)@exact(x.lo)).lo+(exact(n)@exact(x.hi)).lo)
    hi = up((exact(p)@exact(x.hi)).hi+(exact(n)@exact(x.lo)).hi)
    r = upper_dot(e,x.absmax())
    return I(down(lo-r),up(hi+r))
