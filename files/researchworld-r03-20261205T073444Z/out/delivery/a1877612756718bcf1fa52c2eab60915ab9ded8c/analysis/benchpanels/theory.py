"""Labeled numerical checks for population affine risk and the fixed-target Schur step."""
import argparse
import json
from pathlib import Path

import numpy as np

from .model import affine_weights, residual, state_risk, scores_for_objectives
from .splits import rng_for


def checks():
    rng = rng_for('synthetic-checks')
    moments = np.asarray([[[1,.54,.90],[.54,1,.60],[.90,.60,1]],
                          [[1,.48,.80],[.48,1,.60],[.80,.60,1]],
                          [[1,-.18,-.30],[-.18,1,.60],[-.30,.60,1]]])
    mixture = np.array([.85,.10,.05])
    C = np.einsum('g,gij->ij',mixture,moments)
    T=(2,)
    panels=[]
    for S in [(0,),(1,)]:
        B=residual(C,S,T)
        risk=state_risk(B,moments)
        pooled=float(state_risk(B,C))
        assert np.isclose(pooled, mixture@risk)
        assert pooled<=max(risk)
        delta=np.array([[.1,-.03,.01],[-.03,.04,-.02],[.01,-.02,.06]])
        tested=float(state_risk(B, C+delta))
        upper=float(max(risk)+np.linalg.norm(delta,2)*np.linalg.norm(B,'fro')**2/len(T))
        assert tested <= upper
        score=np.array(scores_for_objectives([pooled,*risk]))
        checks_group=[]
        for g,M in enumerate(moments):
            # Bounded, non-Gaussian distribution with a nonzero group mean and exact E[XX']=M.
            m=np.array([.07,-.06,.15])*(g+1)
            L=np.linalg.cholesky(M-np.outer(m,m))
            signs=2*rng.integers(0,2,(200_000,3))-1
            x=signs@L.T + m
            sq=((x[:,T] - x[:,S]@affine_weights(C,S,T).T)**2).mean(axis=1)
            empirical=float(sq.mean())
            expected=float(risk[g])
            empirical_moment=x.T@x/len(x)
            empirical_trace=float(state_risk(B,empirical_moment))
            se=float(np.std(sq,ddof=1)/np.sqrt(len(sq)))
            assert abs(empirical_trace-empirical)<1e-10
            assert abs(empirical-expected)<6*se
            checks_group.append(dict(g=g,n_draws=len(x),empirical_mse=empirical,trace_from_draws=empirical_trace,
                                     population_mse=expected,monte_carlo_se=se))
        panels.append(dict(panel=list(S),metrics=score.tolist(),mixture_mse=pooled,
                           perturbation_test_mse=tested,perturbation_bound=upper,checks=checks_group))
    assert panels[0]['metrics'][0] < panels[1]['metrics'][0]
    assert panels[1]['metrics'][2] < panels[0]['metrics'][2]
    sc=[]
    for C in [C, np.array([[1,1,0],[1,2,1],[0,1,2]],dtype=float)]:
        for S,j in [((),0),((),1),((1,),0),((0,),1)]:
            A=list(S)
            B=residual(C,S,T)
            reduced=float(state_risk(B,C)-state_risk(residual(C,S+(j,),T),C))
            w=affine_weights(C,S,T)
            a=(C[np.ix_(T,(j,))]-w@C[np.ix_(A,(j,))]).ravel()
            v=(C[j,j]-affine_weights(C,S,(j,))@C[np.ix_(A,(j,))].ravel()).item()
            schur=float((a@a)/(len(T)*v))
            assert np.isclose(reduced,schur,atol=1e-12)
            sc.append(dict(probes=A,new_probe=j,trace_reduction=reduced,schur_reduction=schur))
    assert sc[4]['trace_reduction']==0 and sc[6]['trace_reduction']>0
    return dict(data='constructed non-Gaussian sign draws, not leaderboard results',
                panels=panels,schur=sc,success=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(checks(),indent=2,sort_keys=True)+'\n')
