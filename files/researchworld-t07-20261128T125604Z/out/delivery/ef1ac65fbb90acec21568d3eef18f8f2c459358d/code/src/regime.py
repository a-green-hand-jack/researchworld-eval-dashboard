"""Regime evidence, within-top dose-response and near-duplicate check (preregistration revision 5, sections A-C; exploratory).
usage: python src/regime.py --results results
reads results/per_target.parquet (consolidated) and recomputes the sources' own nearest-neighbour distances from the data.
Writes regime_long.parquet, regime_bins.csv, regime_joint.csv, top_dose_response.csv, near_duplicate.csv.
"""
import argparse, os, sys
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import analyze as A
import contrasts as C
from data import BENCHES, load_bench, make_splits

KS = (50, 100)
CLASSES = {
    "unbiased design-based": ["ney/plain", "cf5/plain", "cf5/ridge-xf"],
    "deterministic source-fitted": ["srs/rslearn", "pub/lasso", "pub/metalite", "pub/pirt", "pub/dopt", "pub/anchor", "none/srcmean"],
    "coreset-fitted predictor": ["ney/ridge-diff", "ney/ridge-mb", "ney/irt-mb"],
}
CLS = {m: c for c, ms in CLASSES.items() for m in ms}
OLL = [b for b in BENCHES if b not in ("commonsense", "gsm", "legalbench", "math", "med_qa", "mmlu")]
MIX_METHODS = ["ney/plain", "cf5/ridge-xf", "ney/ridge-diff", "ney/ridge-mb", "srs/rslearn", "pub/lasso", "pub/metalite", "pub/pirt"]


def source_acc_range():
    rows = []
    for b in BENCHES:
        Y, names, info = load_bench(b)
        for sp in make_splits(b, Y, names):
            a = Y[sp["src"]].mean(1)
            rows.append(dict(bench=b, split=sp["split"], fold=sp["fold"], a_min=a.min(), a_max=a.max()))
    return pd.DataFrame(rows)


def load(res):
    T = pd.read_parquet(os.path.join(res, "per_target.parquet"))
    T = T[T["method"].isin(CLS) & T["k"].isin(KS)].copy()
    T["cls"] = T["method"].map(CLS)
    T["bias2_share"] = np.where(T["mse"] > 0, T["bias"] ** 2 / np.maximum(T["mse"], 1e-12), 0.0)
    # D_acc > 0 is outside the sources' accuracy range on either side: above_range = acc above the sources' maximum, below_range = below their minimum
    T["outside_range"] = T["D_acc"] > 0
    rng_ = source_acc_range()
    T = T.merge(rng_, on=["bench", "split", "fold"], how="left")
    T["above_range"] = T["true_acc"] > T["a_max"]
    T["below_range"] = T["true_acc"] < T["a_min"]
    return T


def source_nn(res_splits=("family", "size")):
    """Per split: the sources' own nearest-other-source Hamming distances (sources only; no target involved)."""
    rows = []
    for b in OLL:
        Y, names, info = load_bench(b)
        for sp in make_splits(b, Y, names):
            if not (sp["split"].startswith("family:") or sp["split"] == "size"):
                continue
            S = Y[sp["src"]].astype(np.float64)
            n = S.shape[1]
            d = (S @ (1 - S).T + (1 - S) @ S.T) / n
            np.fill_diagonal(d, np.inf)
            nn = d.min(1)
            rows.append(dict(bench=b, split=sp["split"], fold=sp["fold"], n_src=len(nn), q25=np.quantile(nn, .25), q50=np.quantile(nn, .5), q75=np.quantile(nn, .75)))
    return pd.DataFrame(rows)


def mixed(d, formula):
    import statsmodels.formula.api as smf
    r = smf.mixedlm(formula, d, groups=d["bench"]).fit(reml=True)
    ci = r.conf_int()
    return [dict(term=t, coef=r.params[t], se=r.bse[t], lo=ci.loc[t, 0], hi=ci.loc[t, 1]) for t in r.params.index if t not in ("Group Var",)], r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    a = ap.parse_args()
    res = a.results
    T = load(res)
    nmap = {b: load_bench(b)[2]["n"] for b in BENCHES}
    rng = np.random.default_rng(0)

    # A. long file for the regime figure, and bin counts / pooled ratios
    keep = ["bench", "split", "fold", "group", "t", "model", "k", "method", "cls", "true_acc", "D_nn", "D_acc", "above_range", "below_range", "log_ratio", "bias", "mse", "bias2_share"]
    T[keep].to_parquet(os.path.join(res, "regime_long.parquet"), compression="zstd", index=False)
    rows = []
    T["dacc_bin"] = pd.cut(T["D_acc"], [-1e-9, 0, 0.02, 0.05, 1.0], labels=["inside range", "above (0, 0.02]", "above (0.02, 0.05]", "above > 0.05"]).astype(object)
    T.loc[T["below_range"], "dacc_bin"] = "below range"
    for (m, k, bn), g in T.groupby(["method", "k", "dacc_bin"], observed=True):
        p = C.pool(g.rename(columns={"log_ratio": "lr"}), rng)
        rows.append(dict(method=m, cls=CLS[m], k=k, dacc_bin=bn, n_targets=g["lr"].notna().sum() if "lr" in g else g["log_ratio"].notna().sum(),
                         n_targets_all=len(g), n_bench=g["bench"].nunique(), mean_bias=g["bias"].mean(), mean_bias2_share=g["bias2_share"].mean(),
                         **({"ratio": np.exp(p["est"]), "ratio_lo": np.exp(p["lo"]), "ratio_hi": np.exp(p["hi"])} if p else {})))
    pd.DataFrame(rows).to_csv(os.path.join(res, "regime_bins.csv"), index=False)

    # A. which regressor carries the sign change (OLL benchmarks, all splits; benchmark random intercept)
    rows = []
    for m in MIX_METHODS:
        d = T[(T["method"] == m) & T["log_ratio"].notna() & T["bench"].isin(OLL) & (T["split"].isin(["random", "top", "size"]) | T["split"].str.startswith("family:"))].copy()
        d["lr"] = d["log_ratio"]; d["logk"] = np.log(d["k"]); d["logn"] = np.log(d["bench"].map(nmap))
        d["Dnn_c"] = (d["D_nn"] - d["D_nn"].mean()) / d["D_nn"].std()
        for tag, formula, sub in (("D_nn + D_acc", "lr ~ Dnn_c + D_acc + logk + logn", d), ("D_nn only (D_acc = 0 targets)", "lr ~ Dnn_c + logk + logn", d[d["D_acc"] == 0]),
                                  ("D_acc only", "lr ~ D_acc + logk + logn", d), ("D_nn only", "lr ~ Dnn_c + logk + logn", d)):
            try:
                cs, _ = mixed(sub, formula)
            except Exception as e:
                rows.append(dict(method=m, model=tag, error=str(e)[:150])); continue
            for c in cs:
                if c["term"] in ("Intercept",):
                    continue
                rows.append(dict(method=m, model=tag, n=len(sub), n_bench=sub["bench"].nunique(), **c))
    pd.DataFrame(rows).to_csv(os.path.join(res, "regime_joint.csv"), index=False)

    # B. within-top dose-response (top split, all 13 benchmarks)
    rows = []
    for m in MIX_METHODS:
        d = T[(T["method"] == m) & (T["split"] == "top") & T["log_ratio"].notna()].copy()
        d["lr"] = d["log_ratio"]; d["logk"] = np.log(d["k"]); d["logn"] = np.log(d["bench"].map(nmap))
        d["rank_in_top"] = d.groupby(["bench", "k"])["true_acc"].rank(pct=True)
        for tag, formula in (("D_acc", "lr ~ D_acc + logk + logn"), ("rank_in_top", "lr ~ rank_in_top + logk + logn")):
            try:
                cs, _ = mixed(d, formula)
            except Exception as e:
                rows.append(dict(method=m, model=tag, error=str(e)[:150])); continue
            for c in cs:
                if c["term"] != "Intercept":
                    rows.append(dict(method=m, model=tag, n=len(d), n_bench=d["bench"].nunique(), frac_above_range=d["above_range"].mean(), **c))
        # pooled ratio by quartile of rank_in_top (descriptive)
        d["q"] = pd.cut(d["rank_in_top"], [0, .25, .5, .75, 1.0], labels=["Q1 (lowest)", "Q2", "Q3", "Q4 (highest)"])
        for (q, k), g in d.groupby(["q", "k"], observed=True):
            p = C.pool(g, rng)
            if p:
                rows.append(dict(method=m, model="rank quartile", term=str(q), k=k, n=len(g), n_bench=g["bench"].nunique(), frac_above_range=g["above_range"].mean(),
                                 coef=p["est"], lo=p["lo"], hi=p["hi"], se=p["se"]))
    pd.DataFrame(rows).to_csv(os.path.join(res, "top_dose_response.csv"), index=False)

    # C. near-duplicate check on family / size
    nn = source_nn()
    nn.to_csv(os.path.join(res, "source_nn_distance.csv"), index=False)
    rows = []
    for m in ["ney/plain", "cf5/ridge-xf", "ney/ridge-diff", "ney/ridge-mb", "srs/rslearn", "pub/lasso", "pub/metalite", "pub/pirt"]:
        d = T[(T["method"] == m) & (T["group"].isin(["family", "size"])) & T["bench"].isin(OLL)].merge(nn, on=["bench", "split", "fold"], how="left")
        d["lr"] = d["log_ratio"]
        d["bin"] = np.where(d["D_nn"] < d["q25"], "< q25 (near-duplicate level)", np.where(d["D_nn"] <= d["q75"], "q25-q75", "> q75"))
        for gname, sub in (("all", d), ("drop near-duplicate level", d[d["D_nn"] >= d["q25"]]), *[(b, d[d["bin"] == b]) for b in sorted(d["bin"].unique())]):
            for (grp, k), g in sub.groupby(["group", "k"]):
                p = C.pool(g, rng)
                rows.append(dict(method=m, group=grp, k=k, subset=gname, n_targets=int(g["lr"].notna().sum()), n_bench=g["bench"].nunique(),
                                 **({"ratio": np.exp(p["est"]), "ratio_lo": np.exp(p["lo"]), "ratio_hi": np.exp(p["hi"])} if p else {})))
    pd.DataFrame(rows).to_csv(os.path.join(res, "near_duplicate.csv"), index=False)
    print("written")


if __name__ == "__main__":
    main()
