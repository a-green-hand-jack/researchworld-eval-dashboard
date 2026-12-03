import numpy as np
exec(open("finite_sample_check.py").read().split("for seed in range(3):")[0])
for M in [67,134,268,536,1072]:
    r_=[]
    for seed in range(3):
        A,out,s2=run(M=M,seed=seed,ks=(8,48),nt=300)
        r_.append((A,out[8][0]-out[8][1],out[48][0]-out[48][1],out[48][1]))
    r_=np.array(r_).mean(0); print(M,'A %.3f lift@8 %.4f lift@48 %.4f oracle48 %.3f  lift48/s2 %.3f  r/Mj %.3f'%(r_[0],r_[1],r_[2],r_[3],r_[2]/0.16,8/(0.756*M)))
