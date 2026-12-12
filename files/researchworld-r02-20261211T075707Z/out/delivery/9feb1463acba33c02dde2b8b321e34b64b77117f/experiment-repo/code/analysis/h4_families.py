"""H4 per slab family: counts of the paired worst-slab-gap contrasts by verdict, for each of the three slab families
(entropy | boundary_proximity | argmax), score and n_cal. Summarises h4_gap_contrasts.csv (h4_gap.py); nothing is recomputed.

Rows: one per (contrast, score_family, slab_type, n_cal); the unit counted is a regime (16 at K = 3: 4 generators x 4 boundary-mass levels).
Columns: n_regimes; n_equivalent, n_inconclusive; n_raw_larger / n_raw_smaller = verdict 'different' with positive / negative paired mean
(positive = the raw score has the larger worst-slab gap); mean_min, mean_max over regimes of the paired mean; G_raw_max, G_other_max = largest
mean worst-slab gap of the first (raw) and second method over regimes; regimes_raw_larger = the regimes with a 'different' positive verdict,
with the paired mean in brackets. The margin of the verdicts is 0.01 on coverage (h4_gap.py), the interval is the 95% t interval.
usage: python3 -I analysis/h4_families.py results/h4_gap_contrasts.csv results/h4_family_summary.csv"""
import sys
import pandas as pd


def main(src, dst):
    c = pd.read_csv(src)
    rows = []
    for k, x in c.groupby(["contrast", "score_family", "slab_type", "n_cal"]):
        pos = x[(x.verdict == "different") & (x["mean"] > 0)]
        neg = x[(x.verdict == "different") & (x["mean"] < 0)]
        rows.append(dict(contrast=k[0], score_family=k[1], slab_type=k[2], n_cal=k[3], n_regimes=len(x),
                         n_equivalent=int((x.verdict == "equivalent").sum()), n_inconclusive=int((x.verdict == "inconclusive").sum()),
                         n_raw_larger=len(pos), n_raw_smaller=len(neg), mean_min=x["mean"].min(), mean_max=x["mean"].max(),
                         G_raw_max=x.G_a_mean.max(), G_other_max=x.G_b_mean.max(),
                         regimes_raw_larger="; ".join(f"{r} ({m:+.3f})" for r, m in zip(pos.regime, pos["mean"])),
                         regimes_raw_smaller="; ".join(f"{r} ({m:+.3f})" for r, m in zip(neg.regime, neg["mean"]))))
    out = pd.DataFrame(rows)
    assert (out.n_equivalent + out.n_inconclusive + out.n_raw_larger + out.n_raw_smaller == out.n_regimes).all()
    out.to_csv(dst, index=False)
    return out


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
