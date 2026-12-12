"""G4: all methods on the actual ballots data (1027 labeled, 78,150 unlabeled predictions). No ground truth -> widths only.
Fold seeds: 20 repetitions of the fold assignment (the only random component here); reports the mean over them."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "/work/code")
import ppilib as P
d = np.load("/work/data/ballots.npz"); Y, fL, fU = d["Y"].astype(float), d["Yhat"].astype(float), d["Yhat_unlabeled"].astype(float)
rows = []
for rep in range(20):
    rng = np.random.default_rng(np.random.SeedSequence([20261122, 4, rep]))
    out = P.run_all(Y, fL, fU, rng, m_oracle=None)
    for m, (e, se, lam) in out.items(): rows.append(dict(rep=rep, method=m, est=e, se=se, lam=lam, width=2 * P.Z * se))
df = pd.DataFrame(rows).groupby("method").agg(est=("est", "mean"), width=("width", "mean"), width_sd_over_fold_seeds=("width", "std"), lam=("lam", "mean")).reset_index()
df["ratio_vs_ppipp"] = df.width / df.loc[df.method == "ppipp", "width"].values[0]
df.to_csv("/work/results/G4_ballots.csv", index=False); print(df.round(5).to_string(index=False))
print("n =", len(Y), "N =", len(fU), "; labeled mean(Y) %.4f, unlabeled mean(f) %.4f" % (Y.mean(), fU.mean()))
