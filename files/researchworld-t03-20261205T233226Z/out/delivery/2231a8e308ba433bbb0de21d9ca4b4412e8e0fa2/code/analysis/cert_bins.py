"""Reliability-diagram bins of the certificate scorers (experiment-repo#2 item 3). usage: cert_bins.py -> results/cert_reliability_bins.csv
Input: $WORK/cert/predictions.parquet (held-out probabilities per run; written by certificate.py merge).
One row per (estimator, scheme, heldout, range, scorer, bin): runs are the unit (population instance, repeat, budget with >=2 pairs).
range = pooled_all (every budget) or pooled_restricted_base_0.1_0.9 (budgets whose held-out base rate of 'reliable' is in [0.1, 0.9], as in cert_auc_ece.csv).
heldout = the held-out dataset (LODO, within_dataset_2fold) or the held-out model class (LOMO).
Bins: 10 equal-width bins of the predicted probability; n, mean predicted, mean observed (y = this single run's top-1 equals the exact top-1) and a Wilson 95% interval of the observed share."""
import os
import numpy as np, pandas as pd

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
OUT = os.path.join(os.path.dirname(__file__), "..", "results")
NB = 10


def wilson(k, n, z=1.96):
    p = k / n; den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return c - h, c + h


def main():
    P = pd.read_parquet(f"{WORK}/cert/predictions.parquet")
    scorers = [c for c in P.columns if c not in ("dataset", "model", "instance", "repeat", "b_idx", "y", "estimator", "scheme")]
    rows = []
    for (e, scheme), g in P.groupby(["estimator", "scheme"]):
        key = "model" if scheme == "LOMO" else "dataset"
        for held, h in g.groupby(key):
            br = h.groupby("b_idx").y.mean()
            keep = br[(br >= 0.1) & (br <= 0.9)].index.values
            for rng_name, sub in (("pooled_all", h), ("pooled_restricted_base_0.1_0.9", h[h.b_idx.isin(keep)])):
                if len(sub) == 0:
                    continue
                for sc in scorers:
                    p = sub[sc].values; y = sub.y.values
                    b = np.minimum((p * NB).astype(int), NB - 1)
                    for k in range(NB):
                        m = b == k
                        if not m.any():
                            continue
                        n = int(m.sum()); s = float(y[m].sum()); lo, hi = wilson(s, n)
                        rows.append(dict(estimator=e, scheme=scheme, heldout=held, range=rng_name, scorer=sc, bin=k, bin_lo=k / NB, bin_hi=(k + 1) / NB,
                                         n_runs=n, mean_pred=float(p[m].mean()), mean_obs=s / n, obs_lo=lo, obs_hi=hi))
    pd.DataFrame(rows).to_csv(f"{OUT}/cert_reliability_bins.csv", index=False)
    print(len(rows), "rows")


if __name__ == "__main__":
    main()
