"""E6: 'is k enough?' - model-based vs split-conformal stopping rules (design selector Aout, factor-model imputer).

Target: per-row mean squared z-unit error on the unrun benchmarks, r_k(i) = sse/nt, should be <= tau2.
 * model-based: k_mb(fold) = min{k : pv_k/nt <= tau2}, pv = the factor model's own predictive variance (history fit only).
 * conformal  : k_cf(fold) = min{k : q_{1-alpha}(r_k over calibration rows) <= tau2}; calibration rows = test rows of the
                OTHER folds of the leave-family-out run (other families, out-of-sample for their own fits); for the temporal
                split, the leave-family-out rows that are not temporal test rows.
 * hindsight  : smallest k at which the realised mean r_k over the test rows <= tau2 (not available to an evaluator).
Evaluated per (board, split): coverage = share of test rows with r_{k_hat}(i) <= tau2 (target 1-alpha for conformal),
early-stop rate (a k <= kmax exists), mean k_hat, ratio of realised mean error to tau2.  CI: family-cluster bootstrap.
python3 src/analyze_stopping.py [--alpha 0.2] [--sel Aout --imp fa]
"""
import argparse, glob, os
import numpy as np, pandas as pd

TAU2 = [0.5, 0.4, 0.3, 0.25, 0.2, 0.15, 0.1, 0.075]


def rows_table(path, sel, imp):
    d = pd.read_parquet(path)
    d = d[(d.sel == sel) & (d.imp == imp) & (d.draw == 0)].copy()
    d["r"] = d.sse / d.nt
    d["pvm"] = d.pv / d.nt
    return d[["fold", "row", "fam", "k", "r", "pvm"]]


def stop_k(vals_by_k, ks, tau2):
    for k in ks:
        if vals_by_k[k] <= tau2:
            return k
    return None


def evaluate(test, calib, alpha, boots, rng):
    """test: rows table of test folds; calib: function(fold) -> calibration rows table. Returns dict tau2 -> per-fold records."""
    ks = sorted(test.k.unique())
    recs = []
    for f, tf in test.groupby("fold"):
        cal = calib(f, tf)
        pv = tf.groupby("k").pvm.mean()
        q = cal.groupby("k").r.quantile(1 - alpha)
        for tau2 in TAU2:
            kmb = stop_k(pv, ks, tau2)
            kcf = stop_k(q.reindex(ks), ks, tau2) if len(cal) else None
            for name, kh in (("model", kmb), ("conformal", kcf)):
                for _, row in tf.iterrows() if False else []:
                    pass
                if kh is None:
                    recs.append(dict(fold=f, tau2=tau2, rule=name, k=np.nan, n=0, hit=0.0, fam=None, err=np.nan))
                    continue
                t = tf[tf.k == kh]
                for fam, tt in t.groupby("fam"):
                    recs.append(dict(fold=f, tau2=tau2, rule=name, k=kh, n=len(tt), hit=float((tt.r <= tau2).sum()),
                                     fam=fam, err=float(tt.r.sum())))
    return pd.DataFrame(recs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--alpha", type=float, default=0.2)
    ap.add_argument("--sel", default="Aout")
    ap.add_argument("--imp", default="fa")
    ap.add_argument("--B", type=int, default=1000)
    a = ap.parse_args()
    out = []
    boards = sorted({os.path.basename(p).split("__")[0] for p in glob.glob("results/raw/*__lofo__z.records.parquet")})
    rng = np.random.default_rng(0)
    for board in boards:
        lofo = rows_table(f"results/raw/{board}__lofo__z.records.parquet", a.sel, a.imp)
        for split in ["lofo", "temporal"]:
            p = f"results/raw/{board}__{split}__z.records.parquet"
            if not os.path.exists(p):
                continue
            test = lofo if split == "lofo" else rows_table(p, a.sel, a.imp)
            if split == "lofo":
                calib = lambda f, tf: lofo[lofo.fold != f]
            else:
                trows = set(test.row.unique())
                calib = lambda f, tf: lofo[~lofo.row.isin(trows)]
            ks = sorted(test.k.unique())
            ev = evaluate(test, calib, a.alpha, None, rng)
            fams = np.array(sorted(test.fam.unique()))
            F = len(fams)
            fi = {f: i for i, f in enumerate(fams)}
            W = np.stack([np.bincount(rng.integers(0, F, F), minlength=F) for _ in range(a.B)]).astype(float)
            # hindsight k (needs realised means per tau)
            mean_r = test.groupby("k").r.mean()
            for tau2 in TAU2:
                kh = stop_k(mean_r, ks, tau2)
                for rule in ["model", "conformal"]:
                    e = ev[(ev.tau2 == tau2) & (ev.rule == rule)]
                    nf = e.fold.nunique()
                    reached = e[e.k.notna()]
                    row = dict(board=board, split=split, alpha=a.alpha, tau2=tau2, rule=rule, hindsight_k=kh, n_folds=nf,
                               stop_rate=reached.fold.nunique() / nf if nf else np.nan,
                               mean_k=reached.groupby("fold").k.first().mean() if len(reached) else np.nan)
                    if len(reached):
                        # coverage and realised error pooled over rows of folds that stopped; CI by family bootstrap
                        g = reached.groupby("fam")[["n", "hit", "err"]].sum()
                        idx = np.array([fi[f] for f in g.index])
                        n_f = np.zeros(F); h_f = np.zeros(F); e_f = np.zeros(F)
                        n_f[idx], h_f[idx], e_f[idx] = g.n.values, g.hit.values, g.err.values
                        cov = h_f.sum() / n_f.sum()
                        bs = (W @ h_f) / np.maximum(W @ n_f, 1)
                        err = e_f.sum() / n_f.sum()
                        be = (W @ e_f) / np.maximum(W @ n_f, 1)
                        row.update(coverage=cov, cov_lo=np.percentile(bs, 2.5), cov_hi=np.percentile(bs, 97.5),
                                   err=err, err_over_tau2=err / tau2, err_lo=np.percentile(be, 2.5) / tau2,
                                   err_hi=np.percentile(be, 97.5) / tau2, n_rows=int(n_f.sum()))
                    out.append(row)
    d = pd.DataFrame(out)
    os.makedirs("results/tables", exist_ok=True)
    d.to_csv(f"results/tables/stopping_{a.sel}_{a.imp}_a{int(a.alpha * 100)}.csv", index=False)
    print(len(d))


if __name__ == "__main__":
    main()
