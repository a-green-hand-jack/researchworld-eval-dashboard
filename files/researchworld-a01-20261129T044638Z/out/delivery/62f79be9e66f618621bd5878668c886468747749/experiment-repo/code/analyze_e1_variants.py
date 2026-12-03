"""E1 slice sensitivity: rule ordering of median free-cap depth on olb_norm_all / olb_raw vs the main olb_norm slice.
Usage: analyze_e1_variants.py SUMMARY_DIR   (reads e1_price_table{,_common}.csv and e1_variants/e1_price_table{,_common}.csv; writes e1_variants/slice_agreement.csv)"""
import sys, pandas as pd
from scipy.stats import kendalltau, spearmanr
sd = sys.argv[1]; rows = []
for suf, mode in (("", "own"), ("_common", "common")):
    main = pd.read_csv(f"{sd}/e1_price_table{suf}.csv"); var = pd.read_csv(f"{sd}/e1_variants/e1_price_table{suf}.csv")
    a = main[main.board == "olb_norm"].set_index("rule")
    for b in var.board.unique():
        v = var[var.board == b].set_index("rule").reindex(a.index)
        for col in ("depth_free_med", "K_free_med", "targeting_mult_med"):
            rows.append(dict(mode=mode, variant=b, quantity=col, kendall_tau=kendalltau(a[col], v[col])[0], spearman=spearmanr(a[col], v[col])[0],
                             cheapest_main=a[col].idxmin(), cheapest_variant=v[col].idxmin(), dearest_main=a[col].idxmax(), dearest_variant=v[col].idxmax()))
pd.DataFrame(rows).to_csv(f"{sd}/e1_variants/slice_agreement.csv", index=False)
print(pd.DataFrame(rows).round(3).to_string())
