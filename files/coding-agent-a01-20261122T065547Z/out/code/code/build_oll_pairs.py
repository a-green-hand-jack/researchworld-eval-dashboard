"""Observed per-benchmark score gains of fine-tuned OLL models over their listed base model (descriptive calibration of g).
python -I build_oll_pairs.py raw_oll/contents.parquet data"""
import sys, os
import numpy as np, pandas as pd
contents, out = sys.argv[1:3]
df = pd.read_parquet(contents)
cols = ['IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO']
df = df.sort_values('Average ⬆️', ascending=False).drop_duplicates('fullname').set_index('fullname')
ft = df[df['Type'].str.contains('fine-tuned') & (df['Base Model'] != df.index) & df['Base Model'].isin(df.index) & (~df['Merged'])]
rows = []
for name, r in ft.iterrows():
    b = df.loc[r['Base Model']]
    row = dict(model=name, base=r['Base Model'])
    for c in cols:
        row[c] = r[c] - b[c]
    rows.append(row)
P = pd.DataFrame(rows)
P.to_csv(os.path.join(out, 'oll_finetune_gains.csv'), index=False)
print(len(P), 'fine-tune/base pairs (non-merged, base present on the board)')
