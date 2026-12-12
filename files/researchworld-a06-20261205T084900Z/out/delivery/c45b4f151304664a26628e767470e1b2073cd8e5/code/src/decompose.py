"""E3: decomposition of optimism Delta into leakage, selection and adaptivity, per generator/n/K/optimizer.
Per replication Delta = reported - fresh, leak = measured leakage of the reported number (demo questions inside the search set
counted against the zero-demo reference config; 0 for generators without demos). Components (all means over replications):
  leakage    = mean(leak)
  selection  = mean(Delta - leak) of random search (proc rs) at the same (gen, n, K)           [K=1: no selection, expected ~0]
  adaptivity = mean(Delta - leak) of proc minus mean(Delta - leak) of rs at the same (gen, n, K) [sh, greedy; 0 by definition for rs]
  total      = leakage + selection + adaptivity = mean Delta of the proc.
Reference rs cells are taken from any of the stems with the same tau, pool seed, gen, n, K (so pass the rs and the sh/greedy stems together).
Intervals: *_mc_* from the per-replication variances (components are differences of independent cells); *_pool_* across pool seeds
(t interval of the per-pool component) or, for a single pool with boot rows, the unpaired pool-bootstrap sd with the within-pool noise removed.
Usage: decompose.py OUTFILE.csv STEM [STEM ...]"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy.stats import t as tdist
from loadres import load

out = sys.argv[1]; stems = sys.argv[2:]
R = pd.concat([load(s)[0] for s in stems], ignore_index=True)
if "dl_var_within" not in R: R["dl_var_within"] = np.nan; R["dl"] = np.nan      # boot rows written before leakage was recorded: no selection/adaptivity pool interval
R["dl"] = np.where(R.kind == "mc", R.delta - R.leak, R.dl)
mc = R[R.kind == "mc"]
bt = R[R.kind == "boot"]
G = ["tau", "gen", "n", "K", "pool_seed"]
cellstat = mc.groupby(G + ["proc", "params", "tag"], dropna=False).agg(total=("delta", "mean"), leak=("leak", "mean"), dl=("dl", "mean"),
                                                                      dl_var=("dl", "var"), n_reps=("dl", "size")).reset_index()
ref = cellstat[cellstat.proc == "rs"].groupby(G, dropna=False).agg(dl_rs=("dl", "mean"), dl_rs_var=("dl_var", "mean"), n_rs=("n_reps", "sum")).reset_index()
cs = cellstat.merge(ref, on=G, how="left")
cs["selection"] = np.where(cs.proc == "rs", cs.dl, cs.dl_rs)
cs["adaptivity"] = np.where(cs.proc == "rs", 0.0, cs.dl - cs.dl_rs)
cs["leakage"] = cs.leak
cs["var_sel"] = np.where(cs.proc == "rs", cs.dl_var / cs.n_reps, cs.dl_rs_var / cs.n_rs)
cs["var_ad"] = np.where(cs.proc == "rs", 0.0, cs.dl_var / cs.n_reps + cs.dl_rs_var / cs.n_rs)
K2 = ["tau", "gen", "proc", "params", "n", "K", "tag"]
rows = []
for key, g in cs.groupby(K2, dropna=False):
    r = dict(zip(K2, key)); r["n_pool_seeds"] = len(g); r["n_reps"] = int(g.n_reps.sum())
    for comp, var in [("leakage", None), ("selection", "var_sel"), ("adaptivity", "var_ad"), ("total", None)]:
        m = g[comp].mean(); r[comp] = m
        if var is not None and g[var].notna().all():
            se = np.sqrt(g[var].sum()) / len(g); r[comp + "_mc_lo"] = m - 1.96 * se; r[comp + "_mc_hi"] = m + 1.96 * se
        if len(g) > 1:
            sd = g[comp].std(ddof=1); h = tdist.ppf(0.975, len(g) - 1) * sd / np.sqrt(len(g)); r[comp + "_pool_lo"] = m - h; r[comp + "_pool_hi"] = m + h
    r["has_reference_rs"] = bool(g.dl_rs.notna().all())
    rows.append(r)
D = pd.DataFrame(rows)


def boot_pool(D):
    """single-pool case: unpaired pool-bootstrap interval for selection/adaptivity/total from boot rows (leakage excluded from `dl`)."""
    if not len(bt): return D
    b = bt.groupby(["tau", "gen", "proc", "params", "n", "K", "tag"], dropna=False).agg(
        dl_var_b=("dl", "var"), dl_noise=("dl_var_within", "mean"), d_var_b=("delta", "var"), d_noise=("delta_var_within", "mean"), B=("delta", "size")).reset_index()
    D = D.merge(b, on=["tau", "gen", "proc", "params", "n", "K", "tag"], how="left")
    refb = b[b.proc == "rs"].groupby(["tau", "gen", "n", "K"], dropna=False).agg(r_var=("dl_var_b", "mean"), r_noise=("dl_noise", "mean")).reset_index()
    D = D.merge(refb, on=["tau", "gen", "n", "K"], how="left")
    single = D.n_pool_seeds == 1
    have_dl = bt.dl.notna().any()
    for comp, v in [("selection", lambda d: np.where(d.proc == "rs", d.dl_var_b - d.dl_noise, d.r_var - d.r_noise)),
                    ("adaptivity", lambda d: np.where(d.proc == "rs", 0.0, (d.dl_var_b - d.dl_noise) + (d.r_var - d.r_noise))),
                    ("total", lambda d: d.d_var_b - d.d_noise)]:
        if comp != "total" and not have_dl: continue
        vv = v(D); ok = single & (vv > 0) & (D.B > 3)
        sd = np.sqrt(np.where(ok, vv, np.nan))
        D[comp + "_pool_lo"] = D.get(comp + "_pool_lo", np.nan); D[comp + "_pool_hi"] = D.get(comp + "_pool_hi", np.nan)
        D.loc[ok, comp + "_pool_lo"] = (D[comp] - 1.96 * sd)[ok]; D.loc[ok, comp + "_pool_hi"] = (D[comp] + 1.96 * sd)[ok]
    return D.drop(columns=["dl_var_b", "dl_noise", "d_var_b", "d_noise", "B", "r_var", "r_noise"])


D = boot_pool(D)
D.to_csv(out, index=False)
print("decompose", len(D), "rows")
