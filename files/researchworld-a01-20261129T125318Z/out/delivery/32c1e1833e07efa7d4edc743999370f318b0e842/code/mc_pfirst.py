"""E6 (HELM): how confident is first place? Monte Carlo of the optimal plans under binomial score noise.
   python code/mc_pfirst.py <K targets> <B points> <draws> <out.csv>
Plan: the depth-optimal plan under the per-task boost budget B (cap ('rel', B)). Noise model: every model's score on task j is
re-drawn as Binomial(n_ij, p_ij)/n_ij with p_ij the observed score (parametric bootstrap, n_ij = '# eval' of the HELM table);
the target's boosted score uses the same n_ij.  P(first) = share of draws in which the target is strictly first under the rule.
The plan is also widened by a uniform extra boost D (points, on the tasks the plan touches, clipped at 1) to find the smallest D
(grid) with P(first) >= 0.9; 'extra' = added total boost relative to the deterministic plan's depth."""
import sys, time
import numpy as np, pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import invest as I, datasets
from run_grid import rules_for

DEXTRA = [0, .005, .01, .02, .04, .08, .16]
RULES = ["geo", "mean", "median", "q75", "borda", "plurality", "copeland"]

def main(K, B, draws, out):
    K = int(K); B = float(B); draws = int(draws)
    df = datasets.load("helm57"); X = df.values; n, m = X.shape
    NE = pd.read_csv(datasets.D / "helm_mmlu_v1.13.0_neval.csv", index_col=0).loc[df.index, df.columns].values
    rules = {r: v for r, v in rules_for(m).items() if r in RULES}
    rng = np.random.default_rng(99); rows = []; t0 = time.time()
    for t in range(1, K + 1):
        for rname, rule in rules.items():
            if rname in I.RANK_RULES: d, y = I.depth_rank(X, t, rule, ("rel", B))
            else:
                d, inc = I.depth_score(X, t, rule, ("rel", B)); y = X[t] + inc if inc is not None else None
            if y is None or not np.isfinite(d):
                rows.append(dict(target=df.index[t], rank_mean=t + 1, rule=rname, B=B, feasible=False)); continue
            sup = y > X[t] + 1e-12; res = {}
            for D in DEXTRA:
                yy = y.copy(); yy[sup] = np.minimum(1.0, yy[sup] + D)
                Y = X.copy(); Y[t] = yy
                wins = 0
                for r in range(draws):
                    S = rng.binomial(NE.astype(int), Y) / NE
                    wins += I.oracle_first(S, t, S[t], rule)
                res[D] = wins / draws
            ok = [D for D in DEXTRA if res[D] >= 0.9]
            D90 = ok[0] if ok else np.nan
            extra = (np.minimum(1.0, y[sup] + D90) - y[sup]).sum() if ok else np.nan
            rows.append(dict(target=df.index[t], rank_mean=t + 1, rule=rname, B=B, feasible=True, depth=d, k=int(sup.sum()),
                             p_first_plan=res[0], D90=D90, extra=extra, **{f"p_D{D}": v for D, v in res.items()}))
        print("target", t, round(time.time() - t0), "s", flush=True)
        pd.DataFrame(rows).to_csv(out, index=False)

if __name__ == "__main__":
    main(*sys.argv[1:5])
