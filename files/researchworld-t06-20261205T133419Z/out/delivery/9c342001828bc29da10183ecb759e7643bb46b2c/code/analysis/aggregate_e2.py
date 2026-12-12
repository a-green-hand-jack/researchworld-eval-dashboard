"""Per-claim tables from E2 (+E2b): the headline table (F2/T3), the solver comparison (E1/T2), first-order vs exact (F3).
Writes results/tables/{e2_claims,e1_solvers,f3_first_order}.csv and prints assertions."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common import *

os.makedirs("results/tables", exist_ok=True)
df = label_design(load_dir("results/e2/*.csv"))
# ---- completeness and range checks
assert df.verified.all(), "unverified witness"
assert df.verified_greedy.all() and (df.verified_relax | ~df.relax_run | ~np.isfinite(df.relax)).all()
assert df.rev.nunique() == 1, df.rev.unique()
# every (dataset, adversary) cell of the E2 grid is present exactly as launched (payloads.py is the grid)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import re, payloads
planned = set()
for cmd in payloads.jobs().values():
    for part in cmd.split(";"):
        if "run_claims.py" in part and "--out" not in part:
            planned.add((re.search(r"--dataset (\S+)", part).group(1), re.search(r"--adv (\S+)", part).group(1)))
got = set(zip(df.dataset, df.adv))
assert got == planned, (sorted(planned - got), sorted(got - planned))
print("E2 grid complete:", len(planned), "dataset x adversary cells; rev", df.rev.iloc[0])
assert (df.p_boot.between(0, 1)).all() and (df.kstar >= 0).all() and np.isfinite(df.kstar).all()
key = ["dataset", "adv", "type", "k", "A", "B"]
assert not df.duplicated(key).any(), "duplicate claims"
df["claim_id"] = claim_id(df)
df["supported"] = df.p_boot >= 0.95
df["adversary"] = df.adv.map({"remove": "remove votes", "flip": "relabel votes"})
df["kstar_status"] = "upper bound (verified witness)"
df["certified"] = False
df = df.rename(columns={"kstar": "k_star", "eps": "eps_star", "ratio": "k_over_z_sqrt_n", "k": "topk_k"})
df["claim_type"] = df.type
# headline k*: the smallest of the verified witnesses held. The solver's own best is min(greedy, relax) (k_greedy_relax);
# the one-shot witness (exact refit at its k) is smaller by 1-5 votes on a few claims, so it is included here.
df["k_greedy_relax"] = df.k_star
df["k_star"] = np.minimum(df.k_greedy_relax, df.oneshot.fillna(np.inf))
print("claims whose headline k* is the one-shot witness:", int((df.k_star < df.k_greedy_relax).sum()), "of", len(df))
df["eps_star"] = df.k_star / df.n
df["k_over_z_sqrt_n"] = np.where(df.z > 0, df.k_star / (df.z * np.sqrt(df.n)), np.nan)
assert (df.rand_min >= df.k_star).all(), "random-supporting witness below k*"
# bootstrap intervals of k*
eb = None
if os.path.isdir("results/e2b"):
    eb = load_dir("results/e2b/*.csv").rename(columns={"k": "topk_k"})
    eb = eb[key[:2] + ["type", "topk_k", "A", "B", "kstar_point", "k_lo", "k_med", "k_hi", "n_boot", "n_boot_holds", "p_hold", "kfo_lo", "kfo_hi"]]
    eb = eb.rename(columns={"kstar_point": "k_greedy_point", "n_boot": "boot_B_kstar", "n_boot_holds": "boot_holds_kstar"})
    df = df.merge(eb, on=["dataset", "adv", "type", "topk_k", "A", "B"], how="left")
    df["k_over_n_lo"] = df.k_lo / df.n; df["k_over_n_hi"] = df.k_hi / df.n
    assert len(df) == len(load_dir("results/e2/*.csv")), "merge with e2b changed the number of claims"
    cov = df.groupby("family").boot_holds_kstar.apply(lambda s: s.notna().mean())
    print("share of E2 claims with a bootstrap interval of k* (E2b covers non-pair claims + sampled pairs):\n", cov.round(3).to_string())
df.to_csv("results/tables/e2_claims.csv", index=False)
print("e2_claims", df.shape, "datasets", df.dataset.nunique(), "supported share", df.supported.mean().round(3))
# ---- solver comparison, long format (claims given the relaxation)
r = df[df.relax_run].copy()
meth = {"first_order": ("kfo", None), "one_shot": ("oneshot", "t_oneshot"), "greedy_refit": ("greedy", "t_greedy"),
        "relaxation": ("relax", "t_relax"), "random_supporting": ("rand_med", "t_rand")}
rows = []
for m, (c, t) in meth.items():
    if c not in r:
        continue
    x = r[["dataset", "family", "design", "adversary", "claim_type", "claim_id", "supported", "n", "k_star"]].copy()
    x["method"] = m
    x["witness_size"] = r[c]
    x["wall_time_s"] = r[t] if t else np.nan
    x["verified_flip"] = {"first_order": False, "one_shot": True, "greedy_refit": r.verified_greedy, "relaxation": r.verified_relax, "random_supporting": True}[m]
    x["is_witness"] = m != "first_order"
    rows.append(x)
sv = pd.concat(rows, ignore_index=True)
sv["gap_to_best"] = sv.witness_size / sv.k_star
sv.to_csv("results/tables/e1_solvers.csv", index=False)
print("e1_solvers", sv.shape)
# ---- first-order vs exact
f3 = df[["dataset", "family", "design", "subset", "adversary", "claim_type", "claim_id", "supported", "n", "z", "k_star", "kfo", "oneshot", "eps_star"]].copy()
f3["fo_over_exact"] = f3.kfo / f3.k_star
f3.to_csv("results/tables/f3_first_order.csv", index=False)
print("f3", f3.shape)
