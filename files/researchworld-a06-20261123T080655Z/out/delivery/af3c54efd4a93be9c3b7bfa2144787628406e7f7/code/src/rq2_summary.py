"""Summaries of the RQ2 files written by rq2.py (budget pairs of separately tuned systems).
  python rq2_summary.py --results results
Reads results/*_rank.parquet and *_pairs.parquet, writes results/rq2_rank_summary.csv (top-1 agreement, Kendall tau, regret
per arm x world x opt x n x reporter) and results/rq2_pair_summary.csv (per ordered pair of budgets Ka > Kb: share of
replications where the reported gap has the sign opposite to the true gap ('flip', among pairs with a non-zero true gap),
false claims 'A better than B' at one-sided p < 0.05 while the true gap is <= 0, claim rate; in null worlds (all configs equal)
the claim rate is the type-I error). Monte-Carlo SEs as in summarize._se."""
import argparse, glob, os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from summarize import _se

ap = argparse.ArgumentParser(); ap.add_argument("--results", default="results"); a = ap.parse_args()


def load(suffix):
    fr = []
    for f in sorted(glob.glob(f"{a.results}/*_{suffix}.parquet")):
        tag = os.path.basename(f)[:-len(f"_{suffix}.parquet")]
        d = pd.read_parquet(f); d["tag"] = tag; d["arm"] = tag.split("_")[0]
        for c, v in (("perm", 0), ("nblk", 1)):
            if c not in d: d[c] = v
        fr.append(d)
    return pd.concat(fr, ignore_index=True) if fr else None


def cl(d, arm):
    return d[["perm", "block", "nblk"]] if arm == "real" else None


R = load("rank")
if R is not None:
    rows = []
    for (arm, tag, world, opt, n, rep_), d in R.groupby(["arm", "tag", "world", "opt", "n", "reporter"]):
        c = cl(d, arm)
        rows.append(dict(arm=arm, tag=tag, world=world, opt=opt, n=n, reporter=rep_, reps=len(d), n_budgets=int(d["G"].iloc[0]),
                         top1=d["top1"].mean(), top1_se=_se(d["top1"].fillna(0), c), kendall=d["kendall"].mean(), kendall_se=_se(d["kendall"].fillna(0), c),
                         regret=d["regret"].mean(), regret_se=_se(d["regret"], c)))
    pd.DataFrame(rows).to_csv(f"{a.results}/rq2_rank_summary.csv", index=False)
P = load("syspairs")
if P is not None:
    rows = []
    for (arm, tag, world, opt, n, rep_, ka, kb), d in P.groupby(["arm", "tag", "world", "opt", "n", "reporter", "Ka", "Kb"]):
        c = cl(d, arm)
        nz = d["true_diff"].abs() > 1e-12
        flip = ((np.sign(d["est_diff"]) != np.sign(d["true_diff"])) & nz).astype(float)
        row = dict(arm=arm, tag=tag, world=world, opt=opt, n=n, reporter=rep_, Ka=ka, Kb=kb, reps=len(d),
                   true_gap=d["true_diff"].mean(), reported_gap=d["est_diff"].mean(), reported_gap_se=_se(d["est_diff"], c),
                   share_true_gap_nonzero=nz.mean())
        if nz.any():
            row["flip_rate"] = float(flip[nz].mean()); row["flip_rate_se"] = _se(flip[nz], c[nz.values] if c is not None else None)
        if d["p_A_better"].notna().any():
            ok = d["p_A_better"].notna().values
            claim = (d["p_A_better"] < 0.05).values.astype(float)
            fc = claim * ((d["true_diff"].values <= 1e-12) | ("null" in str(world)))  # null worlds: population truth is no difference
            row["claim_rate"] = claim[ok].mean(); row["claim_rate_se"] = _se(claim[ok], c[ok] if c is not None else None)
            row["false_claim_rate"] = fc[ok].mean(); row["false_claim_rate_se"] = _se(fc[ok], c[ok] if c is not None else None)
        rows.append(row)
    pd.DataFrame(rows).to_csv(f"{a.results}/rq2_pair_summary.csv", index=False)
print("done")
