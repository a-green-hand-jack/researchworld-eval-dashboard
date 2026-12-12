"""Addendum D: consolidate the raw task files of the two follow-up runs (not versioned) into one per-replication table each, plus the main-run rows they are
compared with, so that `mixw.py` and `k3_baselines.py` run on delivered files only.
usage: python3 code/analysis/consolidate_d.py RAW_MIXW_DIR RAW_BASELINES_DIR RAW_MAIN_DIR results/
  results/mixw_cases.parquet            one row per (source, b_target, replication seed, lambda in {0, 1/2, 1}), raw variant, n_cal = 500: coverage, log eff (m_0, m_1/2, m_1, mass-matched and nominal),
                                        failure shares, realised b; `origin` = 'mixw' (this run) or 'main' (main-run LN-hom, DIR, MIX at n_cal = 500)
  results/k3_baselines_cases.parquet    one row per (generator, b_target, seed, method) incl. the main run's coverage and log eff at m_1/2 for the same seed (lambda methods)"""
import sys, os, glob
import numpy as np, pandas as pd

mixw, bl, main, out = sys.argv[1:5]
rd = lambda fs, **k: pd.concat([pd.read_parquet(f, **k) for f in sorted(fs)], ignore_index=True)
COLS = ["geom", "variant", "kind", "regime", "seed", "b_real", "cov", "n_cal"] + [f"{a}_m{m}" for a in ("logeff", "logeff_nom", "logvol", "vol_fail", "n_eff") for m in (0.0, 0.5, 1.0)]
a = rd(glob.glob(os.path.join(mixw, "mixw-*.parquet")), columns=COLS); a["origin"] = "mixw"
fs = sum((glob.glob(os.path.join(main, f"main-{k}-b*-n500-*.parquet")) for k in ("LN-hom", "DIR", "MIX", "LN-het")), [])
m = rd(fs, columns=COLS); m["origin"] = "main"
m = m[m.kind.isin(["LN-hom", "DIR", "MIX"])]
c = pd.concat([a, m], ignore_index=True)
c = c[(c.variant == "raw") & c.geom.astype(str).isin(["0.0", "0.5", "1.0"])].drop(columns="variant")
c["geom"] = c.geom.astype(str); c = c.rename(columns={"kind": "source"})
c["b_target"] = c.regime.str.rsplit("|b", n=1).str[1].astype(float)
c.to_parquet(os.path.join(out, "mixw_cases.parquet"), index=False)
print("mixw_cases", c.shape, c.groupby(["origin", "source"]).size().to_dict())

d = rd(glob.glob(os.path.join(bl, "bl-*.parquet")))
d["b_target"] = d.regime.str.rsplit("|b", n=1).str[1].astype(float)
d = d.rename(columns={"kind": "generator"})
mm = rd(sum((glob.glob(os.path.join(main, f"main-{k}-b*-n500-*.parquet")) for k in ("LN-hom", "DIR", "MIX", "LN-het")), []),
        columns=["geom", "variant", "cov", "seed", "logeff_m0.5", "vol_fail_m0.5"])
mm = mm[(mm.variant == "raw") & mm.geom.astype(str).isin(["0.0", "0.5", "1.0"])]
mm["method"] = mm.geom.astype(str).map({"0.0": "lam0", "0.5": "lam05", "1.0": "lam1"})
mm = mm.drop(columns=["geom", "variant"]).rename(columns={"cov": "cov_main", "logeff_m0.5": "logeff_m0.5_main", "vol_fail_m0.5": "vol_fail_m0.5_main"})
d = d.merge(mm, on=["seed", "method"], how="left")
d.to_parquet(os.path.join(out, "k3_baselines_cases.parquet"), index=False)
print("k3_baselines_cases", d.shape)
