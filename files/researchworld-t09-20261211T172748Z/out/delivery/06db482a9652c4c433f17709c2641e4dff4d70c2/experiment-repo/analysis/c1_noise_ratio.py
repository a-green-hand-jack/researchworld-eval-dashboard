"""C1 reporting: the share of the realised variance of the Chin regression that the noise term accounts for, sigma^2 L / n over the realised variance.
    python analysis/c1_noise_ratio.py CELLS.parquet OUT.csv
Per cell (Bernoulli designs, Chin, s > 0, noise multiple 0.5): sigma_abs^2 * (L / n) divided by the variance of tau-hat over all draws
(graph draws x assignments), (sd * |tau|)^2. sigma_abs is the true noise SD of the run, not an estimate; the realised variance contains the design
variance of the signal part as well as the noise, so the ratio is the noise share of the total (it matches `var_noise_share` of the cells table to
about 0.003 in the median). Also the ratio of the NOISE PART of the realised variance, (sd |tau|)^2 * var_noise_share (the exact decomposition of
make_diag / Run.var_components), to sigma^2 L / n: the quantity of the C1 test and of Fig 5A (median 1.008 over the Bernoulli cells with a mechanism a-f,
all noise levels). Both populations are written: `s>0, sigma=0.5` and `all cells` (Bernoulli, Chin, mechanism a-f, every noise level, L defined).
Nothing is simulated here."""
import sys

import numpy as np
import pandas as pd


def main(src, out):
    c = pd.read_parquet(src)
    ch = c[(c.estimator == "chin") & (c.design == "bern") & c.L.notna() & c.mechanism.isin(list("abcdef")) & c.var_noise_share.notna()].copy()
    ch["total_var"] = (ch.sd * ch.tau.abs()) ** 2
    ch["target"] = ch.sigma_abs ** 2 * ch.L / ch.n
    ch["ratio_total"] = ch.target / ch.total_var
    ch["ratio_noise_part"] = ch.total_var * ch.var_noise_share / ch.target
    ch["gap_to_var_noise_share"] = (ch.ratio_total - ch.var_noise_share).abs()
    pops = [("s>0, sigma=0.5", ch[(ch.s > 0) & (ch.sigma == 0.5)]), ("all cells", ch)]
    rows = []
    for pop, k in pops:
        for by, g in [("all", [("all", k)])] + [(b, list(k.groupby(b))) for b in ("mechanism", "d_target", "graph", "sigma")]:
            for lv, x in g:
                r = x.ratio_noise_part
                rows.append(dict(population=pop, by=by, level=str(lv), n_cells=len(x),
                                 median_ratio_total=float(x.ratio_total.median()), p10_total=float(x.ratio_total.quantile(.1)), p90_total=float(x.ratio_total.quantile(.9)),
                                 median_ratio_noise_part=float(r.median()), p10_noise_part=float(r.quantile(.1)), p90_noise_part=float(r.quantile(.9)),
                                 min_noise_part=float(r.min()), max_noise_part=float(r.max()),
                                 median_abs_gap_to_var_noise_share=float(x.gap_to_var_noise_share.median())))
    pd.DataFrame(rows).to_csv(out, index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
