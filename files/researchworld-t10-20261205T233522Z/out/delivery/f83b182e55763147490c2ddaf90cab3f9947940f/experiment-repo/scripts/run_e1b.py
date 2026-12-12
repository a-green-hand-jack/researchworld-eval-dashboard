"""E1b (DESIGN v2-A): the lambda in [0,1] clip of ppi_py.  gauss/quad, beta=1.6, V_r/sigma^2 in {0, 0.1}.
Usage: python3 -u scripts/run_e1b.py OUT_CSV NPROC [R].  Rows as run_e1 plus method ppipp_clip_oracle (oracle lambda clipped to [0,1])."""
import sys, csv, time
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, ".")
from src import synth as S
from scripts.run_e1 import NN

EXTRA = ("ppipp_clip_oracle",)


def work(args):
    label, kw, n, N, R = args
    d = S.DGP(**kw)
    e = S.run_cell(d, n, N, R, extra=EXTRA)
    pr = d.predicted(n, N)
    rows = []
    for m in S.METHODS + list(EXTRA):
        row = dict(scenario=label, kind=d.kind, shape=d.shape_name, V_r=d.Vr, sigma2=d.sig2, V_f=d.Vf, beta=d.beta_,
                   Vr_over_sigma2=d.Vr / d.sig2, n=n, N=N, R=R, method=m, var_meas=e[m].mean(),
                   var_se=e[m].std(ddof=1) / np.sqrt(R), var_pred=pr.get(m, np.nan),
                   clip_binds=int(d.beta_ * N / (n + N) > 1))
        dd = e[m] - e["eff_oracle"]
        row.update(diff_meas=dd.mean(), diff_se=dd.std(ddof=1) / np.sqrt(R),
                   diff_pred=(pr[m] - pr["eff_oracle"]) if m in pr else np.nan)
        dc = e[m] - e["ppipp_oracle"]
        row.update(diff_vs_free_meas=dc.mean(), diff_vs_free_se=dc.std(ddof=1) / np.sqrt(R),
                   diff_vs_free_pred=(pr[m] - pr["ppipp_oracle"]) if m in pr else np.nan)
        rows.append(row)
    return rows


if __name__ == "__main__":
    out, nproc = sys.argv[1], int(sys.argv[2])
    R = int(sys.argv[3]) if len(sys.argv) > 3 else 100000
    sc = [(f"clip_beta1.6_a{c2}", dict(kind="gauss", shape_name="quad", c2=c2, beta=1.6)) for c2 in (0.0, 0.1)]
    jobs = [(l, kw, n, N, R) for l, kw in sc for n, N in NN]
    rows, t0 = [], time.time()
    with Pool(nproc) as p:
        for k, r in enumerate(p.imap_unordered(work, jobs)):
            rows += r
            print(f"{time.time()-t0:.0f}s {k+1}/{len(jobs)}", flush=True)
    keys = sorted({k for r in rows for k in r}, key=lambda k: (k not in ("scenario",), k))
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(rows)
    print("done", len(rows))
