"""Build the MTEB models x tasks score matrix from the extracted long table, by rules that use
only task/model names, split names, subset counts and the missingness pattern (never the scores)."""
import numpy as np, pandas as pd, json

D = "/hutian/data/derived/"
SPLIT_PRI = {"test": 0, "validation": 1, "dev": 2}


def build_matrix(long_path=D + "mteb_long.parquet"):
    d = pd.read_parquet(long_path)
    d = d[d.split.isin(SPLIT_PRI) & ~d.task.str.contains("SpeedTask")].copy()
    # canonical split per task: most models, ties by priority test>validation>dev
    cnt = d.groupby(["task", "split"]).model_dir.nunique().rename("n").reset_index()
    cnt["pri"] = cnt.split.map(SPLIT_PRI)
    canon = cnt.sort_values(["task", "n", "pri"], ascending=[True, False, True]).drop_duplicates("task").set_index("task").split
    d = d[d.split == d.task.map(canon)]
    # modal number of hf subsets per task; other values (partial-language runs) -> missing
    mode = d.groupby("task").n_subsets.agg(lambda x: x.value_counts().index[0])
    d = d[d.n_subsets == d.task.map(mode)]
    # one revision per model dir: the one with most tasks (ties: lexicographically last revision string)
    nt = d.groupby(["model_dir", "revision"]).task.nunique().rename("nt").reset_index()
    best = nt.sort_values(["model_dir", "nt", "revision"], ascending=[True, False, False]).drop_duplicates("model_dir")
    d = d.merge(best[["model_dir", "revision"]], on=["model_dir", "revision"])
    d = d.drop_duplicates(["model_dir", "task"])
    X = d.pivot(index="model_dir", columns="task", values="main_score")
    T = d.pivot(index="model_dir", columns="task", values="eval_time").reindex_like(X)
    SD = d.pivot(index="model_dir", columns="task", values="rep_sd").reindex_like(X)
    return X, T, SD, canon


def peel(mask, min_frac=1.0):
    """Greedy peel of a boolean observed mask (models x tasks): repeatedly drop the row or column with the
    lowest observed fraction (ties: the column) until the block is complete (fraction >= min_frac).
    Returns the trajectory [(n_rows, n_cols, observed_fraction)] and the kept index arrays at each step."""
    r = np.arange(mask.shape[0]); c = np.arange(mask.shape[1]); m = mask.astype(float)
    traj = []
    while True:
        sub = m[np.ix_(r, c)]
        frac = sub.mean()
        traj.append((len(r), len(c), frac, r.copy(), c.copy()))
        if frac >= min_frac or len(r) < 3 or len(c) < 3:
            break
        rf, cf = sub.mean(1), sub.mean(0)
        if cf.min() <= rf.min():
            c = np.delete(c, cf.argmin())
        else:
            r = np.delete(r, rf.argmin())
    return traj


if __name__ == "__main__":
    X, T, SD, canon = build_matrix()
    print(X.shape, X.notna().mean().mean())
    obs = X.notna().values
    tr = peel(obs)
    for n, (a, b, f, _, _) in enumerate(tr):
        if n % 100 == 0 or n == len(tr) - 1:
            print(n, a, b, round(f, 3))
    best = max(tr, key=lambda t: t[0] * t[1] if t[2] >= 1 else 0)
    print("complete block", best[0], best[1])
