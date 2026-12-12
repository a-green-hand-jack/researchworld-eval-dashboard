"""Expected CI half-width of the H1/H2 estimands, from the source-only (inner) pilot only.
Per benchmark: family bootstrap of pseudo-targets (families parsed from names of the sources), half-width of the 95%
interval of (a) mean log ratio vs random (H1), (b) mean difference primary - uniform comparator (H2)."""
import sys, json, os
sys.path.insert(0, "src")
import numpy as np
from bpexp import data
n = 50
sel = json.load(open(f"results/selected_n{n}.json"))
rng = np.random.default_rng(0)
out = {}
for b, s in sel.items():
    d = json.load(open(f"results/inner/{b}_n{n}.json"))
    rows = {r["name"]: r for r in d["rows"]}
    from bpexp import configs
    nm = configs.cfg_name
    prim, uni = np.array(rows[nm(s["primary"])]["crit_t"]), np.array(rows[nm(s["uniform"])]["crit_t"])
    Y, models = data.load(b)
    S, T = data.split(Y, "extrapolation")
    S2, T2 = data.split(Y[S], "extrapolation")
    fam = np.array([data.family(models[S[i]]) for i in T2])
    uf = np.unique(fam)
    def boot(v):
        res = []
        for _ in range(2000):
            pick = rng.choice(uf, len(uf))
            idx = np.concatenate([np.where(fam == f)[0] for f in pick])
            res.append(v[idx].mean())
        return float(np.percentile(res, 97.5) - np.percentile(res, 2.5)) / 2
    out[b] = dict(n_pseudo_targets=len(T2), n_families=len(uf), H1_halfwidth=boot(prim), H2_halfwidth=boot(prim - uni),
                  H1_pilot_mean=float(prim.mean()), H2_pilot_mean=float((prim - uni).mean()))
    print(b, {k: round(v, 3) if isinstance(v, float) else v for k, v in out[b].items()})
json.dump(out, open("results/pilot_halfwidth.json", "w"), indent=1)
