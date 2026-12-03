"""Summary of the rank sensitivity (h2_rank_sensitivity.py): S1 and S2 at r = 3 and r = 5 beside the family's r = 8.

Same paired comparisons as h2_family_summary.py (per model, mean over seeds; reference = mean over the 100 random draws,
or facility, of the same fold and predictor; model-level percentile bootstrap, the same draws). This is a robustness
check, not a Holm family: a claim survives the rank if its CI lies on the same side of 0 at r = 3 and at r = 5 as at
r = 8. S1 is compared with random at k = 1, 2, 3 (H2a); S2 with random and with facility at k = 8, 12, 20 (H2b, H2b').

Writes /hutian/work/results/h2_rsens_summary.txt.
Usage: python3 h2_rank_sensitivity_summary.py
"""

import glob

import numpy as np
import pandas as pd

from h2_family_summary import B, K_A, PREDS, RES, compare, load

SEL_RANKS = {"S1": "r = 8 (family)", "S1_r5": "r = 5", "S1_r3": "r = 3"}
S2_RANKS = {"S2": "r = 8 (family)", "S2_r5": "r = 5", "S2_r3": "r = 3"}
K_B = (8, 12, 20)


def load_rsens():
    df = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{RES}/h2_rsens_s[0-9]*.csv"))], ignore_index=True)
    df["selector_name"] = df.selector
    return df


def main():
    df = pd.concat([load(), load_rsens()], ignore_index=True)
    n = df.model.nunique()
    idx = np.random.default_rng(12345).integers(0, n, size=(B, n))
    seeds = sorted(int(s) for s in df.seed.unique())
    lines = [f"Rank sensitivity: seeds {seeds}, {n} models, fa/ridge/knn, 100 random draws per fold",
             "Robustness check, not a Holm family. Negative = selector better than its reference."]
    rows = []
    for sels, ks, ref in [(SEL_RANKS, K_A, "random"), (S2_RANKS, K_B, "random"), (S2_RANKS, K_B, "facility")]:
        for sel, label in sels.items():
            for pred in PREDS:
                for k in ks:
                    c = compare(df, sel, ref, pred, k, idx)
                    rows.append(dict(selector=sel.split("_")[0], rank=label, reference=ref, predictor=pred, k=k,
                                     mean_diff=c["mean_diff"], ci_lo=c["ci_lo"], ci_hi=c["ci_hi"],
                                     p_one_sided=c["p_one_sided"]))
    out = pd.DataFrame(rows)
    out.to_csv(f"{RES}/h2_rsens_summary.csv", index=False)
    lines.append(out.round(4).to_string(index=False))
    text = "\n".join(lines) + "\n"
    print(text, end="")
    with open(f"{RES}/h2_rsens_summary.txt", "w") as f:
        f.write(text)


if __name__ == "__main__":
    main()
