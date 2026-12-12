"""Convert the raw per-task result files (results/main/*.parquet, one row per replication x score) into the tidy
per-case files of results/tidy/ (data dictionary: results/README.md).

usage: python3 analysis/tidy.py results/main results/tidy
Outputs (parquet): cases, slabs, volume (continuous targets), cases_dm, slabs_dm (atomic targets)."""
import sys, os, glob
import numpy as np
import pandas as pd

SLAB_FAMILY = {"ent": "entropy", "prox": "boundary_proximity", "arg": "argmax"}
VARIANT = {"raw": ("raw", "split"), "raw2x": ("raw_equal_total_n", "split"), "norm": ("learned_scale", "split"),
           "onorm": ("oracle_scale", "split"), "mond": ("raw", "mondrian_entropy_terciles")}
PRED = "fractional_multinomial_logit_ridge1e-3"


def _score(geom, variant):
    sc, cal = VARIANT[variant]
    fam = "hellinger_sphere" if geom == "hell" else f"alpha_power_lam{float(geom):g}"
    return fam, sc, cal


def _rep_index(df, tag="main"):
    """replication index within a regime cell from the task id (r0 + position), recovered through the seed."""
    from compconf.grid import hash_seed
    return df


def load(indir, pattern="main-*.parquet"):
    fs = sorted(glob.glob(os.path.join(indir, pattern)))
    dfs = []
    for f in fs:
        d = pd.read_parquet(f)
        d["task"] = os.path.basename(f)[:-8]
        dfs.append(d)
    return pd.concat(dfs, ignore_index=True) if dfs else pd.DataFrame()


def add_rep(df):
    # one replication = one seed; rep index = rank of the seed within (task) block, offset by the block start r0
    df = df.copy()
    r0 = df["task"].str.extract(r"-r(\d+)$")[0].astype(int)
    rank = df.groupby("task")["seed"].transform(lambda s: pd.factorize(s)[0])
    df["rep"] = r0 + rank
    return df


def tidy_continuous(raw, out):
    raw = add_rep(raw)
    fam = [_score(g, v) for g, v in zip(raw.geom, raw.variant)]
    base = pd.DataFrame({
        "generator": raw.kind, "regime": raw.regime, "K": raw.K, "n_cal": raw.n_cal, "alpha": raw.alpha, "rep": raw.rep,
        "seed": raw.seed, "score_family": [f[0] for f in fam], "score_scale": [f[1] for f in fam],
        "calibration": [f[2] for f in fam], "predictor": PRED, "N_votes": np.nan, "tie_rule": "not_applicable_continuous",
        "b_target": raw.b, "b_real": raw.b_real, "theta": raw.theta, "n_train": raw.n_train, "zero_floor": raw.floor})
    # equal-total-n variant is the raw score calibrated on n_cal + n_cal points
    base["n_cal_used"] = np.where(base.score_scale == "raw_equal_total_n", 2 * base.n_cal, base.n_cal)
    base.loc[base.calibration == "mondrian_entropy_terciles", "n_cal_used"] = base.n_cal  # split in 3 bins
    base["k_l"] = np.ceil((base.n_cal_used + 1) * (1 - base.alpha)).astype(int)
    cases = base.copy()
    cases["coverage_given_cal"] = raw["cov"].values
    cases["coverage_se"] = raw["cov_se"].values
    cases["n_test_x"] = 2000
    cases["n_test_draws"] = 10000
    cases["beta_a"] = cases.k_l
    cases["beta_b"] = cases.n_cal_used + 1 - cases.k_l
    cases["worst_x_coverage"] = raw.cov_xmin.values
    cases["R_mean"] = raw.R_mean.values
    cases["leak_fraction"] = raw.leak.values
    cases["coverage_at_volume_x"] = raw.cov_vol_x.values
    cases["ess_is_q05"] = raw.ess_is_q05.values
    cases["ess_is_med"] = raw.ess_is_med.values
    cases.to_parquet(os.path.join(out, "cases.parquet"), index=False)
    # slabs
    rows = []
    for fam_, nb in (("ent", 3), ("prox", 2), ("arg", 3)):
        for b in range(nb):
            if f"cov_{fam_}{b}" not in raw: continue
            s = base.copy()
            s["slab_type"], s["slab_id"] = SLAB_FAMILY[fam_], b
            s["n_in_slab"] = raw[f"n_{fam_}{b}"].values
            s["conditional_coverage"] = raw[f"cov_{fam_}{b}"].values
            rows.append(s)
    pd.concat(rows).to_parquet(os.path.join(out, "slabs.parquet"), index=False)
    # volumes
    rows = []
    for m, nm in ((0.0, "aitchison_lam0"), (0.5, "lam_half"), (1.0, "euclid_lam1")):
        s = base.copy()
        s["reference_measure"] = nm
        s["log_volume"] = raw[f"logvol_m{m}"].values
        s["log_eff_massmatched"] = raw[f"logeff_m{m}"].values
        s["log_eff_nominal"] = raw[f"logeff_nom_m{m}"].values
        s["log_eff_sd_over_x"] = raw[f"logeff_sd_m{m}"].values
        s["n_x_defined"] = raw[f"n_eff_m{m}"].values
        s["n_x_volume"] = 50
        s["vol_fail_fraction"] = raw[f"vol_fail_m{m}"].values
        rows.append(s)
    pd.concat(rows).to_parquet(os.path.join(out, "volume.parquet"), index=False)


def tidy_discrete(raw, out, name):
    raw = raw.copy()
    r0 = raw["task"].str.extract(r"-r(\d+)$")[0].astype(int)
    raw["rep"] = r0 + raw.groupby("task")["seed"].transform(lambda s: pd.factorize(s)[0])
    fam = [_score(g, v) for g, v in zip(raw.geom, raw.variant)]
    base = pd.DataFrame({
        "generator": "DM-categorical" if raw.categorical.iloc[0] else "DM", "regime": raw.regime, "K": raw.K,
        "n_cal": raw.n_cal, "alpha": raw.alpha, "rep": raw.rep, "seed": raw.seed,
        "score_family": [f[0] for f in fam], "score_scale": [f[1] for f in fam], "calibration": [f[2] for f in fam],
        "predictor": PRED, "N_votes": raw.N, "tie_rule": np.where(raw.randomise, "randomised", "conservative"),
        "b_target": raw.b, "theta": raw.theta, "n_train": raw.n_train})
    base["n_cal_used"] = np.where(base.score_scale == "raw_equal_total_n", 2 * base.n_cal, base.n_cal)
    cases = base.copy()
    cases["coverage_given_cal"] = raw["cov"].values   # exact on the lattice, averaged over the n_test_x test points
    cases["coverage_se"] = raw["cov_se"].values
    cases["n_test_x"] = 300
    cases["beta_a"] = raw.k.values
    cases["beta_b"] = base.n_cal_used.values + 1 - raw.k.values
    cases["log_size_lattice_count"] = raw.logsize.values
    cases["log_eff_count_massmatched"] = raw.logeff_count.values
    cases["log_eff_count_nominal"] = raw.logeff_count_nom.values
    cases["oracle_support_mean"] = raw.n_support_oracle.values
    cases["tie_mass_at_quantile"] = raw.get("tie_frac_cal", pd.Series(np.nan, index=raw.index)).values
    cases.to_parquet(os.path.join(out, f"cases_{name}.parquet"), index=False)
    rows = []
    for fam_, nb in (("ent", 3), ("prox", 2), ("arg", 3)):
        for b in range(nb):
            if f"cov_{fam_}{b}" not in raw: continue
            s = base.copy()
            s["slab_type"], s["slab_id"] = SLAB_FAMILY[fam_], b
            s["n_in_slab"] = raw[f"n_{fam_}{b}"].values
            s["conditional_coverage"] = raw[f"cov_{fam_}{b}"].values
            rows.append(s)
    pd.concat(rows).to_parquet(os.path.join(out, f"slabs_{name}.parquet"), index=False)


if __name__ == "__main__":
    indir, out = sys.argv[1], sys.argv[2]
    tag = sys.argv[3] if len(sys.argv) > 3 else "main"   # task-id prefix: main (K = 3 grid), k10 (K = 10 cells)
    os.makedirs(out, exist_ok=True)
    cont = load(indir, tag + "-[DLM]*.parquet")
    if len(cont):
        cont = cont[~cont.task.str.contains("-DM-")]
    if len(cont): tidy_continuous(cont, out)
    dm = load(indir, "main-DM-*.parquet")
    if len(dm): tidy_discrete(dm, out, "dm")
    ties = load(indir, "ties-*.parquet")
    if len(ties): tidy_discrete(ties, out, "ties")
