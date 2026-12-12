"""Table 1 data: per file, models x items found, accuracy spread, duplicates, name alignment."""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import data
rows = []
for b in data.ALL:
    Y0, names0 = data.load(b, dedupe=False)
    Y, names = data.load(b)
    M, N = Y.shape
    acc = Y.mean(1)
    item = Y.mean(0)
    rows.append(dict(
        benchmark=b, suite="OpenLLM" if b in data.OPENLLM else "HELM", models_raw=Y0.shape[0], models=M, items=N,
        names_found=names is not None, 
        acc_min=acc.min(), acc_median=np.median(acc), acc_max=acc.max(), acc_sd=acc.std(),
        item_mean_difficulty=item.mean(), items_all_correct=int((item == 1).sum()), items_all_wrong=int((item == 0).sum()),
        identical_rows_after_dedupe=M - len({r.tobytes() for r in Y}),
        n_cap_N_over_4=N // 4))
df = pd.DataFrame(rows)
os.makedirs("results", exist_ok=True)
df.to_csv("results/data_table.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(df.round(3).to_string())
