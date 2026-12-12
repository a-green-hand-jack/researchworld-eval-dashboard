"""Collect every results/*.jsonl run record into the delivered tables.

  results/runs.csv     one row per run (config, seed set, arm, t_fit, t_gen, delta, delta_tau, class, censoring, norms, intervention)
  results/curves.parquet   per-run logged series every 50 steps: run_id, step, train_acc, val_acc, train_loss, val_loss, norm, group norms

usage (repo root): python3 code/analysis/export.py            Definitions live in analysis/common.py (docstrings).
"""
import glob, hashlib, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from analysis import common as C
from grokscale import models as M

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")


def _norm_at(r, s):
    """||theta|| at t_gen + post (post = steps run after generalisation: 500 by default, 2000 in the learning-rate multiplier arm); NaN if the run did not generalise."""
    if r["t_gen"] is None: return np.nan
    hit = [row[5] for row in r["log"] if row[0] == r["t_gen"] + s.get("post", 500)]
    return hit[0] if hit else np.nan


def seed_set(seed, task):
    if seed < 3: return "exploratory"
    if 10 <= seed < 20: return "noise_pilot"
    if 100 <= seed < 200: return "confirmatory"
    if 200 <= seed < 300: return "probe"
    return "other"


def read_records(pattern):
    seen, recs = set(), []
    for fn in sorted(glob.glob(pattern)):
        for ln in open(fn):
            r = json.loads(ln)
            if r.get("kind") == "capacity" or r["id"] in seen: continue      # a run finished twice after a resume is kept once
            seen.add(r["id"]); r["file"] = os.path.basename(fn); recs.append(r)
    return recs


def runs_table(recs):
    rows = []
    for r in recs:
        s = r["spec"]; ev = s.get("event") or {}
        param = {"mup": "muP", "mup_lr": "muP_lr"}.get(s.get("param")) or ("omnigrok" if s["alpha"] != 1.0 else "standard")
        N = int(s["n_pairs"]) if s["task"] == "random_labels" else int(s["f"] * s["p"] ** 2)
        rows.append(dict(
            run_id=r["id"], arch="transformer" if s["arch"] == "tf" else "mlp", width=s["d"], params=M.n_params(s["arch"], s["p"], s["d"]), p=s["p"], op=s["op"], task=s["task"],
            f=s["f"] if s["task"] != "random_labels" else np.nan, N_train=N, eta=s["lr"], lam=s["wd"], eta_lam=s["lr"] * s["wd"],
            param=param, alpha_init=s["alpha"], seed=s["seed"], seed_set=seed_set(s["seed"], s["task"]), arm=s.get("arm", "main"), tag=s["tag"],
            t_cap=s["cap"], stop=s["stop"], t_fit=r["t_fit"] if r["t_fit"] is not None else np.nan, t_gen=r["t_gen"] if r["t_gen"] is not None else np.nan,
            norm_fit=r["norm_fit"], norm_gen=r["norm_gen"], norm_end=r["log"][-1][5], post=s.get("post", 500), norm_post=_norm_at(r, s), status=r["status"], t_stop=r["t_stop"],
            ev_at=ev.get("at"), ev_s=ev.get("s"), ev_lr_m=ev.get("lr_m"), ev_wd_m=ev.get("wd_m"), ev_R=ev.get("R"), ev_R_over_thetac=ev.get("R_over_thetac"), ev_theta_c=ev.get("theta_c"),
            wall_s=round(r["wall"]), batch=r["batch"], config_hash=hashlib.md5(json.dumps(s, sort_keys=True).encode()).hexdigest()[:10], file=r["file"]))
    df = pd.DataFrame(rows)
    df["fit_censored"] = df.t_fit.isna(); df["gen_censored"] = df.t_gen.isna()
    df["delta"] = df.t_gen - df.t_fit; df["delta_tau"] = df.eta_lam * df.delta; df["tau_cap"] = df.eta_lam * df.t_cap
    df["regime_class"] = [C.classify_row(r.t_fit, r.t_gen, r.eta_lam) for r in df.itertuples()]
    rl = df.task == "random_labels"                      # capacity probes: no validation set is meaningful; only t_fit is defined
    df["regime_class"] = df.regime_class.astype(object).where(~rl, None); df["gen_censored"] = df.gen_censored.astype(object).where(~rl, None)
    df.loc[rl, ["delta", "delta_tau"]] = np.nan
    return df


def curves_table(recs):
    out = []
    for r in recs:
        g = np.array(r["log"], float); cols = ["step", "train_acc", "val_acc", "train_loss", "val_loss", "norm"] + [f"norm_{n}" for n in r["gnames"]]
        d = pd.DataFrame(g, columns=cols); d.insert(0, "run_id", r["id"]); out.append(d)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def main():
    recs = read_records(os.path.join(ROOT, "results", "*.jsonl"))
    df = runs_table(recs)
    df.sort_values(["arm", "arch", "param", "eta_lam", "f", "width", "seed"], inplace=True, na_position="last")
    df.to_csv(os.path.join(ROOT, "results", "runs.csv"), index=False)
    curves_table(recs).to_parquet(os.path.join(ROOT, "results", "curves.parquet"), index=False)
    print(len(df), "runs ->", os.path.join("results", "runs.csv"))


if __name__ == "__main__":
    main()
