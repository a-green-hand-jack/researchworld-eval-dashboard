from e22 import *
def gen7(q,p,h,n,b1,b2,a1,a2,k1,k2):
    def K(q,p,a,k):
        g,hg=fg(q);return p-a*h*(g+k*h*h*hg)
    for i in range(n):
        q=q+b1*h*p@G;p=K(q,p,a1,k1);q=q+b2*h*p@G;p=K(q,p,a2,k2);q=q+b2*h*p@G;p=K(q,p,a1,k1);q=q+b1*h*p@G
    return q,p
def obj7(x,ss=(0,1,2,3)):
    t=0
    for s in ss:
        q,p=gen7(q0,p0,L[s],18,*x)
        t+=((q-b['proposal_states'][c,s][:32])**2).mean()+((p-b['proposal_momenta'][c,s][:32])**2).mean()
    return np.sqrt(t/len(ss))
if __name__=='__main__':
  rng=np.random.default_rng(1)
  for st in [(0.25,0.25,0.5,0.0,0.0,0.0),(0.25,0.25,0.5,0.0,0.065,0.0),(0.1,0.4,0.1666,0.6667,0.0,0.04),(0.25,0.25,0.25,0.5,0.03,0.03)]:
    x,f=nm(obj7,st,it=500,sc=0.05);print(st,x.round(5),f,[round(obj7(x,(s,)),6) for s in range(4)])
