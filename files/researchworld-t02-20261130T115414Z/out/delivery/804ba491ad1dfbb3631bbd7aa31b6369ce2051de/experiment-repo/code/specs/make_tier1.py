"""Generate the run lists of the confirmatory MLP sweeps (seeds >= 100) and pack them into jobs.

usage (from the repo root):  python3 code/specs/make_tier1.py [--group NAME ...]
Writes code/specs/jobs/<job>.json (a run list for `python3 -m grokscale.run`) and code/specs/jobs/index.json
(job name, run count, worst-case seconds, output file).  Groups:
  primary   primary cell (f=0.3, eta=1e-3, lambda=1), 9 widths, 10 seeds; tau_cap 90 for d<=48        (claim C1)
  main      scope arms: f=0.5 (lambda=1) and lambda=3 (f=0.3) at d=64,128,256, 5 seeds                (claim C1 scope)
  mup       mu-P-like replicate of the primary cell at fixed eta*lambda, 10 seeds; the P5 slice is d = 64, 128, 256 (jobs
            of the other widths are marked `cut` in index.json and are not launched unless named)           (claim C2)
  mup_lr    mu-P-like with the decay of W1, W2 scaled with the lr (lr-only version)                 (claim C2)
  lrmult    learning-rate multiplier at fixed eta*lambda: d=64 (eta x m), d=256 (eta / m); post=2000 steps after t_gen (norm plateau)  (claim C2/C3)
  lrmult_b  the same at d=64 with m=3 and at d=128 with m=2, 4 (collapse test: same exponent b at two widths)   (claim C2/C3)
  initscale init x0.5 and x2 at d=128, standard parametrization (separates init from lr in the mu-P-like arm)  (claim C2)
  ext1_d64, ext1_d256, ext1_d256lr   extension step 1 of P5/P3 (PREDICTIONS A6.1, A7.1, A8: ext1_d64 alone if sigma_256 <= sigma_64 / 2, else all three, in the order d64, d256 (cells), d256lr (slowed lr points, last: A8.4)): seeds 110-119 in the four contrast cells (standard and mu-P-like, d = 64, 256), seeds 105-119 per multiplier of the lr arm
            (d=64 m=2,4,6; d=256 m=2,4); marked `cut` (deferred): launched by name only if P5 is undecided at 10 seeds
  ext2_d64, ext2_d256, ext2_d256lr   extension step 2 (seeds 120-129 in the same cells and arm points); deferred, only if P5 is still undecided at 20 seeds
  scope     the primary cell with another operation (a-b, a*b mod 97) or another prime (a+b mod 113), d=64,128,256, 10 seeds    (claim C1 scope; results/SCOPE_PLAN.md)
  p2_d16    d=16 with the cap raised to tau=180 (capacity-wall check)                                       (claim C1/C5)
  etalam    eta-vs-lambda arm at fixed eta*lambda (floor cross-check)     (claims C1/C3)
  plateau   relaxed-norm runs (random labels below capacity, init scale 0.5/1/2, standard and mu-P-like)   (claim C4: E2a)
  interv    rescale / matched rescale at t_fit                           (claim C4)
  interv_constrained  constrained-norm runs at t_fit (floor of C3); needs results/theta_c.json
The step cap is set in tau units: tau_cap = 30  ->  cap = 30 / (eta*lambda) steps.
"""
import argparse, json, math, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "code"))
from grokscale import run as R, train as T

P5_WIDTHS = (64, 128, 256)                               # the 4x width range of the P5 contrast (PREDICTIONS A4.1)
WIDTHS = [24, 32, 48, 64, 96, 128, 192, 256, 320]       # d=320 has 0.97e6 parameters (the largest MLP under the 1e6 limit)
FS = [0.2, 0.3, 0.5]
SEEDS = list(range(100, 105))
SEEDS_PRIMARY = list(range(100, 110))                    # the primary cell (f=0.3, lambda=1) and its mu-P-like replicate get 10 seeds (power, see tier0_summary.md)
SCOPE_TASKS = (("sub", 97), ("mul", 97), ("add", 113))   # second operation (a - b), third operation (a * b), second prime
TAU_CAP = 30.0
TAU_CAP_LONG = 90.0                                      # d <= 48 in the primary cell: "no generalisation" must not be a cap artefact
TAU_CAP_MUP = 60.0                                       # mu-P-like arm: the delay may lengthen at the large widths
SEC_PER_RUN_STEP, JOB_BUDGET = R.SEC_PER_RUN_STEP, R.JOB_BUDGET


def cap_of(lr, wd, tau=TAU_CAP):
    return int(round(tau / (lr * wd)))


def mlp(d, f, lr, wd, seed, arm, tag, tau=TAU_CAP, p=97, op="add", **kw):
    return dict(arch="mlp", p=p, d=d, f=f, op=op, seed=seed, lr=lr, wd=wd, cap=cap_of(lr, wd, tau), arm=arm, tag=tag, **kw)


def groups(theta_c):
    g = {}
    # primary cell: f=0.3, eta=1e-3, lambda=1 (eta*lambda = 1e-3), standard parametrization, 10 seeds
    g["primary"] = [mlp(d, 0.3, 1e-3, 1.0, s, "main", "t1_main", tau=TAU_CAP_LONG if d <= 48 else TAU_CAP) for d in WIDTHS for s in SEEDS_PRIMARY]
    # scope arm (results/SCOPE_PLAN.md): the primary cell with another operation or another prime, d = 64, 128, 256, 10 seeds, tau_cap 30 as in the primary cell
    g["scope"] = [mlp(d, 0.3, 1e-3, 1.0, s, "scope", "t1_scope", p=p, op=op) for (op, p) in SCOPE_TASKS for d in P5_WIDTHS for s in SEEDS_PRIMARY]
    g["main"] = [mlp(d, f, 1e-3, wd, s, "main", "t1_main") for d in P5_WIDTHS for f, wd in ((0.5, 1.0), (0.3, 3.0)) for s in SEEDS]
    # mu-P-like at fixed eta*lambda (Adam step of W1, W2 x 128/d, decay unchanged), same widths and seeds as the primary cell
    g["mup"] = [mlp(d, 0.3, 1e-3, 1.0, s, "control", "t1_mup", tau=TAU_CAP_LONG if d <= 48 else TAU_CAP_MUP, param="mup") for d in WIDTHS for s in SEEDS_PRIMARY]
    # lr-only version: the decay of W1, W2 is scaled with the lr (what AdamW with a per-group lr does), eta*lambda of W1, W2 falls as 1/d
    g["mup_lr"] = [mlp(d, 0.3, 1e-3, 1.0, s, "control", "t1_mup_lr", tau=TAU_CAP_MUP, param="mup_lr") for d in (32, 64, 128, 256) for s in SEEDS]
    g["etalam"] = [mlp(d, 0.3, lr, wd, s, "etalam", "t1_etalam") for d in (64, 128, 256)
                   for lr, wd in ((3e-3, 1.0), (1e-2, 1.0), (1e-3, 10.0)) for s in SEEDS]
    # learning-rate multiplier at fixed eta*lambda = 1e-3: eta = m*1e-3, lambda = 1/m (d=64, m>1) and the reverse at d=256 (m>1: eta = 1e-3/m, lambda = m)
    g["lrmult"] = [mlp(64, 0.3, m * 1e-3, 1.0 / m, s, "lrmult", "t1_lrmult") for m in (2, 4, 6) for s in SEEDS] + \
                  [mlp(256, 0.3, 1e-3 / m, float(m), s, "lrmult", "t1_lrmult") for m in (2, 4) for s in SEEDS]
    for r in g["lrmult"]: r["post"] = 2000          # ||theta|| at t_gen + 2000 (relaxed plateau, PREDICTIONS A3.4)
    for name, cs, ls in (("ext1", range(110, 120), range(105, 120)), ("ext2", range(120, 130), range(120, 130))):
        for dd, lr_ms in ((64, (2, 4, 6)), (256, (2, 4))):       # split by width: PREDICTIONS A7.1 extends only d = 64 when P6 holds, else both widths
            cells = [mlp(dd, 0.3, 1e-3, 1.0, sd, "main", "t1_main") for sd in cs] + [mlp(dd, 0.3, 1e-3, 1.0, sd, "control", "t1_mup", tau=TAU_CAP_MUP, param="mup") for sd in cs]
            if dd == 64:
                g[f"{name}_d64"] = cells + [mlp(64, 0.3, m * 1e-3, 1.0 / m, sd, "lrmult", "t1_lrmult", post=2000) for m in lr_ms for sd in ls]
            else:       # A8.4 order inside a step: d = 256 cells (b), then the slowed d = 256 lr points last (c)
                g[f"{name}_d256"] = cells
                g[f"{name}_d256lr"] = [mlp(256, 0.3, 1e-3 / m, float(m), sd, "lrmult", "t1_lrmult", post=2000) for m in lr_ms for sd in ls]
    g["lrmult_b"] = [mlp(64, 0.3, 3e-3, 1.0 / 3, s, "lrmult", "t1_lrmult", post=2000) for s in SEEDS] + \
                    [mlp(128, 0.3, m * 1e-3, 1.0 / m, s, "lrmult", "t1_lrmult", post=2000) for m in (2, 4) for s in SEEDS]
    g["initscale"] = [mlp(128, 0.3, 1e-3, 1.0, s, "control", "t1_init", alpha=al) for al in (0.5, 2.0) for s in SEEDS]
    g["p2_d16"] = [mlp(16, 0.3, 1e-3, 1.0, s, "main", "t1_main", tau=180.0) for s in SEEDS]
    # relaxed-norm runs for E2a: random labels on N=600 pairs (below capacity at every width), same eta, lambda; no stop on fit, fixed 12000 steps (tau=12)
    g["plateau"] = [dict(arch="mlp", p=97, d=d, task="random_labels", n_pairs=600, f=600 / 97 ** 2, seed=s, lr=1e-3, wd=1.0, alpha=al, cap=12000, stop="cap", arm="plateau",
                         tag="t1_plateau", param=par) for d in WIDTHS for s in (200, 201) for al in (0.5, 1.0, 2.0) for par in ("standard",)] + \
                   [dict(arch="mlp", p=97, d=d, task="random_labels", n_pairs=600, f=600 / 97 ** 2, seed=s, lr=1e-3, wd=1.0, alpha=1.0, cap=12000, stop="cap", arm="plateau",
                         tag="t1_plateau", param="mup") for d in WIDTHS for s in (200, 201)]
    # interventions at t_fit (primary cell, 3 seeds): rescale by s with a scale-matched twin (lr x s, decay / s)
    g["interv"] = [mlp(d, 0.3, 1e-3, 1.0, sd, a, "t1_interv", event=ev(sc)) for d in (64, 128) for sd in SEEDS[:3] for sc in (0.1, 0.5, 2.0)
                   for a, ev in (("rescale", lambda sc: {"at": "fit", "s": sc}), ("rescale_matched", lambda sc: {"at": "fit", "s": sc, "lr_m": sc, "wd_m": 1.0 / sc}))]
    iv = []
    for d in (64, 128, 256):          # constrained-norm arms need theta_c (results/theta_c.json, from exploratory seeds only)
        if d not in theta_c: continue
        tc = theta_c[d]
        for s in SEEDS[:3]:
            for rr in (0.8, 1.0, 1.2):
                iv.append(mlp(d, 0.3, 1e-3, 1.0, s, "constrained", "t1_interv", event={"at": "fit", "R": rr * tc, "R_over_thetac": rr, "theta_c": tc}))
                if rr != 1.0:       # at R = theta_c the constant-angular-lr arm is the same run (lr_m = R/theta_c = 1)
                    iv.append(mlp(d, 0.3, 1e-3, 1.0, s, "constrained_angular", "t1_interv",
                                  event={"at": "fit", "R": rr * tc, "lr_m": rr, "R_over_thetac": rr, "theta_c": tc}))
    g["interv_constrained"] = iv
    return g


PROBE_WIDTHS = WIDTHS[:-1]      # the probe jobs of widths 24..256 were started before d=320 was added to the grid; d=320 is the separate job probe_x_00


def probe_jobs(widths=None, prefix="probe_mlp_"):
    """Capacity-probe curves (MLP): one curve per (width, weight decay in {1.0 (C_eff), 0.0 (C_0)}), packed by worst-case cost."""
    cost = lambda d: 3 * 2 * 10000 * SEC_PER_RUN_STEP["mlp"] * d
    curves = sorted(((d, wd) for d in (widths or PROBE_WIDTHS) for wd in (1.0, 0.0)), key=lambda c: -c[0]); jobs = []
    for c in curves:
        for j in jobs:
            if j["cost"] + cost(c[0]) <= JOB_BUDGET: j["curves"].append(c); j["cost"] += cost(c[0]); break
        else: jobs.append(dict(curves=[c], cost=cost(c[0])))
    return {f"{prefix}{i:02d}": dict(group="probe", kind="probe", out=f"results/{prefix}{i:02d}.jsonl", n_runs=sum(1 for _ in j["curves"]),
                                       worst_case_s=round(j["cost"]), cmd=["grokscale.probe", f"../results/{prefix}{i:02d}.jsonl", "--arch", "mlp", "--curves",
                                       ",".join(f"{d}:{wd}" for d, wd in j["curves"])]) for i, j in enumerate(jobs)}


def pack(runs, name):
    """Batches (equal arch,p,d,ntr,cap,stop; <= smax runs, smax from the width and cap) packed into jobs of <= JOB_BUDGET worst-case s."""
    batches = []
    byd = {}
    for r in runs: byd.setdefault((r["d"], r["cap"], round(r["f"] * r["p"] ** 2), r["p"], r["op"]), []).append(r)
    for (d, cap, *_), rs in sorted(byd.items(), key=lambda kv: (-kv[0][0] * kv[0][1], str(kv[0]))):
        sm = R.smax_of('mlp', d, cap)
        for i in range(0, len(rs), sm): batches.append(rs[i:i + sm])
    cost = lambda b: SEC_PER_RUN_STEP["mlp"] * b[0]["d"] * b[0]["cap"] * len(b)
    jobs = []
    for b in sorted(batches, key=cost, reverse=True):          # first-fit decreasing
        for j in jobs:
            if j["cost"] + cost(b) <= JOB_BUDGET: j["batches"].append(b); j["cost"] += cost(b); break
        else:
            jobs.append(dict(batches=[b], cost=cost(b)))
    return [dict(name=f"{name}_{i:02d}", runs=[r for b in j["batches"] for r in b], cost=j["cost"]) for i, j in enumerate(jobs)]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--group", nargs="*", default=None); a = ap.parse_args()
    tcf = os.path.join(ROOT, "results", "theta_c.json")
    theta_c = {int(k): v for k, v in json.load(open(tcf)).items()} if os.path.exists(tcf) else {}
    outdir = os.path.join(ROOT, "code", "specs", "jobs"); os.makedirs(outdir, exist_ok=True)
    idx_file = os.path.join(outdir, "index.json")
    index = json.load(open(idx_file)) if os.path.exists(idx_file) else {}
    for name, runs in groups(theta_c).items():
        if a.group and name not in a.group: continue
        if not runs: print("skip", name, "(no runs; missing theta_c?)"); continue
        ids = [T.run_id({**T.DEFAULTS, **r}) for r in runs]; assert len(set(ids)) == len(ids), name
        for k in [k for k, v in index.items() if v["group"] == name]:       # a regenerated group replaces its old jobs
            os.path.exists(os.path.join(ROOT, index[k]["spec"])) and os.remove(os.path.join(ROOT, index[k]["spec"])); del index[k]
        for j in pack(runs, name):
            cut = (name == "mup" and not any(r["d"] in P5_WIDTHS for r in j["runs"])) or name.startswith("ext")
            fn = f"code/specs/jobs/{j['name']}.json"; json.dump(j["runs"], open(os.path.join(ROOT, fn), "w"))
            index[j["name"]] = dict(group=name, spec=fn, out=f"results/{j['name']}.jsonl", n_runs=len(j["runs"]), worst_case_s=round(j["cost"]),
                                  **({"cut": ("PREDICTIONS A6.1: deferred extension step, launched only if P5 is undecided at the preceding look" if name.startswith("ext") else
                                              "PREDICTIONS A4.1: the P5 slice is d = 64, 128, 256; launch by name if budget remains")} if cut else {}))
        print(name, len(runs), "runs ->", sum(1 for k, v in index.items() if v["group"] == name), "jobs")
    if a.group and "probe" in a.group:           # explicit only: the probe jobs of widths 24..256 are already running
        index.update(probe_jobs()); print("probe", len(probe_jobs()), "jobs")
    if not a.group or "probe" in a.group:
        index.update(probe_jobs([320], "probe_x_"))
    for k, v in index.items():
        if "cmd" not in v: v["cmd"] = ["grokscale.run", "../" + v["spec"], "../" + v["out"], "--threads", "1"]
    json.dump(index, open(idx_file, "w"), indent=1)


if __name__ == "__main__":
    main()
