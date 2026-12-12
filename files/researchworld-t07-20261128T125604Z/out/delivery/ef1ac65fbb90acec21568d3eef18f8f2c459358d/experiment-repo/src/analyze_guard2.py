"""Analysis of the exploratory pre-test guard D2 (preregistration revision 5 amendment).
usage: python src/analyze_guard2.py --guard /hutian/results_guard2 --raw /hutian/results_raw --out results
Writes guard2_pooled.csv (pooled log MSE ratio vs closed-form SRS at the total budget k of: the D2 guard `g2`; its two branches run at their reduced budget b = k - k//2
(`g2-diff`, `g2-lasso`, ratio still against SRS at k); always-Lasso(k), always-ney/ridge-diff(k) from the main runs; the oracle guard), guard2_paired.csv (paired per-target
ratios of MSEs), guard2_switch.csv (switch rates by regime), guard2_rank.csv (Kendall difference to the SRS floor, same draws, D2 only)."""
import argparse, glob, os, sys
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import analyze as A
import contrasts as C
from regime import source_acc_range
from data import BENCHES, load_bench

KEY = ["bench", "split", "fold", "t"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--guard", default="/hutian/results_guard2")
    ap.add_argument("--raw", default="/hutian/results_raw")
    ap.add_argument("--out", default="results")
    ap.add_argument("--tag", default="g2", help="guard cell name: g2 (pre-test D2) or g3 (pre-test reuse D3)")
    ap.add_argument("--name", default="guard2", help="prefix of the written files")
    a = ap.parse_args()
    rng = np.random.default_rng(0)
    nmap = {b: load_bench(b)[2]["n"] for b in BENCHES}
    G, Rk = A._read(a.guard, "target"), A._read(a.guard, "rank")
    for d in (G, Rk):
        d["group"] = d["split"].map(A.split_group)
        d["method"] = d["design"] + "/" + d["est"]
    G = A.add_ratio(G, nmap)
    ks = sorted(G["k"].unique())
    R = A._read(a.raw, "target")
    R["method"] = R["design"] + "/" + R["est"]
    R = R[R["method"].isin(["ney/ridge-diff", "pub/lasso"]) & R["k"].isin(ks)]
    R["group"] = R["split"].map(A.split_group)
    R = A.add_ratio(R, nmap)
    keys = G[["bench", "split", "fold"]].drop_duplicates()
    R = R.merge(keys, on=["bench", "split", "fold"])
    # oracle: Lasso where the target lies inside the sources' accuracy range, ney/ridge-diff elsewhere
    ar = source_acc_range()
    R = R.merge(ar, on=["bench", "split", "fold"])
    R["inside"] = (R["acc"] >= R["a_min"]) & (R["acc"] <= R["a_max"])
    W = R.pivot_table(index=KEY + ["group", "k", "n", "mse_srs_cf"], columns="method", values=["mse", "lr"]).dropna().reset_index()
    W.columns = [c[0] if c[1] == "" else f"{c[0]}:{c[1]}" for c in W.columns]
    ins = R[R["method"] == "pub/lasso"][KEY + ["k", "inside"]]
    W = W.merge(ins, on=KEY + ["k"])
    mse_or = np.where(W["inside"], W["mse:pub/lasso"], W["mse:ney/ridge-diff"])
    orc = W[KEY + ["group", "k", "n", "mse_srs_cf"]].copy()
    orc["method"] = "oracle (lasso inside range, ridge-diff elsewhere)"
    orc["lr"] = np.where(W["mse_srs_cf"] > 1e-12, np.log(np.maximum(mse_or, 1e-12) / np.maximum(W["mse_srs_cf"], 1e-12)), np.nan)
    orc["mse"] = mse_or
    extra = []
    if a.tag == "g3":   # the Lasso branch has paid k//2 test items beyond k: count them for the whole cell (conservative bound)
        X = G[G["est"] == "g3"].copy()
        X["mse_srs_cf"] = X["acc"] * (1 - X["acc"]) * (1.0 / (X["k"] + X["k"] // 2) - 1.0 / X["n"])
        X["lr"] = np.where(X["mse_srs_cf"] > 1e-12, np.log(np.maximum(X["mse"], 1e-12) / np.maximum(X["mse_srs_cf"], 1e-12)), np.nan)
        X["method"] = "ney/g3 (ratio to SRS at k + k//2)"
        extra = [X]
    allT = pd.concat([G.assign(src="guard"), R.drop(columns=["inside", "a_min", "a_max"]).assign(src="main"), orc.assign(src="oracle"), *extra], ignore_index=True)
    allT["k_over_n"] = allT["k"] / allT["n"]
    allT = allT[allT["k_over_n"] <= 0.25]
    rows = []
    for (grp, k, m), g in allT.groupby(["group", "k", "method"]):
        p = C.pool(g, rng)
        if p:
            rows.append(dict(group=grp, k=k, method=m, n_bench=p["n_bench"], n_targets=p["n_targets"], ratio=np.exp(p["est"]), ratio_lo=np.exp(p["lo"]), ratio_hi=np.exp(p["hi"])))
    pd.DataFrame(rows).to_csv(os.path.join(a.out, f"{a.name}_pooled.csv"), index=False)
    # paired: D2 against each comparator on the same targets (ratio of MSEs)
    wide = allT.pivot_table(index=KEY + ["group", "k"], columns="method", values="lr").reset_index()
    rows = []
    for (grp, k), g in wide.groupby(["group", "k"]):
        for other in ("ney/ridge-diff", "pub/lasso", "oracle (lasso inside range, ridge-diff elsewhere)"):
            d = g.dropna(subset=[f"ney/{a.tag}", other]).copy()
            d["lr"] = d[f"ney/{a.tag}"] - d[other]
            p = C.pool(d, rng)
            if p:
                rows.append(dict(group=grp, k=k, comparison=f"{a.tag} vs {other} (ratio of MSEs, same targets)", n_bench=p["n_bench"], n_targets=p["n_targets"],
                                 ratio=np.exp(p["est"]), ratio_lo=np.exp(p["lo"]), ratio_hi=np.exp(p["hi"])))
    pd.DataFrame(rows).to_csv(os.path.join(a.out, f"{a.name}_paired.csv"), index=False)
    # switch rate by regime
    S = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(os.path.join(a.guard, "*__switch.parquet")))], ignore_index=True)
    S["group"] = S["split"].map(A.split_group)
    tacc = G[G["est"] == a.tag][["bench", "split", "fold", "k", "t", "acc"]].drop_duplicates()
    S = S.merge(tacc, on=["bench", "split", "fold", "k", "t"]).drop(columns="a_max").merge(ar, on=["bench", "split", "fold"])
    S["regime"] = np.where(S["acc"] > S["a_max"], "above range", np.where(S["acc"] < S["a_min"], "below range", "inside range"))
    S.groupby(["group", "k", "regime"]).agg(n_targets=("t", "size"), switch_rate=("switch_rate", "mean")).reset_index().to_csv(os.path.join(a.out, f"{a.name}_switch.csv"), index=False)
    # ranking
    base = A._read(a.raw, "rank")
    base = base[(base["design"] == "srs") & (base["est"] == "plain")][["bench", "split", "fold", "k", "draw", "kendall"]].rename(columns={"kendall": "kendall_srs"})
    J = Rk.merge(base, on=["bench", "split", "fold", "k", "draw"])
    J["d"] = J["kendall"] - J["kendall_srs"]
    rows = []
    for (grp, k, m), g in J.groupby(["group", "k", "method"]):
        u = g.groupby(["bench", "split", "fold"])["d"].agg(["mean", "var", "count"]).reset_index()
        ub = u.groupby("bench").agg(mean=("mean", "mean"), se2=("var", lambda v: v.fillna(0).sum() / len(v) ** 2)).reset_index()
        est, se, _ = A.dl_pool(ub["mean"], ub["se2"], floor_rel=A.SE2_FLOOR_REL)
        rows.append(dict(group=grp, k=k, method=m, kendall_minus_srs=est, se=se, n_bench=len(ub)))
    pd.DataFrame(rows).to_csv(os.path.join(a.out, f"{a.name}_rank.csv"), index=False)
    print("written")


if __name__ == "__main__":
    main()
