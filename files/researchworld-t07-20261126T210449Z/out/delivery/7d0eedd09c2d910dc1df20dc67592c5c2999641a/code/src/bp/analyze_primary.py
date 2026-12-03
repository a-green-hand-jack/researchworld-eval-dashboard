"""K0 / K0b / K3 / K5 summaries from cells.parquet (per fold x test model x budget x method metrics).

usage: python -m bp.analyze_primary CELLS_DIR OUT_DIR
"""
import sys, os
import numpy as np
import pandas as pd
from .boot import FamBoot

NICE = {
    "rand_mean": "Random sample mean", "ppi_s": "Difference est. (raw source accuracy)", "reg_s": "Regression (source solve rate)",
    "reg_sf": "Regression (solve rate + frontier solve rate)", "reg_pca5": "Regression (5 source PCs)",
    "post_s": "Post-stratified (solve rate)", "post_iso_s": "Post-stratified + isotonic",
    "pre_s": "Stratified design (solve rate)", "pre_iso_s": "Stratified design + isotonic",
    "pre_sf": "Stratified design (frontier solve rate)", "pre_iso_sf": "Stratified design + isotonic (frontier)",
    "anchor": "Anchor points", "irt_rand": "IRT (random items)", "irt_aipw": "IRT + residual correction", "tiny": "Anchors + IRT",
}


def add_regime(c):
    f = c.fold.str.replace(r"_\d+$", "", regex=True)
    c = c.assign(regime=f.where(~f.isin(["r1_10", "r1_5", "r1_20"]), c.fold))
    c.loc[c.fold.str.startswith("r2_"), "regime"] = "r2"
    return c


def load(cells_dir):
    c = pd.read_parquet(f"{cells_dir}/cells.parquet")
    fi = pd.read_parquet(f"{cells_dir}/folds.parquet")
    c = add_regime(c).merge(fi[["bench", "fold", "src_max_acc", "n_sources"]], on=["bench", "fold"], how="left")
    c["margin_pts"] = (c.truth - c.src_max_acc) * 100
    # r2_9 is the same hold-out as r1_10: drop the duplicate
    c = c[~((c.fold == "r2_9") & (c.regime == "r2"))]
    for k in ("mae", "mse", "bias"):
        c[k + "_pts"] = c[k] * 100 if k != "mse" else c[k] * 1e4
    c["var_pts"] = c["var"] * 1e4
    return c


def paired(c, fb, regime_mask, n, methods, ref="rand_mean", B=2000):
    """Per benchmark and pooled: MAE, ratio to ref and paired difference with family-cluster CIs."""
    rows = []
    sub = c[regime_mask & (c.n == n)]
    if sub.empty:
        return pd.DataFrame()
    pv = sub.pivot_table(index=["bench", "fold", "model", "family"], columns="method", values="mae_pts").reset_index()
    for m in methods:
        pv["d_" + m] = pv[m] - pv[ref]
    ref_stat = fb.wmean_by_bench(pv, ref)
    benches = sorted(pv.bench.unique())
    for m in methods:
        mm = fb.wmean_by_bench(pv, m)
        dd = fb.wmean_by_bench(pv, "d_" + m)
        ratio = mm / ref_stat
        for j, b in enumerate(benches):
            rows.append(dict(bench=b, method=m, n=n, mae=mm[0, j], mae_lo=np.percentile(mm[1:, j], 2.5), mae_hi=np.percentile(mm[1:, j], 97.5),
                             diff=dd[0, j], diff_lo=np.percentile(dd[1:, j], 2.5), diff_hi=np.percentile(dd[1:, j], 97.5),
                             ratio=ratio[0, j], ratio_lo=np.percentile(ratio[1:, j], 2.5), ratio_hi=np.percentile(ratio[1:, j], 97.5),
                             n_models=int((pv.bench == b).sum()), n_orgs=int(pv[pv.bench == b].family.nunique()), n_boot=B))
        pooled_d = dd.mean(1); pooled_r = ratio.mean(1); pooled_m = mm.mean(1)
        rows.append(dict(bench="ALL (equal weight)", method=m, n=n, mae=pooled_m[0], mae_lo=np.percentile(pooled_m[1:], 2.5), mae_hi=np.percentile(pooled_m[1:], 97.5),
                         diff=pooled_d[0], diff_lo=np.percentile(pooled_d[1:], 2.5), diff_hi=np.percentile(pooled_d[1:], 97.5),
                         ratio=pooled_r[0], ratio_lo=np.percentile(pooled_r[1:], 2.5), ratio_hi=np.percentile(pooled_r[1:], 97.5),
                         n_models=int(len(pv)), n_orgs=int(pv.family.nunique()), n_boot=B))
    out = pd.DataFrame(rows)
    return out


def main(cells_dir, out):
    os.makedirs(out, exist_ok=True)
    c = load(cells_dir)
    fb = FamBoot(c.family.unique(), B=2000, seed=1)
    methods = [m for m in NICE if m != "rand_mean" and m in c.method.unique()]
    allr = []
    # regimes: r1_10 (primary), r0, r1_5, r1_20, r2 blocks, controls
    def run(label, mask):
        for n in sorted(c.n.unique()):
            t = paired(c, fb, mask, n, methods)
            t["regime"] = label
            allr.append(t)
    run("R1 top-10%", c.fold == "r1_10")
    run("R0 random", c.regime == "r0")
    run("R1 top-5%", c.fold == "r1_5")
    run("R1 top-20%", c.fold == "r1_20")
    run("R3 organisation hold-out", c.regime == "r3")
    run("Control: bottom-10% (r2_0)", c.fold == "r2_0")
    run("Control: mid-block (r2_4)", c.fold == "r2_4")
    run("Control: mid-block (r2_5)", c.fold == "r2_5")
    run("Control: top-10%, weakest-50% sources", c.fold == "thin_top")
    run("Control: random hold-out, half sources", c.regime == "thin_rand")
    pd.concat(allr).to_csv(f"{out}/paired_vs_random_orgonly.csv", index=False)
    print("paired done", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
