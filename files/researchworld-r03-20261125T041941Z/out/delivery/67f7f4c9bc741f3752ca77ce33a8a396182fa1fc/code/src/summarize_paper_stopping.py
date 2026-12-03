"""Compact stopping table for the paper: per board x split x rule at the declared tolerances (alpha = 0.2).

Merges the protocol's own rules (`stopping.csv` / `coverage.csv`: LOFO and the headline temporal split, rules
model and conformal) with the shift-aware rules on the temporal block (`stopping_shift.csv`, block B1_temporal,
imputers fa and ens; the protocol rows are the fa factor model).  Writes results/figtab/stopping_rules.csv (one row per board x split x rule x tolerance) and
results/figtab/stopping_rules_verdict.csv (the declared criterion per board x split x rule).
"""
import os
import numpy as np
import pandas as pd

FT = "results/figtab/"
TOL = [0.5, 0.4, 0.3, 0.25, 0.2, 0.15, 0.1, 0.075]
ALPHA = 0.2
SHIFT_RULES = ["plain_L", "recent_L", "recw_L", "tib_L", "win_W", "win_WW1", "rho_W", "nc_W", "model"]

st = pd.read_csv(FT + "stopping.csv")
cv = pd.read_csv(FT + "coverage.csv")
cv = cv[np.isclose(cv.alpha, ALPHA)]
base = st.merge(cv[["board", "split", "rule", "target_err", "empirical", "ci_lo", "ci_hi"]],
                on=["board", "split", "rule", "target_err"], suffixes=("_st", ""))
rows = []
for r in base.itertuples():
    if not any(np.isclose(r.target_err, t) for t in TOL):
        continue
    rows.append(dict(board=r.board, split=r.split, imp="fa", rule={"conformal": "conformal_plain"}.get(r.rule, "model"),
                     source="stopping.csv/coverage.csv", tau2=r.target_err,
                     nominal=1 - ALPHA if r.rule == "conformal" else np.nan, stop_rate=r.early_stop_rate,
                     coverage=r.empirical, cov_lo=r.ci_lo, cov_hi=r.ci_hi,
                     realised_minus_tol=r.realised_err - r.target_err))
sh = pd.read_csv(FT + "stopping_shift.csv")
sh = sh[(sh.block == "B1_temporal") & np.isclose(sh.alpha, ALPHA) & sh.rule.isin(SHIFT_RULES)]
for r in sh.itertuples():
    if not any(np.isclose(r.tau2, t) for t in TOL):
        continue
    rows.append(dict(board=r.board, split="temporal", imp=r.imp, rule=r.rule, source="stopping_shift.csv",
                     tau2=r.tau2, nominal=1 - ALPHA if r.rule != "model" else np.nan,
                     stop_rate=r.stop_rate_boot, coverage=r.coverage if r.stop else np.nan,
                     cov_lo=r.cov_lo if r.stop else np.nan, cov_hi=r.cov_hi if r.stop else np.nan,
                     realised_minus_tol=(r.err_over_tau2 - 1) * r.tau2 if r.stop else np.nan))
T = pd.DataFrame(rows)


def feasible_table():
    """Reachable tolerances: for the Aout design, tau2 is reachable if some k <= 30 has realised coverage (share of test rows with sse/nt <= tau2) >= 1 - alpha
    on the evaluated rows (hindsight, not available to an evaluator).  One value per board x split x imputer x tau2."""
    out = {}
    for b in sorted(T.board.unique()):
        for s in ("lofo", "temporal"):
            if not os.path.exists(f"results/raw/{b}__{s}__z.records.parquet"):      # helm_lite has no dates, hence no temporal split
                continue
            for im in ("fa", "ens"):
                d = pd.read_parquet(f"results/raw/{b}__{s}__z.records.parquet", filters=[("sel", "==", "Aout"), ("imp", "==", im)])
                d = d[(d.draw == 0) & (d.k <= 30)]
                r = (d.sse / d.nt).values
                for tau2 in TOL:
                    cov = d.assign(ok=(r <= tau2 + 1e-12)).groupby("k").ok.mean()
                    out[(b, s, im, tau2)] = bool((cov >= 1 - ALPHA - 1e-12).any())
    return out


FEAS = feasible_table()
T["feasible"] = [FEAS.get((b, s, im, min(TOL, key=lambda x: abs(x - t))), False) for b, s, im, t in zip(T.board, T.split, T.imp, T.tau2)]
T["cover_ok"] = np.where(T.nominal.notna() & T.coverage.notna(), (T.coverage >= T.nominal - 0.05).astype(float), np.nan)
T["reach_ok"] = np.where(T.nominal.notna() & T.feasible, np.nan_to_num(T.cover_ok, nan=0.0), np.nan)    # reachable tolerance: stops with coverage >= nominal - 0.05
T = T.sort_values(["board", "split", "imp", "rule", "tau2"], ascending=[True, True, True, True, False])
T.to_csv(FT + "stopping_rules.csv", index=False)

V = []
for (b, s, im, ru, src), g in T[T.nominal.notna()].groupby(["board", "split", "imp", "rule", "source"]):
    n = len(g); ns = int(g.coverage.notna().sum()); ok = int((g.cover_ok == 1).sum())
    V.append(dict(board=b, split=s, imp=im, rule=ru, source=src, n_tol=n, n_tol_stop=ns, n_cover_ok=ok,
                  cover_ok_stop=ok / ns if ns else np.nan, cover_ok_all=ok / n,
                  n_feasible=int(g.feasible.sum()), n_reach_ok=int((g.reach_ok == 1).sum()),
                  pass_reach=(bool((g.reach_ok == 1).sum() / g.feasible.sum() >= 0.75) if g.feasible.sum() else np.nan),
                  pass_stop=bool(ns and ok / ns >= 0.75), pass_all=bool(ok / n >= 0.75),
                  mean_cov=g.coverage.mean(), mean_stop_rate=g.stop_rate.mean()))
pd.DataFrame(V).to_csv(FT + "stopping_rules_verdict.csv", index=False)
print(pd.DataFrame(V).round(2).to_string())
