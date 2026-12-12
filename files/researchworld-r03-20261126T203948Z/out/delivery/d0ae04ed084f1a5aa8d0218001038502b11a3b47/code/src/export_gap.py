"""results/gap_attribution.csv from the gap-attribution JSON files. usage: python -m src.export_gap OUT.csv GAP.json [...]
kind=parametric_bootstrap: rows simulated from the rank-r PPCA fit of the base matrix on its mask (correctly specified, i.i.d. rows): B-A there is pure finite-sample estimation optimism, C-B pure noise. A = in-sample psi mean (history floor), B = random-row held-out error, C = family-grouped held-out error, at the listed k (whole-history, no test fold)."""
import sys, json
import pandas as pd

rows = []
for f in sys.argv[2:]:
    d = json.load(open(f))
    for i, k in enumerate(d['ks']):
        rows.append(dict(matrix=d['matrix'], kind='parametric_bootstrap' if d['matrix'].startswith('sim') else 'real', rank=d['rank'], k=k, A_insample_psi=d['A_insample_psi'], B_random_rows=d['B_random_rows'][i], B_sd_over_seeds=d['B_random_rows_sd_over_seeds'][i],
                         C_family_grouped=d['C_family_grouped'][i], C_sd_over_seeds=d['C_family_grouped_sd_over_seeds'][i],
                         heldout_row_optimism_BminusA=d['B_random_rows'][i] - d['A_insample_psi'], family_shift_CminusB=d['C_family_grouped'][i] - d['B_random_rows'][i]))
pd.DataFrame(rows).to_csv(sys.argv[1], index=False); print(pd.DataFrame(rows).round(3).to_string())
