from e22 import *
def pv3(q,p,h,n,sc,k):
    q=q+0.5*h*p@G
    for i in range(n):
        g,hg=fg(q); p=p-h*(sc*g+k*h*h*hg); q=q+(h if i<n-1 else .5*h)*p@G
    return q,p
def obj3(x,ss=(0,1,2,3)):
    t=0
    for s in ss:
        q,p=pv3(q0,p0,L[s],18,*x)
        t+=((q-b['proposal_states'][c,s][:32])**2).mean()+((p-b['proposal_momenta'][c,s][:32])**2).mean()
    return np.sqrt(t/len(ss))
x,f=nm(obj3,(1.0,0.065),it=200,sc=0.02);print(x,f,[obj3(x,(s,)) for s in range(4)])
