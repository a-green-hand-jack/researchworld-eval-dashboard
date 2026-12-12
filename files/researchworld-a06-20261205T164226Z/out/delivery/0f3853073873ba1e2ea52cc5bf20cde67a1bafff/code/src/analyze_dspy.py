"""E9 aggregation: per-run table `dspy_runs.csv` and per-setting summary `dspy_settings.csv` from the run JSONs of `dspy_arm.py`.
usage: analyze_dspy.py 'GLOB/e9_*_s*.json' BASE.json MATRIX.npz CONFIGS.json OUTDIR [NSIM]
  run  = one optimizer run (one seed); unit of every statement (3 seeds per setting: no setting-level inference).
  K    = number of programs scored on all n search items, read from the logged metric calls (a whole number of passes over the same items; floor(calls / n) when the log also holds extra calls). BFSRS scores K_requested + 3 programs (its 3 built-in seed programs).
  gap  = reported - truth: reported = the winner's score on the n search items, truth = its accuracy on the first `truth_m` items of the truth block T.
  trace_maxt_lo1 / trace_akm_lo1 = one-sided 90 % lower bounds for the winner's accuracy computed from the logged K x n outcome matrix by the response-matrix protocols
    (`protocols.maxt`, `protocols.akm` hybrid=False); empty when the log is not a complete K x n matrix (e.g. the leakage variant, whose bootstrapping calls also hit S).
  sim_gap_* = naive gap of random search over the response-matrix pools A and B (equal weight; per pool in sim_gap_A_*, sim_gap_B_*) with the same n and K, search items drawn
    from U, truth = accuracy on the same first `truth_m` truth items; mean and 2.5/97.5 percentiles over NSIM replicates per pool (default 1000).  Made without looking at the DSPy outcomes."""
import sys, os, glob, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from searches import Trace
import protocols as pr
from experiment import run_cell, trace_diag
from real_data import pools as cfg_pools

N_U = 5000
NAMES = dict(bfsrs="BootstrapFewShotWithRandomSearch", mipro="MIPROv2")

def trace_matrix(rec):
    """K x n outcome matrix (columns sorted by item position) if the metric log is complete passes over exactly the search items, else None."""
    n, pos, cor = rec["n"], np.array(rec["trace_pos"]), np.array(rec["trace_correct"])
    S = np.sort(rec["search_pos"])
    if len(pos) == 0 or len(pos) % n: return None
    P = len(pos) // n; X = np.zeros((P, n))
    for p in range(P):
        pp, cc = pos[p * n:(p + 1) * n], cor[p * n:(p + 1) * n]
        o = np.argsort(pp)
        if not np.array_equal(pp[o], S): return None
        X[p] = cc[o]
    return X

def sim_gap(pools, n, K, m, nrep, seed):
    out = {}
    for lab, (U, T) in pools.items():
        rng = np.random.default_rng([seed, n, K, ord(lab)])
        df = run_cell(U, T[:, :m], rng, n=n, K=K, procedure="random", nrep=nrep, protos=("naive",))
        out[lab] = df.gap_naive.values
    return out

def main(pattern, basefile, matfile, cfgfile, outdir, nsim=1000):
    z = np.load(matfile, allow_pickle=True); M = z["R"].astype(np.int8)
    cfg = json.load(open(cfgfile))["configs"]; assert [c["name"] for c in cfg] == [str(x) for x in z["names"]]
    P = cfg_pools(cfg); pools = {k: (M[P[k], :N_U], M[P[k], N_U:]) for k in "AB"}
    base = json.load(open(basefile)); ut, utse, utm = base["untuned_truth"], base["untuned_truth_se"], base["truth_m"]
    rows = []
    for f in sorted(glob.glob(pattern)):
        r = json.load(open(f)); run_id = os.path.basename(f)[:-5]
        X = trace_matrix(r); K = X.shape[0] if X is not None else len(r["trace_pos"]) // r["n"]   # incomplete trace (leakage variant: the bootstrapping calls also hit S): whole passes over S = programs scored
        assert r["truth_m"] == utm, (f, r["truth_m"], utm)
        row = dict(run_id=run_id, optimizer=NAMES[r["optimizer"]], seed=r["seed"], model=r["model"], n=r["n"], K=K, K_requested=r["K_requested"], train_eq_val=r["train_eq_val"],
                   reported=r["reported"], untuned_search=r["untuned_search"], truth=r["truth"], untuned_truth=ut, truth_m=r["truth_m"], truth_se=r["truth_se"],
                   gap=r["reported"] - r["truth"], reported_improvement=r["reported"] - r["untuned_search"], true_improvement=r["truth"] - ut,
                   true_improvement_se=float(np.hypot(r["truth_se"], utse)),     # the two truth accuracies are on the same items: this SE ignores their positive correlation (conservative)
                   compute_cpu_s=r["time_total_s"] * r["threads"], n_lm_calls=r["n_lm_calls"], trace_complete=int(X is not None))
        if X is not None:
            sel = int(np.argmax(X.mean(1)))
            row["trace_winner_equals_reported"] = int(abs(X[sel].mean() - r["reported"]) < 1e-9)
            tr = Trace(np.arange(len(X)), np.ones_like(X, bool), X, sel)
            rng = np.random.default_rng([r["seed"], 5, r["n"], K])
            row["trace_maxt_lo1"] = pr.maxt(tr, 0.10, rng, 1000)["lo1"]
            row["trace_akm_lo1"] = pr.akm(tr, 0.10, rng, False, 1000)["lo1"]
            row["K_eff"] = trace_diag(tr)["Keff"]
        rows.append(row)
    df = pd.DataFrame(rows)
    sims = {}
    for (n, K), _ in df.groupby(["n", "K"]): sims[(n, K)] = sim_gap(pools, int(n), int(K), utm, nsim, 77)
    for lab in "AB":
        for stat, fn in (("mean", np.mean), ("lo", lambda g: np.percentile(g, 2.5)), ("hi", lambda g: np.percentile(g, 97.5))):
            df[f"sim_gap_{lab}_{stat}"] = [fn(sims[(n, K)][lab]) for n, K in zip(df.n, df.K)]
    allg = {k: np.concatenate([v["A"], v["B"]]) for k, v in sims.items()}
    df["sim_gap_mean"] = [allg[(n, K)].mean() for n, K in zip(df.n, df.K)]
    df["sim_gap_lo"] = [np.percentile(allg[(n, K)], 2.5) for n, K in zip(df.n, df.K)]
    df["sim_gap_hi"] = [np.percentile(allg[(n, K)], 97.5) for n, K in zip(df.n, df.K)]
    df["sim_nrep_per_pool"] = nsim
    df["gap_in_sim_range"] = ((df.gap >= df.sim_gap_lo) & (df.gap <= df.sim_gap_hi)).astype(int)
    df["truth_ge_maxt_lo1"] = (df.truth >= df.trace_maxt_lo1).astype(float).where(df.trace_maxt_lo1.notna())
    df["truth_ge_akm_lo1"] = (df.truth >= df.trace_akm_lo1).astype(float).where(df.trace_akm_lo1.notna())
    df = df.sort_values(["optimizer", "train_eq_val", "n", "K_requested", "seed"]).reset_index(drop=True)
    df.to_csv(f"{outdir}/dspy_runs.csv", index=False)
    g = df.groupby(["optimizer", "train_eq_val", "n", "K_requested"])
    st = g.agg(runs=("seed", "nunique"), K_trace=("K", "mean"), reported=("reported", "mean"), truth=("truth", "mean"), gap_mean=("gap", "mean"), gap_min=("gap", "min"), gap_max=("gap", "max"),
               reported_improvement=("reported_improvement", "mean"), true_improvement=("true_improvement", "mean"), sim_gap_mean=("sim_gap_mean", "first"),
               sim_gap_lo=("sim_gap_lo", "first"), sim_gap_hi=("sim_gap_hi", "first"), runs_in_sim_range=("gap_in_sim_range", "sum")).reset_index()
    st.to_csv(f"{outdir}/dspy_settings.csv", index=False)
    print(df.drop(columns=[c for c in df.columns if c.startswith("sim_gap_A") or c.startswith("sim_gap_B")]).round(4).to_string())
    print(st.round(4).to_string())

if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], a[3], a[4], a[5], int(a[6]) if len(a) > 6 else 1000)
