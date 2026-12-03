"""H6 (3): window-calibrated conformal with the recency-weighted fits.  pass_stop / pass_reach on the headline block (B1 = temporal, alpha = 0.2) as in
summarize_paper_stopping.py, per board x imputer x rule x hl (hl = inf: the unweighted runs, results/figtab/stopping_shift.csv).
Rules with a weighted fit: win_W, win_WW1 (residual pools from the weighted window runs), rho_W / nc_W (fa only).  plain_L / recw_L use the unweighted LOFO pool
(the leave-family-out run has no recency order to weight) and are applied to the weighted fit's predictions' residual scale only through the test block;
they are listed for reference.  Feasibility (a tolerance some k <= 30 reaches at realised coverage >= 1 - alpha) is recomputed on the weighted temporal run.
Output results/tables/hl_stopping_verdict.csv and hl_stopping.csv.   python3 src/summarize_hl_stopping.py"""
import os
import numpy as np, pandas as pd

ALPHA = 0.2
TOL = [0.5, 0.4, 0.3, 0.25, 0.2, 0.15, 0.1, 0.075]
RULES = ["plain_L", "recw_L", "win_W", "win_WW1", "rho_W", "nc_W"]
BOARDS = ["mteb_eng", "mteb_wide", "olb_all62", "olb_mmlu57", "olb_head6", "olb2_head6"]
src = {np.inf: "results/figtab/stopping_shift.csv"}
for h in (0.1, 0.25, 0.5):
    p = f"results/tables/stopping_shift_hl{int(h * 100)}.csv"
    if os.path.exists(p):
        src[h] = p


def feasible(board, hl, imp):
    tag = "" if hl == np.inf else f"_hl{int(hl * 100)}"
    d = pd.read_parquet(f"results/raw/{board}__temporal__z{tag}.records.parquet", filters=[("sel", "==", "Aout"), ("imp", "==", imp)])
    d = d[(d.draw == 0) & (d.k <= 30)]
    r = (d.sse / d.nt).values
    return {t: bool((d.assign(ok=(r <= t + 1e-12)).groupby("k").ok.mean() >= 1 - ALPHA - 1e-12).any()) for t in TOL}


rows = []
for hl, p in src.items():
    sh = pd.read_csv(p)
    sh = sh[(sh.block == "B1_temporal") & np.isclose(sh.alpha, ALPHA) & sh.rule.isin(RULES)]
    for r in sh.itertuples():
        t = min(TOL, key=lambda x: abs(x - r.tau2))
        if not np.isclose(r.tau2, t):
            continue
        rows.append(dict(board=r.board, imp=r.imp, rule=r.rule, hl=hl, tau2=t, stop_rate=r.stop_rate_boot, stop=r.stop, k_hat=r.k_hat,
                         coverage=r.coverage if r.stop else np.nan, cov_lo=r.cov_lo if r.stop else np.nan, cov_hi=r.cov_hi if r.stop else np.nan,
                         err_over_tau2=r.err_over_tau2 if r.stop else np.nan))
T = pd.DataFrame(rows)
F = {(b, hl, im): feasible(b, hl, im) for b in BOARDS for hl in src for im in ("fa", "ens")}
T["feasible"] = [F[(b, hl, im)][t] for b, hl, im, t in zip(T.board, T.hl, T.imp, T.tau2)]
T["cover_ok"] = np.where(T.coverage.notna(), (T.coverage >= 1 - ALPHA - 0.05).astype(float), np.nan)
T["reach_ok"] = np.where(T.feasible, np.nan_to_num(T.cover_ok, nan=0.0), np.nan)
T.to_csv("results/tables/hl_stopping.csv", index=False)
V = []
for (b, im, ru, hl), g in T.groupby(["board", "imp", "rule", "hl"]):
    n = len(g); ns = int(g.coverage.notna().sum()); ok = int((g.cover_ok == 1).sum())
    nf = int(g.feasible.sum()); nr = int((g.reach_ok == 1).sum())
    V.append(dict(board=b, imp=im, rule=ru, hl=hl, n_tol=n, n_tol_stop=ns, n_cover_ok=ok, pass_stop=bool(ns and ok / ns >= 0.75), n_feasible=nf, n_reach_ok=nr,
                  pass_reach=(bool(nr / nf >= 0.75) if nf else np.nan), mean_cov=g.coverage.mean(), mean_stop_rate=g.stop_rate.mean(), mean_err_over_tau2=g.err_over_tau2.mean()))
V = pd.DataFrame(V); V.to_csv("results/tables/hl_stopping_verdict.csv", index=False)
pd.set_option("display.width", 250)
print(V[V.rule.isin(["win_W", "win_WW1", "plain_L"])].round(2).to_string())
