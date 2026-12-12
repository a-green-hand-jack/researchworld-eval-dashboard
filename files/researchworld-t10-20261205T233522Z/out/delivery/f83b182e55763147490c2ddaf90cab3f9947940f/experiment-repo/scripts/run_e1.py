"""E1: synthetic check of the exact-gap formula (DESIGN.md section 5).  Usage: python3 -u scripts/run_e1.py OUT_CSV NPROC [R] [ONLY_SHAPE]
One row per (scenario, n, N, method): measured variance about the exact mean (+ MC SE), closed-form prediction, and the
PAIRED difference against eff_oracle (common random numbers) with its MC SE and prediction."""
import sys, csv, time
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, ".")
from src import synth as S

NN = [(100, 30), (100, 100), (100, 1000), (100, 10000), (1000, 300), (1000, 1000), (1000, 10000)]
SHAPES = ["quad", "cubic", "step", "sine"]
LEVELS = [0.03, 0.1, 0.3, 1.0]


def scenarios():
    sc = []
    for s in SHAPES:
        for c2 in LEVELS: sc.append(("gauss", dict(kind="gauss", shape_name=s, c2=c2)))
    sc.append(("gauss_affine", dict(kind="gauss", shape_name="quad", c2=0.0)))
    for c2 in LEVELS: sc.append(("gauss_beta0.4", dict(kind="gauss", shape_name="quad", c2=c2, beta=0.4)))
    for t in (0.03, 0.1, 0.3): sc.append(("bern", dict(kind="bern", shape_name="quad", target_bern=t)))
    sc.append(("binf_gauss", dict(kind="binf")))
    sc.append(("binf_bern", dict(kind="binf", binY="bern")))
    for g2 in (0.1, 0.3): sc.append(("xinfo", dict(kind="xinfo", gamma2=g2)))
    return sc


def work(args):
    label, kw, n, N, R = args
    try:
        d = S.DGP(**kw)
    except ValueError as ex:
        return [dict(scenario=label, error=str(ex), n=n, N=N)]
    e = S.run_cell(d, n, N, R)
    pr = d.predicted(n, N)
    rows = []
    for m in S.METHODS:
        row = dict(scenario=label, kind=d.kind, shape=d.shape_name, V_r=d.Vr, sigma2=d.sig2, V_f=d.Vf, beta=d.beta_,
                   Vr_over_sigma2=d.Vr / d.sig2, n=n, N=N, R=R, method=m, var_meas=e[m].mean(),
                   var_se=e[m].std(ddof=1) / np.sqrt(R), var_pred=pr.get(m, np.nan))
        dd = e[m] - e["eff_oracle"]
        row.update(diff_meas=dd.mean(), diff_se=dd.std(ddof=1) / np.sqrt(R),
                   diff_pred=(pr[m] - pr["eff_oracle"]) if m in pr else np.nan)
        rows.append(row)
    return rows


if __name__ == "__main__":
    out, nproc = sys.argv[1], int(sys.argv[2])
    R = int(sys.argv[3]) if len(sys.argv) > 3 else 100000
    only = sys.argv[4] if len(sys.argv) > 4 else None  # optional: run only the scenarios with this shape (RC4 rerun of 'step')
    jobs = [(l, kw, n, N, R) for l, kw in scenarios() if only is None or kw.get("shape_name", "quad") == only for n, N in NN]
    jobs.sort(key=lambda j: -(j[2] + j[3]))
    rows, t0 = [], time.time()
    with Pool(nproc) as p:
        for k, r in enumerate(p.imap_unordered(work, jobs)):
            rows += r
            if k % 20 == 0: print(f"{time.time()-t0:.0f}s {k+1}/{len(jobs)}", flush=True)
    keys = sorted({k for r in rows for k in r}, key=lambda k: (k not in ("scenario",), k))
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(rows)
    print("done", len(rows))
