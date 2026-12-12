"""Addendum D2: per-coordinate CQR / Bonferroni boxes and the Messoudi-type ellipsoid against the raw lambda balls on the K = 3 continuous grid (n_cal = 500).
usage: python3 code/analysis/k3_baselines.py results/k3_baselines_cases.parquet results/   (the table is made by consolidate_d.py)
Outputs: k3_baselines_cells.csv (per generator x b x method: coverage, log eff at m_0, m_1/2, m_1 mass-matched and nominal, failure shares),
k3_baselines_paired.csv (paired differences baseline - comparator with the verdict of DESIGN section 1), k3_baselines_counts.csv (verdict counts over the 16 cells).
Validation (asserted): the coverage of lam0 / lam05 / lam1 equals the main run's raw value in every replication."""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from contrasts import verdict

DELTA = 0.05
MEAS = {"0.0": "m0", "0.5": "m_half", "1.0": "m1"}
BASE = ("ell", "box_bonf", "cqr_bonf")
LAMS = ("lam0", "lam05", "lam1")
GEOM = {"lam0": "0.0", "lam05": "0.5", "lam1": "1.0"}


def main(cases, out):
    df = pd.read_parquet(cases)
    print(len(df), "rows;", df.groupby(["generator", "b_target"]).seed.nunique().describe()[["min", "max"]].to_dict(), "replications per cell")
    # ---- validation against the main run (columns *_main hold the main run's value for the same seed)
    ch = df[df.method.isin(LAMS)]
    assert ch.cov_main.notna().all() and ch["logeff_m0.5_main"].notna().all()
    err = (ch["cov"] - ch["cov_main"]).abs().max()
    print("validation (i): max |cov - cov_main| over", len(ch), "rows:", err)
    assert err < 1e-9
    dm = (ch["logeff_m0.5"] - ch["logeff_m0.5_main"])
    val = ch.assign(d=dm).groupby(["generator", "b_target", "method"]).d.agg(["mean", "std", "count"])
    val["z"] = val["mean"] / (val["std"] / np.sqrt(val["count"]))
    print("validation (ii): cell-mean difference of log eff vs main run, in SE units: max |z| =", val.z.abs().max().round(2), "; max |mean diff| =", val["mean"].abs().max().round(4))
    val.reset_index().to_csv(os.path.join(out, "k3_baselines_validation.csv"), index=False)
    # ---- cells
    rows = []
    for (gen, bt, m), g in df.groupby(["generator", "b_target", "method"]):
        r = dict(generator=gen, b_target=bt, method=m, n_rep=len(g), b_real_mean=g.b_real.mean(), cov=g["cov"].mean(), cov_se=g["cov"].std() / np.sqrt(len(g)),
                 cov_given_x_vol_sample=g.cov_vol_x.mean())
        for me, nm in MEAS.items():
            r[f"eff_{nm}"] = g[f"logeff_m{me}"].mean(); r[f"eff_nom_{nm}"] = g[f"logeff_nom_m{me}"].mean()
            r[f"logvol_{nm}"] = g[f"logvol_m{me}"].mean(); r[f"vol_fail_{nm}"] = g[f"vol_fail_m{me}"].mean()
        rows.append(r)
    C = pd.DataFrame(rows)
    C.to_csv(os.path.join(out, "k3_baselines_cells.csv"), index=False)
    # ---- paired differences
    prow = []
    for (gen, bt), g in df.groupby(["generator", "b_target"]):
        piv = lambda col: g.pivot_table(index="seed", columns="method", values=col, aggfunc="first", dropna=False)
        for me, nm in MEAS.items():
            E, F = piv(f"logeff_m{me}"), piv(f"vol_fail_m{me}")
            best = min(LAMS, key=lambda k: E[k].mean())
            for b in BASE:
                for ref in LAMS + ("best_of_3",):
                    rk = best if ref == "best_of_3" else ref
                    d = (E[b] - E[rk]).values
                    ff = float(np.minimum(1.0, F[b] + F[rk]).mean())
                    v = verdict(d, DELTA)
                    vv = "not tested" if (ff > 0.30 and v["verdict"] != "undefined") else v["verdict"]
                    direction = "baseline more efficient" if v["mean"] < 0 else "baseline less efficient"
                    prow.append(dict(generator=gen, b_target=bt, measure=nm, baseline=b, comparator=ref, comparator_lam=rk, mean_diff=v["mean"], lo=v["lo"], hi=v["hi"],
                                     verdict=vv, verdict_raw=v["verdict"], beyond_delta=bool(v.get("beyond_delta", False)), direction=direction if v["verdict"] == "different" else "", vol_fail_upper=ff, n=v["n"]))
    P = pd.DataFrame(prow)
    P.to_csv(os.path.join(out, "k3_baselines_paired.csv"), index=False)
    cnt = P.assign(label=np.where(P.verdict == "different", P.direction.str.replace("baseline ", ""), P.verdict)) \
        .groupby(["measure", "baseline", "comparator", "label"]).size().unstack(fill_value=0)
    cnt.to_csv(os.path.join(out, "k3_baselines_counts.csv"))
    # the same counts restricted to differences whose whole 95% interval lies beyond the equivalence band (|diff| > delta)
    bd = P[P.verdict == "different"].assign(label=lambda x: np.where(x.beyond_delta, x.direction.str.replace("baseline ", "") + " by more than delta", "different, within delta"))
    bd.groupby(["measure", "baseline", "comparator", "label"]).size().unstack(fill_value=0).to_csv(os.path.join(out, "k3_baselines_counts_beyond_delta.csv"))
    pd.set_option("display.width", 250, "display.max_columns", 40)
    print(C[["generator", "b_target", "method", "cov", "cov_se", "eff_m_half", "eff_nom_m_half", "vol_fail_m_half", "eff_m1", "eff_m0"]].round(3).to_string())
    print(cnt.loc["m_half"].to_string())


if __name__ == "__main__":
    main(*sys.argv[1:3])
