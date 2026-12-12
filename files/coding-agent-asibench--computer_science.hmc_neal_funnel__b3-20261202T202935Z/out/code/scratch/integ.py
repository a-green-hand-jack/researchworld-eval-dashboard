from common import *
def leap(q,p,h,n):  # kick-drift-kick, dq = G p
    p=p-0.5*h*gradU(q)
    for i in range(n):
        q=q+h*p@G
        g=gradU(q)
        p=p-(h if i<n-1 else 0.5*h)*g
    return q,p
def pverlet(q,p,h,n):  # drift-kick-drift
    q=q+0.5*h*p@G
    for i in range(n):
        p=p-h*gradU(q)
        q=q+(h if i<n-1 else 0.5*h)*p@G
    return q,p
