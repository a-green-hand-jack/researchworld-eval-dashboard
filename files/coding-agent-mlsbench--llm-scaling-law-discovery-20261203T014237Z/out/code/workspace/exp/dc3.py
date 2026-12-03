from dc2 import *
import dc
Fd=dc.F
def p_s1(X,p):
    u,n,d=X.T
    E,A,a,B,b,Rd,c,e=p
    de=u*Rd*(1-np.exp(-d/(u*Rd)))
    Nc=c*(u/1e9)**e*1e9
    ne=Nc*(1-np.exp(-n/Nc))
    return E+A*(ne/1e9)**-a+B*(de/1e10)**-b
Fd['s1']=(p_s1,lambda v:np.r_[E_(v[0:7]),v[7]],np.array([0,0,-1,0,-1,2.,0,0]))
def p_s2(X,p): # smooth-min N cap via harmonic
    u,n,d=X.T
    E,A,a,B,b,Rd,c,e,h=p
    de=u*Rd*(1-np.exp(-d/(u*Rd)))
    Nc=c*(u/1e9)**e*1e9
    ne=(n**-h+Nc**-h)**(-1/h)
    return E+A*(ne/1e9)**-a+B*(de/1e10)**-b
Fd['s2']=(p_s2,lambda v:np.r_[E_(v[0:7]),v[7],E_(v[8])],np.array([0,0,-1,0,-1,2.,0,0,0.]))
# s3: s1 but free-form coupling  E + A ne^-a + B de^-b  with Nc = c*U^e as pure power of U and also D-sat uses N? 
def p_s3(X,p):
    u,n,d=X.T
    E,A,a,B,b,Rd,c,e,f=p
    Dc=u*Rd*(n/1e9)**f
    de=Dc*(1-np.exp(-d/Dc))
    Nc=c*(u/1e9)**e*1e9
    ne=Nc*(1-np.exp(-n/Nc))
    return E+A*(ne/1e9)**-a+B*(de/1e10)**-b
Fd['s3']=(p_s3,lambda v:np.r_[E_(v[0:7]),v[7],v[8]],np.array([0,0,-1,0,-1,2.,0,0,0]))
if __name__=='__main__':
    mask=(D>=1e9)&(y<4.6)
    for nm in sys.argv[1:]:
        print(nm,runm(nm,mask,loss='soft_l1',fs=0.05),flush=True)
