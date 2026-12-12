"""Validation of the importance-sampling region volumes (C2), replacing the hit-and-run check planned in the Brief.
(a) D=3 cells: deterministic midpoint-rule volume on a 3000x3000 lattice of the simplex versus the production estimator (N=50,000), all five scores, all three measures.
(b) D=5/10 cells: production estimator (N=50,000) versus (i) naive Monte Carlo from the measure itself for Lebesgue (Dirichlet(1)) and Fisher-Rao (Dirichlet(1/2)), N = 4,000,000,
    and (ii) the production estimator at N = 1,000,000 with another seed for the Aitchison measure (whose total mass is infinite: no naive sampler).
Output: results/volume_validation.csv (one row per cell x point x score x measure: reference volume, production volume, ratio, effective sample sizes).
usage: python code/experiments/validate_volume.py [cell ...]"""
import sys, os, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from cpc.configs import grid
from cpc.gen import Population, draw_replicate
from cpc.methods import default_methods
from cpc.volume import region_sizes, grid_volume_D3
from cpc.simplex import sample_dirichlet
from scipy.special import gammaln

def naive(m, yh, q, measure, D, rng, N=4_000_000, chunk=500_000):
    """measure 'leb': volume = P_uniform(region) (total mass 1); 'fr': P_Dir(1/2)(region); constants as in cpc.volume"""
    a = np.full(D, 1.0 if measure == "leb" else 0.5); hit = 0
    for _ in range(N // chunk):
        Y = np.clip(sample_dirichlet(rng, np.repeat(a[None], chunk, 0)), 1e-14, None); Y /= Y.sum(-1, keepdims=True)
        hit += int((m.score(Y, yh[None]) <= q).sum())
    p = hit / N
    # production 'leb' weight is Gamma(D) times the uniform density 1/Gamma(D)... i.e. total mass 1 for leb; fr normalised to total mass 1 -> both are probabilities
    return p, hit
if __name__ == "__main__":
    cells = sys.argv[1:] or ["D3", "base", "s0.5", "kappa10", "D10"]
    rows = []
    for c in cells:
        cfg = grid()[c]; pop = Population(cfg); d, f = draw_replicate(pop, 0); Xf, Yf, Yhf = d["fit"]; Xc, Yc, Yhc = d["cal"]; Xt, Yt, Yht = d["test"]
        ms = [m for m in default_methods(1e-3) if m.name in ("split-L2", "split-TV", "split-Hel", "split-KL", "split-Ait")]
        for m in ms: m.fit(Yhf, Yf); m.calibrate(Yhc, Yc, cfg.alpha)
        order = np.argsort(Yht.min(1)); pts = order[np.linspace(0, len(order) - 1, 5).astype(int)]
        for pi, i in enumerate(pts):
            yh = Yht[i]; t0 = time.time()
            prod = region_sizes(ms, yh, np.random.default_rng(1000 + pi), N=50000, mu_true=pop.mu(Xt[i:i + 1])[0])
            if cfg.D == 3: ref = None
            else: ref = region_sizes(ms, yh, np.random.default_rng(2000 + pi), N=1_000_000, mu_true=pop.mu(Xt[i:i + 1])[0])
            for m in ms:
                q = m.thr(yh[None])[0]
                for me in ("leb", "fr", "ait"):
                    if cfg.D == 3:
                        v = grid_volume_D3(m._f if m.sname != "Ait" else (lambda Y, Yh: m.score(Y, Yh)), yh, q, me, n=3000); how = "grid3000"; ess_ref = np.nan
                    elif me in ("leb", "fr"):
                        v, hit = naive(m, yh, q, me, cfg.D, np.random.default_rng(3000 + pi)); how = "naive_MC_4e6"; ess_ref = hit
                    else:
                        v = ref[m.name]["vol_ait"]; how = "IS_1e6_other_seed"; ess_ref = ref[m.name]["ess_ait"]
                    rows.append(dict(cell=c, D=cfg.D, point=int(i), min_yhat=float(yh.min()), score=m.sname, measure=me, reference=how, vol_reference=v, vol_production=prod[m.name]["vol_" + me],
                                     ratio_production_over_reference=prod[m.name]["vol_" + me] / v if v > 0 else np.nan, ess_production=prod[m.name]["ess_" + me], ess_or_hits_reference=ess_ref))
            print(c, pi, round(time.time() - t0, 1), flush=True)
    out = "results/volume_validation.csv"; df = pd.DataFrame(rows)
    if os.path.exists(out) and sys.argv[1:]: df = pd.concat([pd.read_csv(out)[lambda x: ~x.cell.isin(cells)], df])
    df.to_csv(out, index=False)
