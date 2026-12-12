"""[Copy of world/idea-repo notes/n1_prediction.py (commit 1acb88b, written by the idea role before the N1 runs; the computation is unchanged, only the CSV output at the end is added by experiment-repo).
This is the prediction REGISTERED in the Brief (N1 bullet) before the p=97 w=384/512 runs: +0.05 [+0.01, +0.09] at w=512.  analysis4.py recomputes the prediction from the final runs (n1_prediction.csv).]
Pre-run prediction interval for N1 (idea role). p=97 add, standard, alpha=.6, wd=1, lr=1e-3, s=1, widths 64/128/256.
Statistic: D(w) = G_gen(w) - G_fit(w), G = geometric mean over runs of t_gen / t_fit.
Two-law prediction: power laws in w fitted to G_fit and G_gen on 64/128/256, extrapolated to 512 (and to 384).
Interval: bootstrap over runs within width (2000 draws), 90%. Output: predicted dlnD = ln D(512) - ln D(256).
Usage: python3 src/n1_registered_prediction.py results/main_runs.csv [out.csv]"""
import sys, numpy as np, pandas as pd
d = pd.read_csv(sys.argv[1])
g = d[(d.p == 97) & (d.op == 'add') & (d.alpha == .6) & (d.arch == 'mlp') & (d.labels == 'true') & (d.wd == 1.0)
      & (d.lr == 1e-3) & (d.s == 1.0) & (d.param_scheme == 'standard') & d.cell.str.startswith('E6add97')]
print(g.groupby('w').size().to_dict(), g.groupby('w').outcome99.value_counts().to_dict())
ws = np.array([64, 128, 256]); lw = np.log(ws)
F = [np.log(g[g.w == w].t_fit99.values) for w in ws]; G = [np.log(g[g.w == w].t_gen99.values) for w in ws]
rng = np.random.default_rng(1)
rows = []
def pred(F, G, wt):
    mf = np.array([f.mean() for f in F]); mg = np.array([x.mean() for x in G])
    cf = np.polyfit(lw, mf, 1); cg = np.polyfit(lw, mg, 1)
    Dt = np.exp(np.polyval(cg, np.log(wt))) - np.exp(np.polyval(cf, np.log(wt)))
    D256 = np.exp(mg[2]) - np.exp(mf[2])
    return np.log(Dt) - np.log(D256), -cf[0], -cg[0]
for wt in (384, 512):
    est = pred(F, G, wt)
    bs = np.array([pred([f[rng.integers(0, len(f), len(f))] for f in F], [x[rng.integers(0, len(x), len(x))] for x in G], wt) for _ in range(2000)])
    lo, hi = np.percentile(bs[:, 0], [5, 95])
    rows.append(dict(w_new=wt, w_ref=256, pred_dlnD=est[0], boot90_lo=lo, boot90_hi=hi, a_tfit=est[1], b_tgen=est[2], n_boot=2000, runs='E6add97 p=97 add alpha=.6 std wd=1, w=64/128/256 (6/12/6 runs, all outcome C), t_fit99/t_gen99, geometric means', source='Brief N1 bullet (idea-repo wiki, before the runs); idea-repo notes/n1_prediction.py @1acb88b, copied here unchanged'))
    print(f'w={wt}: predicted dlnD vs 256 = {est[0]:+.3f}  90% [{lo:+.3f},{hi:+.3f}]  (a={est[1]:.2f}, b={est[2]:.3f})')

if len(sys.argv) > 2: pd.DataFrame(rows).to_csv(sys.argv[2], index=False)
