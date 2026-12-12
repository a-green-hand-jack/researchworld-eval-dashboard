"""Build model x task matrix from long MTEB table: test split (fallback none), mean over hf_subsets,
one revision per model (the one with most tasks; ties -> lexicographically last)."""
import sys, pandas as pd
inp, out = sys.argv[1], sys.argv[2]
df = pd.read_parquet(inp)
df = df[df.split == "test"]
cnt = df.groupby(["model", "revision"]).task.nunique().reset_index(name="n").sort_values(["model", "n", "revision"])
best = cnt.groupby("model").tail(1)[["model", "revision"]]
df = df.merge(best, on=["model", "revision"])
M = df.groupby(["model", "task"]).main_score.mean().unstack("task")
M.to_parquet(out)
print(M.shape, M.notna().mean().mean())
