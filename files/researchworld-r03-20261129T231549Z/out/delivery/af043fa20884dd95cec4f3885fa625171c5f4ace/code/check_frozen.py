"""Check that the 20-draw MTEB run reproduces the one-draw run on every row that does not depend on the draws.

Reads protocol_frozen.csv (one random draw) and protocol_rnd20.csv (20 random draws per fold, concatenated
seeds). Non-random rows must be identical; the first random draw must be identical to the one-draw random rows.
Writes the comparison to /hutian/work/results/check_frozen_vs_rnd20.txt.
"""

import numpy as np
import pandas as pd

RES = "/hutian/work/results"
KEY = ["seed", "fold", "selector", "k", "predictor", "hp", "model"]


def main():
    a = pd.read_csv(f"{RES}/protocol_frozen.csv")
    b = pd.read_csv(f"{RES}/protocol_rnd20.csv")
    is_rnd = lambda s: s.str.startswith("random")
    lines = []

    na = a[~is_rnd(a.selector)].sort_values(KEY).reset_index(drop=True)
    nb = b[~is_rnd(b.selector)].sort_values(KEY).reset_index(drop=True)
    lines.append(f"non-random rows: one-draw {len(na)}, 20-draw {len(nb)}")
    lines.append(f"keys identical: {na[KEY].equals(nb[KEY])}")
    for c in ["rmse_z", "spearman", "n_eval"]:
        same = np.array_equal(na[c].values, nb[c].values, equal_nan=True)
        lines.append(f"{c}: identical {same}, max abs diff {np.nanmax(np.abs(na[c].values - nb[c].values))}")

    ra = a[is_rnd(a.selector)].sort_values(KEY).reset_index(drop=True)
    rb = b[b.selector == "random"].sort_values(KEY).reset_index(drop=True)
    lines.append(f"random rows (draw 0): one-draw {len(ra)}, 20-draw {len(rb)}")
    lines.append(f"random draw 0 keys identical: {ra[KEY].equals(rb[KEY])}")
    lines.append(f"random draw 0 rmse_z identical: {np.array_equal(ra.rmse_z.values, rb.rmse_z.values, equal_nan=True)}")

    text = "\n".join(lines) + "\n"
    print(text, end="")
    with open(f"{RES}/check_frozen_vs_rnd20.txt", "w") as f:
        f.write(text)


if __name__ == "__main__":
    main()
