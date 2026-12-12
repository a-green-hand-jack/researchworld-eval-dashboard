"""Cell summaries of replication tables: optimism G, reporter bias / RMSE / coverage / width with Monte-Carlo standard errors.
For real worlds replications within one disjoint block of the working pool share questions, so standard errors are
computed across blocks (cluster means); for synthetic worlds replications are independent."""
import numpy as np, pandas as pd
from scipy.stats import norm
from scipy import stats

REPORTERS = ["R0", "R0b", "R0c", "R1", "R2", "R3a", "R3b", "R3bml", "R3c", "R3ch", "R3d"]


def _se(x, cluster=None):
    """Monte-Carlo standard error of a mean over replications. cluster=None: independent replications. Otherwise cluster is
    a DataFrame with columns perm, block, nblk of a real-pool design: the replications of one partition (perm) use disjoint
    blocks of the working pool, hence independent question samples, while different partitions re-use the same questions.
    Repeating partitions cannot remove the sampling variability of the finite working pool, so the SE is
    sqrt(pooled within-partition variance of single replications / nblk): the SE of a mean over nblk independent samples."""
    x = np.asarray(x, float)
    if cluster is None:
        return x.std(ddof=1) / np.sqrt(len(x)) if len(x) > 1 else np.nan
    c = cluster.reset_index(drop=True).assign(x=x)
    v = c.groupby("perm")["x"].var(ddof=1).dropna()
    if len(v) == 0:
        return np.nan
    return float(np.sqrt(v.mean() / min(int(c["nblk"].iloc[0]), len(c))))


def targets(d, R, kind="level"):
    if kind == "delta":
        return d["delta_R1cfg"] if R == "R1" else d["delta_R0ccfg"] if R == "R0c" else d["delta"]
    if R == "R1":
        return d["theta_R1cfg"]
    if R == "R0c":
        return d["theta_R0ccfg"]
    if R == "R0b":
        return d["theta_R0bcfg"]
    return d["theta"]


def summarise(df, clustered=False, keys=("world", "opt", "n", "K")):
    out = []
    for key, d in df.groupby(list(keys)):
        cl = d[["perm", "block", "nblk"]] if clustered else None
        row = dict(zip(keys, key))
        row["reps"] = len(d)
        gap = d["S"] - d["theta"]
        row["G"], row["G_se"] = gap.mean(), _se(gap, cl)
        if "theta_rest" in d:       # optimism against the rest of the working pool (not the oracle pool): removes the pool offset
            gr = d["S"] - d["theta_rest"]
            row["G_rest"], row["G_rest_se"] = gr.mean(), _se(gr, cl)
        dr, dt = d["S"] - d["S_c0"], d["theta"] - d["theta_c0"]
        row["Delta_rep"], row["Delta_rep_se"] = dr.mean(), _se(dr, cl)
        row["Delta"], row["Delta_se"] = dt.mean(), _se(dt, cl)    # c0 is in every pool: the pool offset cancels in the difference
        gi = dr - dt
        row["gain_inflation"], row["gain_inflation_se"] = gi.mean(), _se(gi, cl)
        row["theta_mean"], row["theta_c0"] = d["theta"].mean(), d["theta_c0"].mean()
        row["regret_vs_best"] = (d["theta_best"] - d["theta"]).mean()
        for R in REPORTERS:
            if f"{R}_est" not in d or d[f"{R}_est"].isna().all():
                continue
            ok = d[f"{R}_est"].notna()
            dd = d[ok]
            tg = targets(dd, R)
            err = dd[f"{R}_est"] - tg
            cov = ((dd[f"{R}_lo"] <= tg) & (tg <= dd[f"{R}_hi"])).astype(float)
            c2 = cl[ok.values] if clustered else None
            row[f"{R}_bias"], row[f"{R}_bias_se"] = err.mean(), _se(err, c2)
            if "theta_rest" in d:
                # real pool design: the oracle pool O and the working pool W differ in overall difficulty by a constant (finite-pool
                # offset, estimated in the cell as mean(theta_rest - theta)); *_shift columns move the target onto W's scale
                off = float((dd["theta_rest"] - dd["theta"]).mean())
                row[f"{R}_bias_shift"] = err.mean() - off
                row[f"{R}_rmse_shift"] = float(np.sqrt(((err - off) ** 2).mean()))
                if (dd["theta_se"] > 0).any():
                    se_ = np.maximum(dd["theta_se"].values, 1e-9)
                    pc = norm.cdf((dd[f"{R}_hi"].values - tg.values - off) / se_) - norm.cdf((dd[f"{R}_lo"].values - tg.values - off) / se_)
                    row[f"{R}_cov_adj_shift"], row[f"{R}_cov_adj_shift_se"] = pc.mean(), _se(pc, c2)
            row[f"{R}_rmse"] = float(np.sqrt((err ** 2).mean()))
            row[f"{R}_med_err"] = float(err.median())
            row[f"{R}_cov"], row[f"{R}_cov_se"] = cov.mean(), _se(cov, c2)
            if (dd["theta_se"] > 0).any():
                # coverage of the true accuracy when the oracle accuracy has sampling error se (flat prior: theta ~ N(theta_hat, se^2))
                se_ = np.maximum(dd["theta_se"].values, 1e-9)
                pc = norm.cdf((dd[f"{R}_hi"].values - tg.values) / se_) - norm.cdf((dd[f"{R}_lo"].values - tg.values) / se_)
                row[f"{R}_cov_adj"], row[f"{R}_cov_adj_se"] = pc.mean(), _se(pc, c2)
            row[f"{R}_width"] = (dd[f"{R}_hi"] - dd[f"{R}_lo"]).mean()
            if R == "R1":
                row["R1_search_loss"] = (dd["theta"] - dd["theta_R1cfg"]).mean()
        out.append(row)
    return pd.DataFrame(out)


def decisions(df, alpha=0.05, clustered=False, keys=("world", "opt", "n", "K")):
    """RQ2(a),(d): claims 'selected config beats c0' made from the reported scores. A claim is made when the one-sided
    paired test on the search questions has p < alpha (R0) or when the lower end of the 2-sided 95% interval of the
    improvement is > 0 (other reporters). Reports the claim rate, the false-claim rate P(claim and true improvement <= 0)
    and the precision."""
    out = []
    for key, d in df.groupby(list(keys)):
        cl = d[["perm", "block", "nblk"]] if clustered else None
        row = dict(zip(keys, key)); row["reps"] = len(d)
        truth = (d["delta"] > 0).values
        row["P_true_improvement"] = truth.mean()
        # all-equal null worlds: the population truth is 'no improvement' (a permuted real matrix still has realised
        # oracle-pool differences of about 1 pp that are not true differences), so every claim is a false claim
        null = "null" in str(row["world"])
        if null:
            truth = np.zeros(len(d), bool)
        claim = (d["p_vs_c0"] < alpha).values
        row["naive_test_claim"] = claim.mean(); row["naive_test_claim_se"] = _se(claim.astype(float), cl)
        row["naive_test_false_claim"] = (claim & ~truth).mean(); row["naive_test_false_claim_se"] = _se((claim & ~truth).astype(float), cl)
        for R in ("R0", "R0c", "R1", "R3a", "R3b", "R3c"):
            if f"D{R}_lo" not in d or d[f"D{R}_lo"].isna().all():
                continue
            ok = d[f"D{R}_lo"].notna().values
            lo = d[f"D{R}_lo"].values
            tr = np.zeros(len(d), bool) if null else (d["delta_R1cfg"] > 0).values if R == "R1" else (d["delta_R0ccfg"] > 0).values if R == "R0c" else truth
            c = (lo > 0) & ok
            row[f"{R}_claim"] = c[ok].mean()
            row[f"{R}_false_claim"] = (c & ~tr)[ok].mean(); row[f"{R}_false_claim_se"] = _se((c & ~tr)[ok].astype(float), cl[ok] if clustered else None)
        out.append(row)
    return pd.DataFrame(out)
