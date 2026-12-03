import os
for v in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS"): os.environ[v]="1"
import sys,time,warnings; sys.path.insert(0,'/work/code'); warnings.filterwarnings('ignore')
import run_main as rm; from common import *
rm.OUT='/work/results_pilot'
# identity check: KernelExplainer with full enumeration & no L1 == exact enumeration
P=rm.load_cell('pima','xgb',0); f=CountingF(P['model']); d=P['d']; errs=[]
for i in range(5):
    x=P['X'][i]; ex=exact_enum(f,P['bg'],x); ke=run_kernel(f,P['bg'],x,2**d-2,0,False); errs.append(np.abs(ex-ke).max())
print('IDENTITY KE(full enum, no l1) vs exact_enum: max abs diff', max(errs))
ke=run_kernel(f,P['bg'],x,n_default(d),0,'num_features(10)'); print('KE default (d=8) vs exact max abs diff', np.abs(ex-ke).max())
t=time.time(); 
for i in range(8): rm.do_main(('german','xgb',0,[i],8))
print('pilot german/xgb 8 inst x R=8 wall', round(time.time()-t))
