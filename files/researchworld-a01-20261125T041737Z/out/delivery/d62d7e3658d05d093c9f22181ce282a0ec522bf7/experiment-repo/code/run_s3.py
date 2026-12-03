"""S3 (exploratory): historical replay of the OLL by Submission Date. At the end of every submission date d the field is every model submitted on or before d (the 12 models
without a date are left out). Leader of the field under the official mean, and under max, median, min (k-th largest of the 6 task scores), z-mean (sd of the field at d), Borda,
plurality (strict task winners, ties split) and Copeland. Output: results/s3_dates.csv (leader name per rule and date), results/s3_events.csv (each change of the mean-rule leader:
margin over the previous leader and per-task differences, breadth and concentration of the gain), results/s3_summary.csv. Usage: run_s3.py
Caveats: the field is survivor-biased (only models that stayed on the board); the date is when the model was submitted to the leaderboard, not when it was released."""
import os, sys, numpy as np, pandas as pd
from run_grid import OLL_T
from load_data import *
from cfp import borda_scores, kth_largest
from cfp_ordinal import copeland_scores, plurality_shares
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
df = load_oll(); df = df[df["Submission Date"].astype(str).str.len() > 0].copy()
df["d"] = pd.to_datetime(df["Submission Date"]); df = df.sort_values("d", kind="stable").reset_index(drop=True)
S = df[OLL_T].values; names = df.fullname.values; dates = sorted(df.d.unique())
RULES = ["mean", "zmean", "max", "median", "min", "borda", "plurality", "copeland"]
def leaders(Sd):
    sig = Sd.std(0); sig[sig == 0] = 1; out = {}
    ag = {"mean": Sd.mean(1), "zmean": (Sd / sig).sum(1), "max": kth_largest(Sd, 1), "median": kth_largest(Sd, 4), "min": kth_largest(Sd, 6), "borda": borda_scores(Sd),
          "plurality": plurality_shares(Sd).sum(1), "copeland": copeland_scores(Sd)}
    for k, a in ag.items(): out[k] = int(np.argmax(a))   # first (earliest-submitted) among exact ties
    return out
rows = []
for d in dates:
    m = int((df.d <= d).sum()); L = leaders(S[:m]); rows.append(dict(date=str(pd.Timestamp(d).date()), n_models=m, **{f"lead_{k}": names[v] for k, v in L.items()}, **{f"idx_{k}": v for k, v in L.items()}))
D = pd.DataFrame(rows)
ev = []; prev = None
for i, r in D.iterrows():
    cur = r.idx_mean
    if prev is not None and cur != prev:
        m = r.n_models; a = S[cur]; b = S[prev]; diff = a - b; pos = np.clip(diff, 0, None)
        e = dict(date=r.date, new_leader=names[cur], prev_leader=names[prev], margin_points=float(a.mean() - b.mean()), n_tasks_improved=int((diff > 0).sum()),
                 top_task_share=float(pos.max() / pos.sum()) if pos.sum() > 0 else np.nan, hhi=float(((pos / pos.sum()) ** 2).sum()) if pos.sum() > 0 else np.nan,
                 **{f"diff_{t}": float(x) for t, x in zip(OLL_T, diff)})
        for k in RULES[1:]: e[f"also_leads_{k}"] = bool(r[f"idx_{k}"] == cur)
        ev.append(e)
    prev = cur
E = pd.DataFrame(ev)
summ = []
for k in RULES:
    ix = D[f"idx_{k}"].values
    summ.append(dict(rule=k, n_dates=len(D), n_leader_changes=int((ix[1:] != ix[:-1]).sum()), frac_dates_leader_differs_from_mean=float((ix != D.idx_mean.values).mean()),
                     frac_mean_events_also_led=(float(E[f"also_leads_{k}"].mean()) if k != "mean" and len(E) else (1.0 if k == "mean" else np.nan)), n_mean_events=len(E)))
pd.DataFrame(summ).to_csv(os.path.join(R, "s3_summary.csv"), index=False); D.drop(columns=[c for c in D.columns if c.startswith("idx_")]).to_csv(os.path.join(R, "s3_dates.csv"), index=False); E.to_csv(os.path.join(R, "s3_events.csv"), index=False)
print(pd.DataFrame(summ).to_string()); print(E[["date", "new_leader", "margin_points", "n_tasks_improved", "top_task_share"]].to_string())
