import lm as LMOD
from lm import *
import analysis as A
idx_a=np.arange(0,72,2);idx_b=np.arange(1,72,2)
def mk(idx):
    def resid_i(x,fn=gen7):
        r=[]
        for s in range(4):
            q,p=fn(q0[idx],p0[idx],L[s],18,x)
            r+= [(q-Qs[s][idx]).ravel(),(p-Ps[s][idx]).ravel()]
        return np.concatenate(r)
    return resid_i
res={}
for nm,idx in [('A',idx_a),('B',idx_b)]:
    LMOD.resid=mk(idx)
    x,e=LMOD.lm([0,0.5,-0.00269,1.00538,0.64762,0.06902],gen7,it=25);res[nm]=x
    print(nm,np.round(x,5),e,flush=True)
LMOD.resid=mk(np.arange(72));
for nm,idx in [('A',idx_b),('B',idx_a)]:
    pass
# cross-validation
for fit,test in [('A',idx_b),('B',idx_a)]:
    LMOD.resid=mk(test);r=LMOD.resid(res[fit]);print('fit',fit,'test rms',np.sqrt(np.mean(r**2)))
np.save('scratch/xA.npy',res['A']);np.save('scratch/xB.npy',res['B'])
