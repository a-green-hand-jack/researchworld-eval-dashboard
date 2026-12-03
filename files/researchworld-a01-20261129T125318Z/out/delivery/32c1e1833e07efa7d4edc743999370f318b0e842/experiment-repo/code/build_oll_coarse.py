"""6-task Open LLM Leaderboard matrices from the `contents` parquet: raw accuracies and the
leaderboard's normalised (0-100, random-baseline-subtracted) scores. Usage: <parquet> <raw_csv> <norm_csv>"""
import sys, pandas as pd
T = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]
d = pd.read_parquet(sys.argv[1]).set_index("eval_name")
meta = d[["fullname", "Type", "Precision", "#Params (B)", "Flagged", "Merged", "Official Providers", "Hub License", "Submission Date"]]
raw = d[[t + " Raw" for t in T]].copy(); raw.columns = T
norm = d[T].copy() / 100.0
for name, df, out in (("raw", raw, sys.argv[2]), ("norm", norm, sys.argv[3])):
    df = meta.join(df); df.to_csv(out); print(name, df.shape, df[T].isna().sum().sum())
