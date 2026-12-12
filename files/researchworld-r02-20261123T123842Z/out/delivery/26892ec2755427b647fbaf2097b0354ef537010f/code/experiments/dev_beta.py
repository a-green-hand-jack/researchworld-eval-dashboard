"""Development of the beta-hat estimator on the two development cells only (results/dev_beta.md)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, itertools, pandas as pd
from compconf import gen, predictor, scores as S
res = {}
for fam in ("ln", "dir"):
    K = 3; pop = gen.Population(K); par = gen.tune(fam, K, 0.10, pop)
    for seed in range(30):
        rng = np.random.default_rng(10000 + seed); x, p, y = gen.draw(pop, fam, par, 4000, rng)
        pr = predictor.SoftmaxReg(3, "clr" if fam == "ln" else "ce").fit(x[:2000], y[:2000]); ph = pr.predict(x[2000:]); yd = y[2000:]
        for eps, nb, pm in itertools.product((1e-3, 1e-4), (10, 20), (1.0, 0.5, 0.3, 0.2)):
            res.setdefault((eps, nb, pm, fam), []).append(S.beta_hat(yd, ph, eps=eps, nbins=nb, pmax=pm)[0])
rows = [dict(eps=e, nb=n, pmax=pm, fam=f, mean=np.mean(v), sd=np.std(v)) for (e, n, pm, f), v in res.items()]
df = pd.DataFrame(rows).pivot_table(index=["eps", "nb", "pmax"], columns="fam", values=["mean", "sd"])
df["err"] = (abs(df[("mean", "ln")] - 1) + abs(df[("mean", "dir")] - 0.5)) / 2
print(df.round(3).sort_values("err"))
