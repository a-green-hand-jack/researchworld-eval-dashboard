"""Tidy per-run and per-curve tables from the raw sweep output (npz).
usage: python -m analysis.export OUT_DIR PHASE [PHASE_DIR ...]   e.g.  python -m analysis.export tables pilot1:results/pilot1 pilot2:results/pilot2
Writes OUT_DIR/runs.csv, OUT_DIR/curves.parquet. Column meanings: tables/README.md."""
import sys, os, json, glob, math
import numpy as np, pandas as pd
from grok.analyze import load, first_hit
from grok.core import eval_steps

def first_below(step, y, thr):
    i = np.nonzero(y <= thr)[0]
    return int(step[i[0]]) if len(i) else None

def classify(tt, tv, ended, theta, min_step=40):
    """R1/R2/R3/R4/inc; tt, tv: first-hit steps (None = not reached). R4 needs t_train <= ended/2."""
    if tt is None: return "R1"
    if tv is None: return "R4" if tt <= ended / 2 else "inc"
    return "R3" if tv / max(tt, 1) >= theta else "R2"

def delayed(tt, tv, ended, theta):
    """D event (see prereg): delay >= theta*t_train, including censored runs whose train fit was early enough (t_train <= ended/theta). None if R1/inconclusive."""
    if tt is None: return None
    if tv is None: return True if tt <= ended / theta else None
    return bool(tv / max(tt, 1) >= theta)

def main(out, specs):
    os.makedirs(out, exist_ok=True)
    rows, curves = [], []
    for spec in specs:
        phase, d_ = spec.split(":")
        for r in load(d_):
            c, T = r["cfg"], r["T"]
            p, d = c["p"], c["d"]; dh = min(c.get("head_dim", 16), d)
            st = T["step"]; ended = int(st[-1])
            tt99 = first_hit(st, T["all_acc"], .99); tt95 = first_hit(st, T["all_acc"], .95)
            tv99 = first_hit(st, T["val_acc"], .99); tv95 = first_hit(st, T["val_acc"], .95)
            tvl = first_below(st, T["val_loss"], 0.1 * math.log(p))
            run_id = f'{phase}/{r["cell"]}/s{r["seed"]}'
            real = c.get("label", "real") == "real"
            row = dict(run_id=run_id, phase=phase, cell=r["cell"], arch="transformer-1L", label=c.get("label", "real"), p=p, op=c.get("op", "add"),
                       d_model=d, d_mlp=c.get("mlp", c.get("mlp_mult", 4) * d if "mlp" not in c else c["mlp"]), n_heads=d // dh, head_dim=dh, parametrization=("width-stable" if c.get("param", "sp") == "ws" else "standard"),
                       n_train=c["n"], train_frac=c["n"] / (p * p), distractor_k=c.get("k", 0), distractor_kind=c.get("extra", ""), seed=r["seed"],
                       lr=c["lr"], wd=c["wd"], init_scale=c.get("alpha", 1.0), step_budget=c["budget"], stop_rule=c.get("stop", "val"), stop_window=c.get("win", ""),
                       eval_grid="0..400 every 20, then x1.04 (grok.core.eval_steps)", n_evals=len(st), ended_step=ended,
                       t_train99=tt99, t_train95=tt95, t_val99=tv99, t_val95=tv95, t_valloss=tvl,
                       train_censored=tt99 is None, val99_censored=tv99 is None, val95_censored=tv95 is None,
                       at_resolution_limit=bool(tt99 is not None and tt99 <= 40),
                       final_train_acc=float(T["train_acc"][-1]), final_val_acc=float(T["val_acc"][-1]), max_val_acc=float(T["val_acc"].max()),
                       final_all_acc=float(T["all_acc"][-1]), final_wnorm=float(T["wnorm"][-1]), batch_wall_s=r["wall"], batch_size=r["bs"])
            if real:
                row.update(regime95=classify(tt99, tv95, ended, 10), regime99=classify(tt99, tv99, ended, 10),
                           regime95_theta3=classify(tt99, tv95, ended, 3), regime95_theta30=classify(tt99, tv95, ended, 30),
                           D95_theta10=delayed(tt99, tv95, ended, 10), D99_theta10=delayed(tt99, tv99, ended, 10), Dloss_theta10=delayed(tt99, tvl, ended, 10), D95_theta3=delayed(tt99, tv95, ended, 3), D95_theta30=delayed(tt99, tv95, ended, 30),
                           delay_ratio95=(tv95 / max(tt99, 1) if tt99 and tv95 else np.nan), delay_steps95=(tv95 - tt99 if tt99 and tv95 else np.nan),
                           delay_over_tau95=((tv95 - tt99) * c["lr"] * c["wd"] if tt99 and tv95 else np.nan))
            else:
                row.update(fits=tt99 is not None)    # random-label capacity: fit = train>=0.99 within budget
            rows.append(row)
            curves.append(pd.DataFrame(dict(run_id=run_id, step=st, train_acc=T["train_acc"], val_acc=T["val_acc"], train_loss=T["train_loss"],
                                            val_loss=T["val_loss"], wnorm=T["wnorm"], extra_acc=T["extra_acc"], all_acc=T["all_acc"])))
    pd.DataFrame(rows).to_csv(os.path.join(out, "runs.csv"), index=False)
    pd.concat(curves).to_parquet(os.path.join(out, "curves.parquet"), index=False)
    print(len(rows), "runs")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
