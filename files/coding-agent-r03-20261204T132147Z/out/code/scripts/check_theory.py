"""Numerical checks of risk algebra and information boundaries (no leaderboard data)."""
import json
from pathlib import Path
import numpy as np
from model import cond, exact, fit_gaussian, greedy, predict

OUT = Path(__file__).resolve().parents[1]/'outputs'


def main():
    rng = np.random.default_rng(23930)
    n = 12
    draws = 100_000
    a = rng.normal(size=(n,4))
    c = (a@a.T)/4+np.diag(rng.uniform(.4,.8,n))
    center = rng.normal(size=n)
    y = rng.multivariate_normal(center,c,size=draws)
    t = np.array([1,3,5,10])
    pool = np.setdiff1d(np.arange(n),t)
    order = greedy(c,pool,t,'trace',5)
    rows, discrepancy = [],[]
    for k in range(6):
        s = order[:k]
        pred,var = predict(center,c,y,s)
        loss = ((pred[:,t]-y[:,t])**2).mean(axis=1)
        theory = var[0,t].mean()
        sem = loss.std(ddof=1)/np.sqrt(draws)
        rows.append({'k':k,'theory':float(theory),'MC':float(loss.mean()),'MC_se':float(sem),
                     'MC_z':float((loss.mean()-theory)/sem)})
        assert abs(rows[-1]['MC_z']) < 5
        if k<5:
            p = order[k]
            a, v = cond(c,s)
            post = c-c[:,s]@a
            gain = (post[t,p]**2).sum()/post[p,p]
            reduction = v[t].sum()-cond(c,order[:k+1])[1][t].sum()
            discrepancy.append(abs(gain-reduction))
            assert np.isclose(gain,reduction, atol=1e-12)
        y2 = y[:8].copy(); y2[:,np.setdiff1d(np.arange(n),s)] = np.nan
        p2,v2 = predict(center,c,y2,s)
        np.testing.assert_allclose(p2,pred[:8],atol=1e-12)
        np.testing.assert_allclose(v2,var[:8],atol=1e-12)
    # Positive-definite suppressor example, in order (Y,Z,W).
    sup = np.array([[2.,0.,1.],[0.,1.,1.],[1.,1.,3.]])
    gain_uncond = (cond(sup,[])[1]-cond(sup,[1])[1])[0]
    gain_cond = (cond(sup,[2])[1]-cond(sup,[2,1])[1])[0]
    assert gain_uncond == 0 and np.isclose(gain_cond,1/6)
    # With dense history, the estimated moments have a closed-form shrinkage update.
    x=y[:120]
    mu,cov,z,it,done = fit_gaussian(x)
    np.testing.assert_allclose(mu,x.mean(axis=0))
    np.testing.assert_allclose(cov,.92*np.cov(x,rowvar=False,bias=True)+.08*np.diag(z**2))
    assert it==0 and done
    # Check greedy one-step against enumeration, including held-out outcomes unchanged by access mask.
    np.testing.assert_array_equal(order[:1],exact(c,pool,t,[1])[1][0])
    y2=y[:8].copy(); y2[:,order[1]]=np.nan
    p2,var2=predict(center,c,y2,order[:2]); p1,var1=predict(center,c,y[:8],order[:1])
    np.testing.assert_allclose(p2,p1,atol=1e-12)
    np.testing.assert_allclose(var2,var1,atol=1e-12)
    out = {'seed':23930,'draws':draws,'rows':rows,'max_gain_error':max(discrepancy),
           'max_mc_rel':max(abs(q['MC']/q['theory']-1) for q in rows),
           'max_mc_z':max(abs(q['MC_z']) for q in rows),
           'suppressor_gain_unconditional':gain_uncond,'suppressor_gain_conditional':gain_cond}
    OUT.mkdir(exist_ok=True)
    (OUT/'theory.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))


if __name__=='__main__':
    main()
