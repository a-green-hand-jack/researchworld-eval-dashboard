"""Tidy result files for the figure/table scripts (level 1 and 3 of experiment-repo#2) + invariant checks.
usage: export_tidy.py   (reads results/verdicts.csv, results/operating_points.csv, $WORK/prep/*_models.json)
-> results/setting_level.csv, results/operating_points_tidy.csv, results/model_level.csv
Every statistic is computed once, in summarize.py; this script only renames, annotates and checks."""
import os, sys, json, glob
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import numpy as np, pandas as pd

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
OUT = os.path.join(os.path.dirname(__file__), "..", "results")
ESTNAME = {"lib": "kernel_default", "ks": "kernel_paired", "ks_cl": "kernel_paired_cl", "perm": "permutation_antithetic"}
SETNAME = {"pop": "population", "strat": "margin_strat"}
NREP = {"ks": 100, "ks_cl": 100, "perm": 100, "lib": 20}
DSETS = {"german": 20, "pima": 8, "acs": 10, "german10": 10, "german14": 14, "german17": 17}
CLAIMNAME = {"top1": ("top1", "vs_reference"), "top3set": ("topk3", "vs_reference"), "top5set": ("topk5", "vs_reference"),
             "rank3rbo": ("rbo", "vs_reference"), "rank3exact": ("rank3exact", "vs_reference"), "sign": ("sign", "vs_reference"),
             "signall": ("signall", "vs_reference"), "l2ok10": ("rel_l2_le_0.10", "vs_reference"),
             "agree2_top1": ("top1", "two_run"), "agree2_top3set": ("topk3", "two_run"),
             "top3kappa": ("topk3_kappa", "vs_reference"), "top3ov": ("topk3_overlap", "vs_reference"), "relL2": ("rel_l2_mean", "vs_reference")}


def default_budget(d):
    return 2 * d + 2048


def main():
    v = pd.read_csv(f"{OUT}/verdicts.csv")
    op = pd.read_csv(f"{OUT}/operating_points.csv")
    v["estimator"] = v.est.map(ESTNAME); op["estimator"] = op.est.map(ESTNAME)
    for df in (v, op):
        df["instance_set"] = df["set"].map(SETNAME)
        df["claim_name"] = df.claim.map(lambda c: CLAIMNAME[c][0]); df["estimand"] = df.claim.map(lambda c: CLAIMNAME[c][1])
        df["d"] = df.dataset.map(DSETS)
        df["reference_type"] = "exact"; df["n_instances"] = 100
    v["n_repeats"] = v.est.map(NREP); op["n_repeats"] = op.est.map(NREP)
    # library on German: R=100 at j=-1,0,1 (b_idx 5,6,7), R=20 elsewhere, population instances only (DESIGN 7.3, 7.4); rows never run are dropped
    gl = (v.est == "lib") & (v.dataset == "german"); v.loc[gl & v.b_idx.isin([5, 6, 7]), "n_repeats"] = 100
    v = v[~((v.est == "lib") & v["mean"].isna())].reset_index(drop=True)
    op = op[~((op.est == "lib") & (op.dataset == "german") & (op.set == "strat"))].reset_index(drop=True)
    op.loc[(op.est == "lib") & (op.dataset == "german"), "n_repeats"] = 20
    # budget = nominal evaluations m (the same grid for every estimator); budget_realised = 2 + pairs * (2 or 2(d-1)) (NaN for lib)
    v["budget"] = v.m_nominal
    v["budget_realised"] = [2 + n * (2 * (d - 1) if e == "perm" else 2) if e != "lib" else np.nan
                            for e, n, d in zip(v.est, v.n_units, v.d)]
    v["budget_x_default"] = v.budget / v.d.map(default_budget)
    v["is_default"] = v.budget == v.d.map(default_budget)
    desc = v.label == "descriptive"
    for c in ("cond_i", "cond_ii"):
        v[c] = v[c].astype(object).where(~desc, None)
    for c in ("share", "share_lo", "share_hi", "share_ge_0.8"):
        v.loc[desc, c] = np.nan
    v["borderline"] = (v.share_lo < 0.90) & (v.share_hi >= 0.90) & ~desc
    v = v.rename(columns={"mean": "reliability_mean", "mean_lo": "reliability_lo", "mean_hi": "reliability_hi", "share": "share_ge_tau",
                          "share_lo": "share_lo", "share_hi": "share_hi", "n_units": "n_pairs", "label": "verdict"})
    v = v.drop(columns=["est", "set", "claim", "m_nominal", "b_idx"]).rename(columns={"claim_name": "claim"})
    v["seed_note"] = "SeedSequence([crc32(cell),instance,repeat])"
    key = ["dataset", "model", "estimator", "claim", "estimand", "budget", "instance_set", "tau"]
    # claim names map two-to-one never; duplicated keys would flag it
    v.loc[v.tau.isna(), "tau"] = -1.0  # descriptive claims have no tau
    assert not v.duplicated(key).any(), v[v.duplicated(key, keep=False)].head()
    # invariants
    cells = v.groupby(["dataset", "model"]).ngroups
    assert (v.n_instances == 100).all()
    assert set(v.n_repeats.unique()) <= {20, 100}
    assert v.groupby(["dataset", "model", "estimator", "claim", "estimand", "instance_set", "tau"]).budget.nunique().eq(11).all()
    vv = v[v.tau != -1.0]   # verdict claims are probabilities; descriptive means (rel_l2_mean can exceed 1, kappa can be < 0) are checked separately
    assert (vv.share_ge_tau.dropna().between(0, 1)).all() and (vv.reliability_mean.dropna().between(-1e-9, 1 + 1e-9)).all()
    assert (v[v.claim == "rel_l2_mean"].reliability_mean.dropna() >= 0).all()
    v.loc[v.tau == -1.0, "tau"] = np.nan
    v.to_csv(f"{OUT}/setting_level.csv", index=False)
    op = op.drop(columns=["est", "set", "claim"]).rename(columns={"claim_name": "claim", "op_ii_m": "op_ii_budget", "op_stable_m": "op_stable_budget"})
    op["op_ii_budget"] = op.op_ii_budget.where(op.op_ii_budget > 0)  # NaN = not reached on the grid
    op["op_stable_budget"] = op.op_stable_budget.where(op.op_stable_budget > 0)
    op["op_ii_x_default"] = op.op_ii_budget / op.d.map(default_budget)
    op["not_reached_note"] = np.where(op.op_ii_budget.isna(), "not reached within the grid (j=-6..4)", "")
    # conservative variant (reported next to the point-estimate rule, which stays the verdict): smallest budget whose share interval's lower end is >= 0.90
    k = ["dataset", "model", "estimator", "claim", "estimand", "instance_set", "tau"]
    vc = v[(v.tau != -1.0) & (v.share_lo >= 0.90)].groupby(k).budget.min().rename("op_ii_budget_conservative").reset_index()
    op = op.merge(vc, on=k, how="left")
    assert not op.duplicated(["dataset", "model", "estimator", "claim", "estimand", "instance_set", "tau"]).any()
    # the operating point is the smallest grid budget whose verdict row meets condition (ii)
    chk = v[(v.tau != -1.0) & (v.cond_ii == True)].groupby(k).budget.min().rename("chk").reset_index()
    cmp_ = op[op.tau.notna()].merge(chk, on=k, how="left")
    ok = (cmp_.op_ii_budget == cmp_.chk) | (cmp_.op_ii_budget.isna() & cmp_.chk.isna())
    assert ok.all(), cmp_[~ok].head()
    op.to_csv(f"{OUT}/operating_points_tidy.csv", index=False)
    rows = []
    for f in sorted(glob.glob(f"{WORK}/prep/*_models.json")):
        ds = os.path.basename(f).split("_")[0]; j = json.load(open(f))
        for m in ("lr", "rf", "gb", "mlp"):
            rows.append(dict(dataset=ds, model=m, d=j["d"], n_train=j["n_train"], n_test=j["n_test"], pos_rate=j["pos_rate"],
                             test_auc=j[m]["auc"], test_acc=j[m]["acc"]))
    pd.DataFrame(rows).to_csv(f"{OUT}/model_level.csv", index=False)
    print("cells", cells, "rows", len(v), len(op), len(rows))


if __name__ == "__main__":
    main()
