"""Pre-stated Q3 test on the test boards (results/q3_test_boards.csv) with the margin of results/margin.json.
Writes results/q3_test.json and results/q3_test.md."""
import json
import numpy as np, pandas as pd

m = json.load(open("results/margin.json"))["margin"]
d = pd.read_csv("results/q3_test_boards.csv")
d = d[np.isfinite(d.tau_naive_rem) & (d.tau_naive_rem > 0)]
d["lt"] = np.log(d.tau_naive_rem)
d["lt_flip"] = np.log(d.tau_naive_flip.where(d.tau_naive_flip > 0))
d["lt_refit"] = np.log(d.tau_refit_rem.where(d.tau_refit_rem > 0))   # sensitivity, added after the pilot (results/deviations.md)
d["lt_cluster"] = np.log(d.tau_cluster_rem.where(d.tau_cluster_rem > 0))
yb = d.groupby(["dataset", "board"])[["lt", "lt_flip", "lt_refit", "lt_cluster"]].mean().reset_index()
rng = np.random.default_rng(7)


def effect(col, a="ArenaM30", b="NBA", reps=10000):
    xa = yb[yb.dataset == a][col].dropna().values; xb = yb[yb.dataset == b][col].dropna().values
    est = xa.mean() - xb.mean()
    bs = np.array([rng.choice(xa, len(xa)).mean() - rng.choice(xb, len(xb)).mean() for _ in range(reps)])
    lo, hi = np.percentile(bs, [2.5, 97.5])
    if -m < lo and hi < m:
        v = "no difference at this margin"
    elif lo > 0 or hi < 0:
        v = "differs"
    else:
        v = "undecided at this sample"
    return dict(contrast=f"{a} - {b}", col=col, n_a=len(xa), n_b=len(xb), est=est, lo=lo, hi=hi, margin=m, verdict=v,
                sd_a=float(xa.std(ddof=1)), sd_b=float(xb.std(ddof=1)))


res = [effect("lt"), effect("lt_flip"), effect("lt_refit"), effect("lt_cluster")]
# descriptive: per-dataset board summaries
desc = yb.groupby("dataset")[["lt", "lt_flip", "lt_refit", "lt_cluster"]].agg(["count", "mean", "std"]).round(4)
json.dump(res, open("results/q3_test.json", "w"), default=float)
with open("results/q3_test.md", "w") as f:
    f.write(f"# Q3 test (pre-stated; margin {m:.4f})\n\n")
    for r in res:
        f.write(f"- {r['contrast']} on {r['col']}: {r['est']:.4f} [{r['lo']:.4f}, {r['hi']:.4f}] -> {r['verdict']}\n")
    f.write("\n" + desc.to_string() + "\n")
print(open("results/q3_test.md").read())
