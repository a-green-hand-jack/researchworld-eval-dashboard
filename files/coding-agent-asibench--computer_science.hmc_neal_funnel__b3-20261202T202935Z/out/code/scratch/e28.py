from e26 import *
x=[-0.00268376,0.49999371,0.64722492,0.06901562]
Q=b['proposal_states'];P=b['proposal_momenta']
for s in range(4):
    h=L[s]
    q,p=gen(q0,p0,h,18,*x)
    out=[]
    for ci in [1,4,0,3]:
        dq=Q[ci,s]-q;dp=P[ci,s]-p
        def reg(y,X):
            k=(X*y).sum()/(X*X).sum();return round(k,5),round(1-((y-k*X)**2).sum()/(y**2).sum(),4)
        g=gradU(q)
        out.append((ci,'dq~Gp',reg(dq,p@G),'dq~Gp0',reg(dq,p0@G),'dp~g',reg(dp,g),'dp~g0',reg(dp,gradU(q0)),'dp~p',reg(dp,p)))
    print(s,h);[print('  ',o) for o in out]
