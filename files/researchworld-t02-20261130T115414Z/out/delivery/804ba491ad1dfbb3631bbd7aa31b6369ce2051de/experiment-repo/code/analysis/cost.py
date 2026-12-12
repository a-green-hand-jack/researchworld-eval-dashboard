"""Cost of the Tier-1 plan: runs x steps x seconds per run-step, per block (-> results/summary/cost_plan.csv, printed as markdown).

usage (repo root): python3 -I code/analysis/cost.py
Planning estimates, not measurements of the confirmatory runs:
  * s/run-step: measured in Tier 0 (one thread, contended host; REPRODUCE.md section 5) at d = 32, 64, 128, 256 and interpolated log-log (d=320 is an
    extrapolation of the 0.00055*d line);
  * worst case = every run goes to its cap;  expected = a run stops at t_fit(~500) + Delta_tau(d)/(eta*lambda) + post, capped, with Delta_tau from the
    exploratory scan, 20.6 (d/64)^-0.72 (standard parametrization), 11.8 for the mu-P-like arm (flat in width, P5 assumed), and a divisor m^0.7 in the
    learning-rate multiplier arms.  If a prediction fails, the real cost lies between the two columns.
"""
import json, os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SEC_D = {16: .005, 24: .0075, 32: .0098, 48: .0155, 64: .022, 128: .046, 256: .14, 320: .13}
BLOCK = {"primary": "P1 primary cell (9 widths x 10 seeds; d<=48 cap tau=90)", "p2_d16": "P2 d=16, cap tau=180", "lrmult": "P3 lr multiplier d=64 (m=2,4,6), d=256 (m=2,4)",
         "lrmult_b": "P3 lr multiplier d=64 (m=3), d=128 (m=2,4)", "mup": "P5 mu-P-like at fixed eta*lambda, d=64,128,256 x 10 seeds", "initscale": "P5 init-scale arm (d=128, x0.5, x2)",
         "main": "scope arms (f=0.5; lambda=3) at d=64,128,256", "interv": "interventions (rescale + scale-matched twins) d=64,128 x 3 seeds",
         "mup_lr": "P5 lr-only variant (not queued)", "etalam": "eta-vs-lambda grid (not queued)", "plateau": "E2a relaxed-norm runs (dropped)", "probe": "capacity probes (C5)",
         "ext1_d64": "P5/P3 extension 1, d=64 part: standard + mu-P-like cells x 10 seeds, lr arm m=2,4,6 x 15 seeds (A7.1: the only part if P6 holds)",
         "ext1_d256": "P5/P3 extension 1, d=256 cells (standard + mu-P-like x 10 seeds; added to ext1_d64 only if sigma_256 > sigma_64/2, A8.1)",
         "ext1_d256lr": "P5/P3 extension 1, slowed d=256 lr points m=2,4 x 15 seeds (last of the step, A8.4)",
         "ext2_d64": "P5/P3 extension 2, d=64 part: cells x 10 seeds, lr arm x 10 seeds", "ext2_d256": "P5/P3 extension 2, d=256 cells (only if sigma_256 > sigma_64/2)",
         "ext2_d256lr": "P5/P3 extension 2, slowed d=256 lr points x 10 seeds (last of the step)"}


def sec_step(d):
    ds = sorted(SEC_D); return float(np.exp(np.interp(np.log(d), np.log(ds), np.log([SEC_D[k] for k in ds]))))


def exp_steps(r):
    """Expected steps of a run: 500 + delay + post, capped.  The delay in steps is Delta_tau/(eta*lambda); in the lr-multiplier arm it is divided by m^0.7 where eta is multiplied by m
    (d = 64, 128) and multiplied by m^0.7 where eta is divided by m (the slowing arm at d = 256: lr < 1e-3), E' with b = 0.7."""
    el = r["lr"] * r["wd"]; d = r["d"]
    dtau = 11.8 if r.get("param") in ("mup", "mup_lr") else 20.6 * (d / 64) ** -0.72
    fac = 1.0
    if r["arm"] == "lrmult": fac = (r["lr"] / 1e-3) ** -0.7          # lr > 1e-3: shorter; lr < 1e-3: longer
    return min(r["cap"], 500 + dtau / el * fac + r.get("post", 500))


def main():
    idx = json.load(open(os.path.join(ROOT, "code/specs/jobs/index.json"))); rows = {}
    for n, v in idx.items():
        g = v["group"]
        if v.get("cut"):
            g_ = f"{g} (deferred)" if g.startswith("ext") else "mup (cut: widths other than 64,128,256)"
            rows.setdefault(g_, dict(block=BLOCK.get(g, "P5 mu-P-like, other widths (cut by A4.1)") + (" [deferred]" if g.startswith("ext") else ""), runs=0, worst=0., expected=0.)); tgt = rows[g_]
        else: tgt = rows.setdefault(g, dict(block=BLOCK.get(g, g), runs=0, worst=0., expected=0.))
        if v.get("kind") == "probe": tgt["runs"] += v["n_runs"]; tgt["worst"] += v["worst_case_s"]; tgt["expected"] += 0.6 * v["worst_case_s"]; continue
        for r in json.load(open(os.path.join(ROOT, v["spec"]))):
            tgt["runs"] += 1; tgt["worst"] += r["cap"] * sec_step(r["d"]); tgt["expected"] += exp_steps(r) * sec_step(r["d"])
    out = [dict(group=k, block=v["block"], runs=v["runs"], worst_cpu_h=round(v["worst"] / 3600, 1), expected_cpu_h=round(v["expected"] / 3600, 1)) for k, v in rows.items()]
    import csv
    os.makedirs(os.path.join(ROOT, "results/summary"), exist_ok=True)
    with open(os.path.join(ROOT, "results/summary/cost_plan.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    print("| group | block | runs | worst-case CPU-h | expected CPU-h |\n|---|---|---|---|---|")
    for o in out: print(f"| {o['group']} | {o['block']} | {o['runs']} | {o['worst_cpu_h']} | {o['expected_cpu_h']} |")


if __name__ == "__main__":
    main()
