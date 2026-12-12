"""Grid definition (DESIGN.md) -> task files per phase, with cost estimates from results/cost.csv.
  python3 plan.py <phase> <outdir_tasks>   phases: head, calib, grid, (ext phases are generated from analysis output)
A task = (ds, model, expl, m, i0, i1, k0, k1, space) -> one npz (pipeline.run_task). Instance i = i-th test row of the fixed
random permutation (pipeline.prepare); run k has its own seed (explain.run_seed), so adding instances or runs never changes
earlier ones."""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import explain as E, data as D

B = 50
CORE_BB = ["mlp", "svm"]; CALIB = ["lr", "rf", "gbm"]
DIM = {"german": 20, "pima": 8, "acs_income": 10, "acs_employment": 16, "acs_pubcov": 18, "acs_mobility": 21,
       "acs_wide20": 20, "acs_wide40": 40, "acs_wide60": 60}
HEAD_DS = list(DIM)                                    # all headline cells (default budget)
CALIB_DS = ["german", "acs_employment", "acs_mobility", "acs_wide40", "pima"]
GRID_DS = ["german", "acs_employment", "acs_wide40", "pima", "acs_income"]
N_HEAD, R_HEAD = 100, 10
N_GRID, R_GRID_LO, R_GRID_HI = 40, 20, 10
CHUNK_SEC = 600.0
COST = None

def default_m(expl, d):
    expl = expl[:-3] if expl.endswith("_rb") else expl
    return 500 if expl == "perm" else E.kernel_default_nsamples(d)
def rate(ds, model, expl):
    expl = expl[:-3] if expl.endswith("_rb") else expl
    global COST
    if COST is None:
        COST = pd.concat([pd.read_csv(f) for f in sorted(os.popen("ls " + os.path.dirname(__file__) + "/../results/cost/cost_*.csv").read().split())])
    c = COST[(COST.dataset == ds) & (COST.model == model) & (COST.explainer == expl) & (COST.mult_of_default == 1)]
    return float(c.rows_per_sec.iloc[0]) if len(c) else 1e5
def rows_per_run(expl, d, m):
    expl = expl[:-3] if expl.endswith("_rb") else expl
    if expl == "perm": return (m // (2 * d + 1)) * 2 * d * B + B + 1
    n = min(m, 2 ** d - 2); return n * B + 1
def est_sec(ds, model, expl, m, n_inst, n_runs):
    d = DIM[ds]; return n_inst * n_runs * rows_per_run(expl, d, m) / rate(ds, model, "kernel" if expl == "kernel_dflt" else expl)

def chunk(ds, model, expl, m, i0, i1, k0, k1, space="prob"):
    per = est_sec(ds, model, expl, m, 1, k1 - k0); step = max(1, int(CHUNK_SEC // max(per, 1e-9)))
    for a in range(i0, i1, step):
        yield dict(ds=ds, model=model, expl=expl, m=int(m), i0=a, i1=min(a + step, i1), k0=k0, k1=k1, space=space)

def head():
    for ds in HEAD_DS:
        d = DIM[ds]
        for model in CORE_BB:
            for expl in ("kernel_dflt", "kernel", "perm"):
                R = R_HEAD
                yield from chunk(ds, model, expl, default_m(expl, d), 0, N_HEAD, 0, R)

def calib():
    for ds in CALIB_DS:
        d = DIM[ds]
        for model in CALIB:
            for expl in ("kernel", "perm"):
                yield from chunk(ds, model, expl, default_m(expl, d), 0, N_HEAD, 0, R_HEAD)

def calib_logit():
    """Additive value function: LR in log-odds is recovered exactly by paired KernelSHAP and by permutation sampling (sanity)."""
    for ds in CALIB_DS:
        d = DIM[ds]
        for expl in ("kernel", "perm"):
            yield from chunk(ds, "lr", expl, default_m(expl, d), 0, N_HEAD, 0, R_HEAD, space="logit")

def grid_points(ds):
    d = DIM[ds]; D_ = E.kernel_default_nsamples(d)
    if D_ > 2 ** d - 2:                                    # low d: below-default budgets are below the enumeration size
        full = 2 ** d - 2
        return dict(kernel=[int(full * f) for f in (1 / 16, 1 / 8, 1 / 4, 1 / 2)], perm=[250, 1000, 2000, 4000])
    return dict(kernel=[int(D_ * f) for f in (0.25, 0.5, 2, 4)], perm=[int(D_ * f) for f in (0.5, 1, 2, 4)])

def grid():
    for ds in GRID_DS:
        d = DIM[ds]; gp = grid_points(ds); lowd = ds in ("pima", "acs_income")
        for model in CORE_BB:
            for expl in ("kernel", "perm"):
                top = max(gp[expl]); dm = default_m(expl, d)
                for m in gp[expl]:
                    R = R_GRID_HI if (m == top and not lowd) else R_GRID_LO
                    yield from chunk(ds, model, expl, m, 0, N_GRID, 0, R)
                yield from chunk(ds, model, expl, dm, 0, N_GRID, R_HEAD, R_GRID_LO)   # extra runs at the default (equal-compute)

# ---- phase 3: sequential extension, margin-stratified instances (DESIGN.md "Changes", 2026-12-04)
STRAT_DS = ["german", "acs_employment", "acs_wide40", "acs_wide60"]
POOL = {"german": 100, "acs_employment": 300, "acs_wide40": 300, "acs_wide60": 300}   # pool instances screened
MARGIN_EDGES = [0.0, 0.05, 0.10, 0.20, 0.40, 1.0001]; PER_BIN = 12
SCREEN_RUNS = (100, 104)                                                              # screening seeds: never used for scoring (runs 0-9)

def strat_from(ds): return 1000 if ds.startswith("acs") else 200     # random sample = instance index < strat_from; pool/stratified >= it

def ext_seq(cells="results/cells.csv"):
    """Instances 100-200 (R = 10) for each headline black-box cell whose verdict is `undecided` at N = 100; one look only,
    limited by the test set (German: strat pool starts at 200, so no further extension)."""
    c = pd.read_csv(cells); c = c[(c.table == "headline") & (c.model_class == "blackbox") & (c.verdict == "undecided") & (c.N == N_HEAD)]
    for _, r in c.iterrows():
        yield from chunk(r.dataset, r.model, r.explainer, int(r.m), N_HEAD, min(2 * N_HEAD, strat_from(r.dataset)), 0, R_HEAD)

def screen():
    for ds in STRAT_DS:
        for model in CORE_BB:
            yield from chunk(ds, model, "kernel", default_m("kernel", DIM[ds]), strat_from(ds), strat_from(ds) + POOL[ds], *SCREEN_RUNS)

def strat_score(selection="results/strat_selection.csv"):
    sel = pd.read_csv(selection)
    for (ds, model), g in sel.groupby(["dataset", "model"]):
        idx = sorted(g.instance.astype(int)); d = DIM[ds]
        for expl in ("kernel", "kernel_dflt", "perm"):
            m = default_m(expl, d); per = est_sec(ds, model, expl, m, 1, R_HEAD); step = max(1, int(CHUNK_SEC // per))
            for a in range(0, len(idx), step):
                part = idx[a:a + step]; yield dict(ds=ds, model=model, expl=expl, m=int(m), i0=part[0], i1=part[-1] + 1, k0=0, k1=R_HEAD, space="prob", idx=part)

REDRAW_DS = ["german", "acs_employment", "acs_wide40", "acs_income", "pima"]; N_REDRAW = 50

def redraw():
    """Background redrawn at every run (separate rows 'kernel_rb', 'perm_rb'): first 50 random-sample instances, default budget, R = 10."""
    for ds in REDRAW_DS:
        for model in CORE_BB:
            for expl in ("kernel_rb", "perm_rb"):
                yield from chunk(ds, model, expl, default_m(expl[:-3], DIM[ds]), 0, N_REDRAW, 0, R_HEAD)

PHASES = dict(head=head, redraw=redraw, calib=calib, grid=grid, calib_logit=calib_logit, ext_seq=ext_seq, screen=screen, strat_score=strat_score)

if __name__ == "__main__":
    ph, out = sys.argv[1], sys.argv[2]
    tasks = []; seen = set()
    for t in PHASES[ph](*sys.argv[3:]):
        k = json.dumps(t, sort_keys=True)
        if k in seen: continue
        seen.add(k); t["est"] = est_sec(t["ds"], t["model"], t["expl"], t["m"], len(t["idx"]) if "idx" in t else t["i1"] - t["i0"], t["k1"] - t["k0"]); tasks.append(t)
    tasks.sort(key=lambda t: -t["est"])
    with open(out, "w") as f:
        for t in tasks: f.write(json.dumps(t) + "\n")
    df = pd.DataFrame(tasks)
    print(ph, len(tasks), "tasks, est CPU-h:", round(df.est.sum() / 3600, 2))
    print(df.groupby(["ds", "model"]).est.sum().div(3600).round(2).unstack().to_string())
