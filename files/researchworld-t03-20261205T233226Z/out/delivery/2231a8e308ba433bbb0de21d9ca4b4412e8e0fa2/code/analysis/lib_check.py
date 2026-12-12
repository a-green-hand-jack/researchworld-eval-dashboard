"""Library check (DESIGN 7.3, E0(d')): kernel_paired (ks) vs shap.KernelExplainer (lib) at the library default budget j=0 (and j=-1, +1), population instances.
usage: lib_check.py -> results/lib_check.csv. Pass (fixed in DESIGN 7.3, German only): for top1, top3set, sign: |mean r(ks) - mean r(lib)| <= 0.05 AND equal tau=0.9 label."""
import os
import pandas as pd

OUT = os.path.join(os.path.dirname(__file__), "..", "results")


def main():
    v = pd.read_csv(f"{OUT}/verdicts.csv")
    v = v[(v.set == "pop") & (v.tau == 0.9) & v.claim.isin(["top1", "top3set", "sign"]) & v.b_idx.isin([5, 6, 7])]
    a = v[v.est == "ks"].set_index(["dataset", "model", "claim", "b_idx"]); b = v[v.est == "lib"].set_index(["dataset", "model", "claim", "b_idx"])
    j = a.join(b, lsuffix="_ks", rsuffix="_lib", how="inner")
    out = pd.DataFrame(dict(budget=j.m_nominal_ks, mean_ks=j.mean_ks, mean_lib=j.mean_lib, diff=j.mean_ks - j.mean_lib,
                            share_ks=j.share_ks, share_lib=j.share_lib, label_ks=j.label_ks, label_lib=j.label_lib,
                            n_repeats_lib=100 * ((j.index.get_level_values("dataset") == "german")) + 20 * (j.index.get_level_values("dataset") != "german"),
                            lib_exact_enumeration=j.m_nominal_ks >= 2 ** j.index.get_level_values("dataset").map({"german": 20, "pima": 8, "acs": 10}) - 2))
    out["pass_diff_le_0.05"] = out["diff"].abs() <= 0.05
    out["pass_same_label"] = out.label_ks == out.label_lib
    out["pass"] = out["pass_diff_le_0.05"] & out["pass_same_label"]
    out.reset_index().to_csv(f"{OUT}/lib_check.csv", index=False)
    g = out.reset_index().query("b_idx == 6 and dataset == 'german'")
    print(g[["model", "claim", "mean_ks", "mean_lib", "diff", "label_ks", "label_lib", "pass"]].round(3).to_string())


if __name__ == "__main__":
    main()
