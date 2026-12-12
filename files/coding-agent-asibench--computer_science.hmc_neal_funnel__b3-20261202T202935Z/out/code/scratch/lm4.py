from lm import *
x4=[-0.00268917,0.49999536,0.64761835,0.06901804]
x7=[0.14723,0.35277,-0.00675,1.0135,0.25708,0.06666]
g=np.linalg.norm(grad_potential(q0),axis=1);o=np.argsort(g)
for nm,fn,x in [('4',lambda q,p,h,n,x:fg_map(q,p,h,n,x),x4),('7',gen7,x7)]:
    for s in [0,3]:
        q,p=fn(q0,p0,L[s],18,x)
        e=np.sqrt(((q-Qs[s])**2).mean(1)+((p-Ps[s])**2).mean(1))
        print(nm,s,'by |g| quartile',[round(e[o[i*18:(i+1)*18]].mean()*1e5,2) for i in range(4)],'worst probes',np.round(e[o[-4:]]*1e5,1),np.round(g[o[-4:]],0))
