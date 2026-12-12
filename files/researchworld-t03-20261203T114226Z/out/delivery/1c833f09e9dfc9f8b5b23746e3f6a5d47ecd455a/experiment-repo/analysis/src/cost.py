"""Cost model: measured seconds per run and model rows per run, per (dataset, model, explainer), at the default
budget and at 4x; single thread. Writes results/cost.csv. (Timing is on a shared host; see README.)"""
import sys, os, time, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import pipeline as P, data as D, explain as E

def main(out, datasets, kinds, nrep=3):
    rows = []
    for ds in datasets:
        X = D.load(ds)["X"]; d = X.shape[1]
        for k in kinds:
            prep = P.prepare(ds, k); f = prep["model"].prob
            xs = [X[prep["inst"][i]] for i in range(nrep)]
            for expl in ("kernel", "kernel_dflt", "perm"):
                for mult in (1, 4):
                    m = (E.kernel_default_nsamples(d) if expl != "perm" else 500) * mult
                    r = P.make_runner(prep, expl, f); r.run(xs[0], m, 0)       # warm-up (also fnull)
                    r.cf.rows = 0; t = time.time()
                    for i, x in enumerate(xs): r.run(x, m, 100 + i)
                    dt = (time.time() - t) / nrep
                    rows.append(dict(dataset=ds, model=k, explainer=expl, d=d, m=m, mult_of_default=mult, sec_per_run=dt,
                                     model_rows_per_run=r.cf.rows / nrep, rows_per_sec=r.cf.rows / nrep / dt))
                    print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2].split(","), sys.argv[3].split(","))
