"""Known-whitening fixed-t mechanism check (not an input to deployable fitting)."""
import numpy as np

from design import F, b_c, legendre
from methods import Z95, fold_est, views


def target_rows(cell):
    b,C = b_c(cell.q,cell.beta,cell.delta)
    C += (cell.theta-.5)*np.eye(len(b))
    n,N = cell.n,cell.N
    rho = N/(n+N)
    ell = n*(F-1)//F
    E = (b[1:]**2).sum()
    J = (C[0,1:]**2).sum()
    K = (C[1:,1:]**2).sum()
    t_star = np.clip((ell*E-rho*J)/((ell-1)*E+cell.q/4+rho*K),0,1)
    for method,t in (('t0',0.), ('t1',1.), ('tstar',float(t_star))):
        mult = np.r_[1., np.full(cell.q,t)]
        signal = (b**2 * (2*mult-mult**2)).sum()
        v_fixed = (cell.theta*(1-cell.theta)-rho*signal)/n
        identical = rho**2*(1/(n*ell)+1/(N*ell))*((.25-b**2)*mult**2).sum()
        coupling = rho**2/(n*ell)*(C**2*mult[:, None]*mult[None,:]).sum()
        yield dict(id=cell.id,method=method,t=t,ell=ell,v_fixed=v_fixed,exact_diag=v_fixed+identical,
                   exact_learning=identical+coupling,exact_coupling=coupling,exact_var=v_fixed+identical+coupling)


def controlled(cell, y, sl, su):
    n,N = sl.shape[1],su.shape[1]
    rho = N/(n+N)
    ell = n*(F-1)//F
    L, U = [legendre(2*s-1,cell.q) for s in (sl,su)]
    T = L*(y-.5)[...,None]
    b,_ = b_c(cell.q,cell.beta,cell.delta)
    yk,Lk,Uk,Tk = map(views,(y,L,U,T))
    Tsum = T.sum(1)
    out = {}
    for row in target_rows(cell):
        t = row['t']
        mult = np.r_[1.,np.full(cell.q,t)]
        point, diag, wdiag = np.zeros((3, len(y)))
        exact = y.mean(1)+rho*((U.mean(1)-L.mean(1))@(mult*b))
        for vy,vl,vu,vt in zip(yk,Lk,Uk,Tk):
            coeff = rho*(Tsum-vt.sum(1))/ell*mult
            gL = (vl@coeff[...,None])[...,0]
            gU = (vu@coeff[...,None])[...,0]
            qp, qd = fold_est(vy,gL,gU)
            point += qp
            diag += qd
            e = coeff-rho*b*mult
            wdiag += ((vl@e[...,None])[...,0].var(1,ddof=1)/vl.shape[1]
                      +(vu@e[...,None])[...,0].var(1,ddof=1)/vu.shape[1])
        point /= F
        diag /= F**2
        wdiag /= F**2
        lm = L*np.sqrt(mult)
        Zmean = (lm.transpose(0,2,1)@(lm*(y-.5)[...,None]))/n
        mean2 = (Zmean*Zmean).sum((1,2))
        sample = (.25*((lm**2).sum(2)**2).sum(1)-n*mean2)/(n-1)
        signed_inc = rho**2/(n*ell)*(mean2-sample/n)
        adjusted = diag+np.maximum(0,signed_inc)
        hd,ha = [Z95*np.sqrt(v) for v in (diag,adjusted)]
        out[row['method']] = dict(estimate=point, fixed_estimate=exact, se2=diag,
                                  learning_diag_se2=wdiag, coupling_increment=signed_inc,
                                  adjusted_se2=adjusted, lower=point-hd,upper=point+hd,
                                  adjusted_lower=point-ha,adjusted_upper=point+ha)
    return out
