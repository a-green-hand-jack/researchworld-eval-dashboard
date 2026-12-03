"""Paired differences with Monte-Carlo intervals (internal review of v1, finding 1).
  python paired.py --results results
Writes paired_reporters.csv (reporter A minus reporter B on the same replications: coverage, RMSE, width, bias),
paired_decisions.csv (claim / false-claim rates of reporters on the same replications) and paired_cells.csv
(G_rest, gain inflation between K values at the same n and between optimisers at the same (n, K): the same questions blocks).
Real worlds: the SE of a difference is computed on the per-replication difference series exactly as every other SE of this
study (`summarize._se`: pooled within-partition variance / number of independent blocks of the working pool), so the
shared questions of a block are respected. The oracle-pool sampling error is not resampled (it is the same fixed pool in every
cell): it cancels in differences of two reporters that target the same selected configuration, and stays in comparisons whose
targets differ (R1 selects on 70 % of the search set). 95 % interval = +-1.96 SE.
RMSE differences use the influence function of the RMSE, mean(e_A^2 / (2 RMSE_A) - e_B^2 / (2 RMSE_B))."""
import argparse, glob, itertools, os, sys
import numpy as np, pandas as pd
from scipy.stats import norm
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from summarize import _se, targets

ap = argparse.ArgumentParser(); ap.add_argument("--results", default="results"); a = ap.parse_args()
PAIRS = [("R3b", "R1"), ("R3b", "R0"), ("R3b", "R3a"), ("R1", "R0"), ("R3a", "R0"), ("R2", "R1"), ("R3b", "R2")]
PRIMARY = ("real_main", "real_null", "synth_cal_main", "synth_cal_null")


def series(d, R, real):
    """per-replication series of reporter R on replications where it is defined: dict of Series indexed like d"""
    ok = d[f"{R}_est"].notna()
    dd = d[ok]
    tg = targets(dd, R)
    err = dd[f"{R}_est"] - tg
    lo, hi = dd[f"{R}_lo"], dd[f"{R}_hi"]
    if real:
        off = float((dd["theta_rest"] - dd["theta"]).mean())
        se_ = np.maximum(dd["theta_se"].values, 1e-9)
        cov = pd.Series(norm.cdf((hi.values - tg.values - off) / se_) - norm.cdf((lo.values - tg.values - off) / se_), index=dd.index)
        err = err - off
    else:
        cov = ((lo <= tg) & (tg <= hi)).astype(float)
    return dict(cov=cov, err=err, width=hi - lo)


def pair_rows(d, A, B, real, base):
    sa, sb = series(d, A, real), series(d, B, real)
    idx = sa["cov"].index.intersection(sb["cov"].index)
    if len(idx) < 20:
        return []
    cl = d.loc[idx, ["perm", "block", "nblk"]] if real else None
    ra = float(np.sqrt((sa["err"][idx] ** 2).mean())); rb = float(np.sqrt((sb["err"][idx] ** 2).mean()))
    out = []
    for m, x in (("coverage", sa["cov"][idx] - sb["cov"][idx]), ("width", sa["width"][idx] - sb["width"][idx]),
                 ("bias", sa["err"][idx] - sb["err"][idx]),
                 ("rmse", sa["err"][idx] ** 2 / (2 * ra) - sb["err"][idx] ** 2 / (2 * rb))):
        diff = ra - rb if m == "rmse" else x.mean()
        s = _se(x.values, cl)
        out.append(dict(base, A=A, B=B, metric=m, diff=diff, se=s, lo=diff - 1.96 * s, hi=diff + 1.96 * s, reps=len(idx),
                        value_A={"coverage": sa["cov"][idx].mean(), "width": sa["width"][idx].mean(), "bias": sa["err"][idx].mean(), "rmse": ra}[m],
                        value_B={"coverage": sb["cov"][idx].mean(), "width": sb["width"][idx].mean(), "bias": sb["err"][idx].mean(), "rmse": rb}[m]))
    return out


rep_rows, dec_rows, cell_rows = [], [], []
for f in sorted(glob.glob(f"{a.results}/*_reps.parquet")):
    tag = os.path.basename(f)[:-len("_reps.parquet")]
    if not tag.startswith(PRIMARY):
        continue
    real = tag.startswith("real")
    D = pd.read_parquet(f)
    for (world, opt, n, K), d in D.groupby(["world", "opt", "n", "K"]):
        d = d.reset_index(drop=True)
        base = dict(tag=tag, world=world, opt=opt, n=n, K=K, tier="primary")
        if opt == "random":     # R3 reporters are undefined for successive halving; R1/R0 pairs for sh are in the cell tables
            for A, B in PAIRS:
                if f"{A}_est" in d and f"{B}_est" in d:
                    rep_rows += pair_rows(d, A, B, real, base)
        # decisions: claim 'selected beats c0'
        null = "null" in world
        truth = np.zeros(len(d), bool) if null else (d["delta"] > 0).values
        claims = {"R0": (d["p_vs_c0"] < 0.05).values}
        for R in ("R0c", "R1", "R3a", "R3b"):
            if f"D{R}_lo" in d and d[f"D{R}_lo"].notna().any():
                claims[R] = (d[f"D{R}_lo"] > 0).values & d[f"D{R}_lo"].notna().values
        for A, B in itertools.combinations(claims, 2):
            if "R0" not in (A, B) and not (A == "R1" and B == "R3b"):
                continue
            ok = np.ones(len(d), bool)
            for R in (A, B):
                if R != "R0":
                    ok &= d[f"D{R}_lo"].notna().values
            if ok.sum() < 20:
                continue
            cl = d.loc[ok, ["perm", "block", "nblk"]] if real else None
            for m, ca, cb in (("claim", claims[A][ok], claims[B][ok]), ("false_claim", (claims[A] & ~truth)[ok], (claims[B] & ~truth)[ok])):
                x = ca.astype(float) - cb.astype(float); s = _se(x, cl)
                dec_rows.append(dict(base, A=A, B=B, metric=m, diff=x.mean(), se=s, lo=x.mean() - 1.96 * s, hi=x.mean() + 1.96 * s,
                                     value_A=ca.mean(), value_B=cb.mean(), reps=int(ok.sum())))
    # between-cell paired differences: same n, K=Ka vs Kb; same (n, K), random vs sh
    key = ["n", "perm", "block", "rep"] if real else ["n", "rep"]
    for world in D.world.unique():
        W = D[D.world == world]
        met = {"G": W["S"] - W["theta"], "gain_inflation": (W["S"] - W["S_c0"]) - (W["theta"] - W["theta_c0"])}
        if "theta_rest" in W:
            met["G_rest"] = W["S"] - W["theta_rest"]
        for mname, mv in met.items():
            T = W[key + ["opt", "K"] + (["nblk"] if real else [])].assign(v=mv.values)
            for n, g in T.groupby("n"):
                for opt, go in g.groupby("opt"):
                    for Ka, Kb in ((50, 5), (50, 10), (25, 5), (10, 5)):
                        x = go[go.K == Ka].merge(go[go.K == Kb], on=key, suffixes=("_a", "_b"))
                        if len(x) < 20: continue
                        dv = (x["v_a"] - x["v_b"]).values
                        cl = x[["perm", "block"]].assign(nblk=x["nblk_a"]) if real else None
                        s = _se(dv, cl)
                        cell_rows.append(dict(tag=tag, world=world, metric=mname, n=n, opt=opt, contrast=f"K={Ka} minus K={Kb}", diff=dv.mean(),
                                              se=s, lo=dv.mean() - 1.96 * s, hi=dv.mean() + 1.96 * s, reps=len(x)))
                for K, gk in g.groupby("K"):
                    x = gk[gk.opt == "random"].merge(gk[gk.opt == "sh"], on=key, suffixes=("_a", "_b"))
                    if len(x) < 20: continue
                    dv = (x["v_a"] - x["v_b"]).values
                    cl = x[["perm", "block"]].assign(nblk=x["nblk_a"]) if real else None
                    s = _se(dv, cl)
                    cell_rows.append(dict(tag=tag, world=world, metric=mname, n=n, opt="random-sh", contrast=f"K={K}: random minus sh", diff=dv.mean(),
                                          se=s, lo=dv.mean() - 1.96 * s, hi=dv.mean() + 1.96 * s, reps=len(x)))

for name, rows in (("paired_reporters", rep_rows), ("paired_decisions", dec_rows), ("paired_cells", cell_rows)):
    pd.DataFrame(rows).to_csv(f"{a.results}/{name}.csv", index=False)
    print(name, len(rows))
