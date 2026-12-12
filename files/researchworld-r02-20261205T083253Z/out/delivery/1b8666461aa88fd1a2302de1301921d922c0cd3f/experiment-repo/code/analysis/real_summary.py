"""Three-way outcome per slice for real-data runs, item bootstrap over split-averaged coverage indicators.
usage: python code/analysis/real_summary.py PREFIX [...]  -> results/real_summary_<name>.csv
gap_s = mean_{i in s} chat_i - mean_i chat_i (slices from yhat only); CI by bootstrap over items (B=2000).
Outcome (margin 0.02): 'above' if the CI of |gap| lies above the margin with a consistent sign; 'below' (equivalence) if the 95% CI is inside +-margin;
otherwise 'inconclusive'. MDG = 2.8 * bootstrap SE (80% power, two-sided 5%).  Worst-slice G is reported net of its permutation null."""
import sys, json, os
import numpy as np, pandas as pd
MARGIN = 0.02
def gaps(chat, lab, K):
    ns = np.bincount(lab, minlength=K); m = np.bincount(lab, weights=chat, minlength=K) / np.maximum(ns, 1); return m - chat.mean(), ns
def main(prefix):
    z = np.load(prefix + "_chat.npz"); cfg = json.load(open(prefix + "_cfg.json")); rng = np.random.default_rng(1)
    methods = [k[6:] for k in z.files if k.startswith("chat::")]; schemes = [k[5:] for k in z.files if k.startswith("lab::")]
    n = len(z["times"]); B = 2000; rows = []; grow = []
    seen = z["times"] > 0
    for me in methods:
        chat = z["chat::" + me]
        for sc in schemes:
            lab = z["lab::" + sc]; K = lab.max() + 1
            g0, ns = gaps(chat, lab, K)
            boots = np.empty((B, K)); G = np.empty(B)
            for b in range(B):
                ix = rng.integers(0, n, n); g, _ = gaps(chat[ix], lab[ix], K); boots[b] = g; G[b] = np.abs(g).max()
            Gn = np.empty(300)
            for b in range(300):
                g, _ = gaps(chat[rng.permutation(n)], lab, K); Gn[b] = np.abs(g).max()
            for s in range(K):
                lo, hi = np.quantile(boots[:, s], [0.025, 0.975]); se = boots[:, s].std()
                out = "above" if (lo > MARGIN or hi < -MARGIN) else ("below" if (lo > -MARGIN and hi < MARGIN) else "inconclusive")
                rows.append(dict(method=me, scheme=sc, slice=s, n_items=int(ns[s]), gap=g0[s], ci_lo=lo, ci_hi=hi, se=se, mdg=2.8 * se, outcome=out,
                                 cov_s=float(chat[lab == s].mean())))
            glo, ghi = np.quantile(G - Gn.mean(), [0.025, 0.975])
            grow.append(dict(method=me, scheme=sc, G=np.abs(g0).max(), null_mean=Gn.mean(), null_q95=np.quantile(Gn, 0.95), net=np.abs(g0).max() - Gn.mean(), net_lo=glo, net_hi=ghi,
                             overall_cov=float(chat.mean())))
    name = os.path.basename(prefix)
    pd.DataFrame(rows).to_csv(f"results/real_slices_{name}.csv", index=False); pd.DataFrame(grow).to_csv(f"results/real_gap_{name}.csv", index=False)
if __name__ == "__main__":
    for p in sys.argv[1:]: main(p)
