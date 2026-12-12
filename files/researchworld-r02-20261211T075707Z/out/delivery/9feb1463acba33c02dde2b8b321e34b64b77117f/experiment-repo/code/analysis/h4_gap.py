"""H3 / C4 (conditional coverage): worst-slab gap per replication and paired contrasts (DESIGN.md section 1, H4 row).

G = max over slabs of one family (entropy | boundary_proximity | argmax) with >= 100 test x of |conditional coverage - (1-alpha)|.
The families are never pooled. Contrasts, paired within replication: G(raw) - G(learned_scale) [equal n_cal], G(raw_equal_total_n) - G(learned_scale)
[equal total n], G(raw) - G(Mondrian). Positive = the raw score is worse. Verdict as in contrasts.py (delta = 0.01 on coverage).
Rate: slope of log G on log n_cal per (generator, b, method) with a bootstrap CI over replications (resampled within n_cal).
usage: python3 analysis/h4_gap.py results/tidy/slabs.parquet results/"""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from contrasts import verdict

DELTA_COV = 0.01
MIN_SLAB = 100


def gaps(sl):
    s = sl[sl.n_in_slab >= MIN_SLAB].copy()
    s["dev"] = (s.conditional_coverage - (1 - s.alpha)).abs()
    k = ["generator", "regime", "K", "n_cal", "b_target", "rep", "b_real", "score_family", "score_scale", "calibration", "slab_type"]
    g = s.groupby(k, as_index=False).agg(G=("dev", "max"), n_slabs=("dev", "size"))
    g["key"] = g.score_scale + "|" + g.calibration
    return g


def main(slabpath, outdir, nboot=2000, seed=0):
    g = gaps(pd.read_parquet(slabpath))
    g.to_parquet(os.path.join(outdir, "worst_slab_gap.parquet"), index=False)
    w = g.pivot_table(index=["generator", "regime", "K", "n_cal", "b_target", "rep", "score_family", "slab_type"], columns="key", values="G").reset_index()
    cons = {"raw - learned_scale [equal n_cal]": ("raw|split", "learned_scale|split"),
            "raw_equal_total_n - learned_scale [equal total n]": ("raw_equal_total_n|split", "learned_scale|split"),
            "raw - mondrian": ("raw|split", "raw|mondrian_entropy_terciles")}
    rows = []
    for cn, (a, b) in cons.items():
        if a not in w or b not in w: continue
        w["d"] = w[a] - w[b]
        for k, x in w.groupby(["generator", "regime", "n_cal", "score_family", "slab_type"]):
            rows.append(dict(contrast=cn, generator=k[0], regime=k[1], n_cal=k[2], score_family=k[3], slab_type=k[4],
                             G_a_mean=x[a].mean(), G_b_mean=x[b].mean(), **verdict(x.d.values, DELTA_COV)))
    pd.DataFrame(rows).to_csv(os.path.join(outdir, "h4_gap_contrasts.csv"), index=False)
    rng = np.random.default_rng(seed)
    rr = []
    for k, x in g.groupby(["generator", "regime", "score_family", "slab_type", "key"]):
        by = [v.G.values for _, v in x.groupby("n_cal")]
        ns = np.log(sorted(x.n_cal.unique()))
        if len(by) < 3: continue
        f = lambda parts: np.polyfit(ns, np.log([max(p.mean(), 1e-9) for p in parts]), 1)[0]
        bs = [f([p[rng.integers(0, len(p), len(p))] for p in by]) for _ in range(nboot)]
        rr.append(dict(zip(["generator", "regime", "score_family", "slab_type", "method"], k), slope_logG_logn=f(by), lo=np.quantile(bs, .025), hi=np.quantile(bs, .975)))
    pd.DataFrame(rr).to_csv(os.path.join(outdir, "h4_gap_rate.csv"), index=False)


if __name__ == "__main__":
    os.makedirs(sys.argv[2], exist_ok=True)
    main(sys.argv[1], sys.argv[2])
