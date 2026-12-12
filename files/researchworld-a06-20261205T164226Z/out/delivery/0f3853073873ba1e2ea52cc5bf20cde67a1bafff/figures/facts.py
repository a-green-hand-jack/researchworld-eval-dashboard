"""Facts files: the numbers the text quotes from the figures and tables, computed here from the delivered plotted/rows files and their source files
(never typed). One `<name>.facts.json` per output; units are named in the keys (`_pts` = percentage points of accuracy, `_pct` = percent).
Figures with a facts file written by their own generator: fig_E2_laws, fig_E4_controls, fig_E5_conclusions, tab_E9_dspy.
usage: python3 figures/facts.py (called by make_all.py)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

OUT_TAB_ = OUT_TAB


def dump(d, name, where):
    json.dump(d, open(os.path.join(where, name + ".facts.json"), "w"), indent=1)
    print("wrote", name + ".facts.json")


def fig_E1():
    p = pd.read_csv(os.path.join(OUT_FIG, "fig_E1_gap.plotted.csv"))
    cells = {f"n={int(r.n)},K={int(r.K)}": {"gap_pts": pts(r.gap_mean), "lo_pts": pts(r.gap_lo), "hi_pts": pts(r.gap_hi), "src_row": int(r.src_row)} for r in p.itertuples()}
    i = p.gap_mean.idxmax()
    out = {"source": p.src_file.iloc[0], "pool": p.pool.iloc[0], "search_proc": p.search_proc.iloc[0], "truth_se_pts": pts(p.truth_se.iloc[0]), "cells": cells,
           "max_gap": {"n": int(p.n[i]), "K": int(p.K[i]), "gap_pts": pts(p.gap_mean[i])},
           "gap_at_largest_n_and_K_pts": pts(p[(p.n == p.n.max()) & (p.K == p.K.max())].gap_mean.iloc[0]),
           "cells_with_ci_excluding_zero": int(((p.gap_lo > 0) | (p.gap_hi < 0)).sum()), "cells": cells, "n_cells": int(len(p))}
    out["by_K_at_n"] = {str(int(n)): {"K_min_gap_pts": pts(g.sort_values("K").gap_mean.iloc[0]), "K_max_gap_pts": pts(g.sort_values("K").gap_mean.iloc[-1])} for n, g in p.groupby("n")}
    dump(out, "fig_E1_gap", OUT_FIG)


def fig_E6():
    f = "cells_real.csv"; df = read(f)
    df = df[np.isclose(df.alpha, 0.10)]
    out = {"source": f, "alpha": 0.10, "series": ["C/random", "C/sh", "A/adaptive", "B/adaptive"], "protocols": {}}
    for pool, proc in [("C", "random"), ("C", "sh"), ("A", "adaptive"), ("B", "adaptive")]:
        for p, g in df[(df.pool == pool) & (df.search_proc == proc)].groupby("protocol"):
            if g.coverage2.isna().all():
                continue
            c, lo, hi, nn = pooled_coverage(g)
            out["protocols"].setdefault(p, {})[f"{pool}/{proc}"] = {
                "pooled_coverage": c, "wilson_lo": lo, "wilson_hi": hi, "n_reps": nn, "cells": int(len(g)), "cell_cov_min": float(g.coverage2.min()), "cell_cov_max": float(g.coverage2.max()),
                "cells_below_nominal": int((g.cov2_hi < 0.90).sum()), "cells_above_nominal": int((g.cov2_lo > 0.90).sum()), "mean_width_pts": pts(float(np.average(g.width_mean, weights=g.n_reps)))}
    out["interval_free_protocols"] = sorted(set(df.protocol) - set(out["protocols"]))
    dump(out, "fig_E6_coverage", OUT_FIG)


def fig_E7():
    p = pd.read_csv(os.path.join(OUT_FIG, "fig_E7_matched.plotted.csv"))
    out = {"source": p.src_file.iloc[0], "K": int(p.K.iloc[0]), "rmse_pts": {}, "deployed_theta_pct": {}}
    for prot, g in p.groupby("protocol"):
        out["rmse_pts"][prot] = {str(int(r.n)): pts(r.rmse) for r in g.itertuples()}
    for prot in ("naive", "holdout"):
        g = p[p.protocol == prot]
        out["deployed_theta_pct"][prot] = {str(int(r.n)): pts(r.deployed_theta) for r in g.itertuples()}
    a, b = p[p.protocol == "naive"].set_index("n").deployed_theta, p[p.protocol == "holdout"].set_index("n").deployed_theta
    out["holdout_deployed_loss_pts"] = {str(int(n)): pts(a[n] - b[n]) for n in a.index}
    dump(out, "fig_E7_matched", OUT_FIG)


def tab_E6(suffix=""):
    fn = os.path.join(OUT_TAB, f"tab_E6_protocols{suffix}.rows.csv")
    if not os.path.exists(fn):
        return
    p = pd.read_csv(fn)
    out = {"source": p.src_file.iloc[0], "pool": suffix[1:] or "C", "n": int(p.n.iloc[0]), "K": int(p.K.iloc[0]), "protocols": {
        r.protocol: {"kind": r.kind, "n_search_used": int(r.n_search_used), "bias_pts": pts(r.bias), "rmse_pts": pts(r.rmse), "coverage_pct": pts(r.coverage2) if pd.notna(r.coverage2) else None,
                     "cov_lo_pct": pts(r.cov2_lo) if pd.notna(r.cov2_lo) else None, "cov_hi_pct": pts(r.cov2_hi) if pd.notna(r.cov2_hi) else None,
                     "width_pts": pts(r.width_mean) if pd.notna(r.width_mean) else None, "src_row": int(r.src_row)} for r in p.itertuples()}}
    dump(out, f"tab_E6_protocols{suffix}", OUT_TAB)


def tab_E3(suffix=""):
    fn = os.path.join(OUT_TAB, f"tab_E3_prederr{suffix}.rows.csv")
    if not os.path.exists(fn):
        return
    p = pd.read_csv(fn)
    out = {"source": p.src_file.iloc[0], "blocks": {}}
    for sub, g in p.groupby("subset"):
        out["blocks"][sub] = {r.predictor: {"cells": int(r.cells), "mae_pts": pts(r.mae), "mae_lo_pts": pts(r.mae_lo), "mae_hi_pts": pts(r.mae_hi),
                                            "mae_minus_keff_pts": None if pd.isna(r.mae_minus_keff) else pts(r.mae_minus_keff),
                                            "diff_lo_pts": None if pd.isna(r.diff_lo) else pts(r.diff_lo), "diff_hi_pts": None if pd.isna(r.diff_hi) else pts(r.diff_hi),
                                            "keff_closer_share": None if pd.isna(r.keff_wins_share) else float(r.keff_wins_share), "src_row": int(r.src_row)} for r in g.itertuples()}
    dump(out, f"tab_E3_prederr{suffix}", OUT_TAB)


def tab_E0():
    p = pd.read_csv(os.path.join(OUT_TAB, "tab_E0_pilot.rows.csv"))
    dump({"source": p.src_file.iloc[0], "pools": {r.pool: {"configs": int(r.n_configs), "items": int(r.n_items), "mean_acc_pct": pts(r.mean_acc), "sd_acc_pts": pts(r.sd_acc),
                                                           "noise_sd_pts": pts(r.sd_noise), "true_spread_pts": pts(r.sd_true_est), "split_half_r": float(r.split_half_r),
                                                           "K_eff": float(r.K_eff)} for r in p.itertuples()}}, "tab_E0_pilot", OUT_TAB)


def main():
    for fn in (fig_E1, fig_E6, fig_E7, tab_E6, lambda: tab_E6("_A"), lambda: tab_E6("_B"), tab_E3, lambda: tab_E3("_synth"), tab_E0):
        try:
            fn()
        except FileNotFoundError as e:
            print("skipped facts:", e)


if __name__ == "__main__":
    main()
