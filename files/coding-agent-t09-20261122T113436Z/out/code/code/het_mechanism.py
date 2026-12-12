"""Mechanism check for the design-dependent bias of `frac` under effect heterogeneity (Stanford3, linear exposure, r=1).
Noise-free projection bias B(z) = c'(X'X)^{-1}X'mu(z) - tau of `frac` and `hop2`, mean over 40 treatment draws, for each nuisance component switched on alone.
Writes results/het_mechanism.json (absolute bias; tau = 2)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, scipy.sparse as sp
from gate import dgp, estimators as E, runner
m = json.load(open('/work/results/raw/real_stanford_s0.meta.json')); base = m['spec']
variants = {'None': dict(icc=0, het=0, adeg=0), 'IccOnly': dict(icc=.3, het=0, adeg=0), 'HetOnly': dict(icc=0, het=.3, adeg=0),
            'AdegOnly': dict(icc=0, het=0, adeg=.3), 'All': dict(icc=.3, het=.3, adeg=.3)}
out = {}
for nm, v in variants.items():
    spec = dict(base); spec.update(v); w = dgp.World(spec); F = E.Features(w); n = w.n
    tau = w.tau('lin_frac', 1.0, 0)
    for dn, d in {'Bern': dict(kind='bernoulli', p=.5), 'Cl': dict(kind='cluster', p=.5)}.items():
        cid, K, _, _, _ = runner.design_info(w, d); B = {"": [], "Hop": []}
        for k in range(40):
            rng = np.random.default_rng([11, k]); z = runner.draw_z(d, cid, K, rng)
            g, c, g2 = F.expo(z); Y = w.mu(z, 'lin_frac', 1.0, 0)[:, None]
            for tag, mdl in (("", "frac"), ("Hop", "hop2")):
                X = F.X(mdl, z, g, c, g2)
                est, *_ = E.ols_all(X, Y, F.models[mdl], sp.identity(n, format='csr')); B[tag].append(est[0] - tau)
        for tag in B:
            b_ = B[tag]; out[f"Mech{tag}{nm}{dn}"] = float(np.mean(b_)); out[f"Mech{tag}{nm}{dn}Se"] = float(np.std(b_) / np.sqrt(len(b_)))
            print(nm, dn, tag or "frac", f"{np.mean(b_):+.3f} (se {np.std(b_)/np.sqrt(len(b_)):.3f})", flush=True)
json.dump(out, open('/work/results/het_mechanism.json', 'w'), indent=1)
