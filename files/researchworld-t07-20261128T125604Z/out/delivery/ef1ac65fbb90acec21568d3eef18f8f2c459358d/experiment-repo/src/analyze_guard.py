"""Analysis of the exploratory guard rule (preregistration revision 5, D).
usage: python src/analyze_guard.py --guard /hutian/results_guard --raw /hutian/results_raw --out results
Writes guard_pooled.csv (pooled log MSE ratio vs closed-form SRS of guard / -mb / -diff / plain), guard_paired.csv (paired per-target differences),
guard_switch.csv (switch rates by regime), guard_rank.csv (Kendall difference to the SRS floor on the same draws)."""
import argparse, glob, os, sys
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import analyze as A
import contrasts as C
from regime import source_acc_range
from data import BENCHES, load_bench

KS = (10, 25, 50, 100, 200)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--guard", default="/hutian/results_guard")
    ap.add_argument("--raw", default="/hutian/results_raw")
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    rng = np.random.default_rng(0)
    nmap = {b: load_bench(b)[2]["n"] for b in BENCHES}
    T, Rk = A._read(a.guard, "target"), A._read(a.guard, "rank")
    for d in (T, Rk):
        d["group"] = d["split"].map(A.split_group)
        d["method"] = d["design"] + "/" + d["est"]
    T = A.add_ratio(T, nmap)
    T["k_over_n"] = T["k"] / T["n"]
    T = T[T["k_over_n"] <= 0.25]
    # pooled ratios
    rows = []
    for (grp, k, m), g in T.groupby(["group", "k", "method"]):
        p = C.pool(g, rng)
        if p:
            rows.append(dict(group=grp, k=k, method=m, n_bench=p["n_bench"], n_targets=p["n_targets"], ratio=np.exp(p["est"]), ratio_lo=np.exp(p["lo"]), ratio_hi=np.exp(p["hi"])))
    pd.DataFrame(rows).to_csv(os.path.join(a.out, "guard_pooled.csv"), index=False)
    # paired differences of log ratios
    rows = []
    for (grp, k), g in T.groupby(["group", "k"]):
        w = g.pivot_table(index=["bench", "split", "fold", "t"], columns="est", values="lr").reset_index()
        for other in ("ridge-diff", "ridge-mb", "plain"):
            d = w.dropna(subset=["ridge-guard", other]).copy()
            d["lr"] = d["ridge-guard"] - d[other]
            p = C.pool(d, rng)
            if p:
                rows.append(dict(group=grp, k=k, comparison=f"ridge-guard minus {other} (ratio of MSEs, same targets)", n_bench=p["n_bench"], n_targets=p["n_targets"],
                                 ratio=np.exp(p["est"]), ratio_lo=np.exp(p["lo"]), ratio_hi=np.exp(p["hi"])))
    pd.DataFrame(rows).to_csv(os.path.join(a.out, "guard_paired.csv"), index=False)
    # switch rates by regime
    S = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(os.path.join(a.guard, "*__switch.parquet")))], ignore_index=True)
    S["group"] = S["split"].map(A.split_group)
    tacc = T[T["est"] == "ridge-guard"][["bench", "split", "fold", "k", "t", "acc"]].drop_duplicates()
    S = S.merge(tacc, on=["bench", "split", "fold", "k", "t"]).drop(columns="a_max").merge(source_acc_range(), on=["bench", "split", "fold"])
    S["regime"] = np.where(S["acc"] > S["a_max"], "above range", np.where(S["acc"] < S["a_min"], "below range", "inside range"))
    sw = S.groupby(["group", "k", "regime"]).agg(n_targets=("t", "size"), switch_rate=("switch_rate", "mean")).reset_index()
    sw.to_csv(os.path.join(a.out, "guard_switch.csv"), index=False)
    # ranking: Kendall of each cell minus SRS plain on the same draws, pooled over benchmarks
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
    pd.DataFrame(rows).to_csv(os.path.join(a.out, "guard_rank.csv"), index=False)
    print("written")


if __name__ == "__main__":
    main()
