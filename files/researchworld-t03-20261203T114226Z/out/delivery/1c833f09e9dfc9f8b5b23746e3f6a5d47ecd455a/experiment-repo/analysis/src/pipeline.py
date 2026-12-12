"""Model/background/instance preparation and the task worker.

A task = (dataset, model, explainer, m, instance range, R). Results: npz with phi (n, R, d), per-run diagnostics.
Explainers: 'kernel' = shap.KernelExplainer with l1_reg=False (plain paired KernelSHAP), 'kernel_dflt' = shap's
default call (l1_reg='num_features(10)'), 'perm' = antithetic permutation sampling (PermFast).
"""
import os, sys, json, time, pickle, numpy as np
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1"); os.environ.setdefault("MKL_NUM_THREADS", "1")
sys.path.insert(0, os.path.dirname(__file__))
import data as D, models as MD, explain as E

WORK = os.environ.get("SHAP_WORK", "/hutian/work")
B_DEFAULT = 50
BG_SEED = 7
INST_SEED = 11
DS_ID = {n: i for i, n in enumerate(D.DATASETS)}
MODEL_ID = {"mlp": 0, "svm": 1, "lr": 2, "rf": 3, "gbm": 4}
EXPL_ID = {"kernel": 0, "kernel_dflt": 1, "perm": 2, "kernel_rb": 3, "perm_rb": 4}


def prepare(ds, kind, B=B_DEFAULT):
    path = f"{WORK}/models/{ds}_{kind}.pkl"
    if os.path.exists(path):
        return pickle.load(open(path, "rb"))
    os.makedirs(f"{WORK}/models", exist_ok=True)
    d = D.load(ds); m = MD.fit(kind, d, seed=0)
    rng = np.random.default_rng(BG_SEED)
    bg_idx = np.sort(rng.choice(d["train"], B, replace=False))           # one fixed background, same for every model
    order = np.random.default_rng(INST_SEED).permutation(len(d["test"])) # instance i = test[order[i]]
    out = dict(model=m, report=m.report, bg=d["X"][bg_idx], bg_idx=bg_idx, inst=d["test"][order], names=d["names"], X=d["X"][d["test"][order][:1000]],
               fastdiff=MD.check_fast_path(m, d["X"][d["test"][:2000]]))
    tmp = path + f".tmp{os.getpid()}"; pickle.dump(out, open(tmp, "wb")); os.replace(tmp, path)
    return out


class RedrawRunner:
    """Background redrawn at every run: B rows drawn afresh from the training rows (seeded from the run seed), then the plain
    explainer of `kind` is built on that background. Separate row ('kernel_rb' / 'perm_rb'), never pooled with the fixed background."""
    def __init__(self, kind, f, X, train, B):
        self.kind = kind; self.f = f; self.X = X; self.train = train; self.B = B; self.cf = E.Counted(f)

    def run(self, x, m, seed):
        bg = self.X[np.random.default_rng(seed + 1).choice(self.train, self.B, replace=False)]
        r = E.KernelRunner(self.cf, bg, l1_reg=False) if self.kind == "kernel" else E.PermFast(self.cf, bg)
        return r.run(x, m, seed)


def make_runner(prep, expl, f, d=None):
    bg = prep["bg"]
    if expl.endswith("_rb"): return RedrawRunner(expl[:-3], f, d["X"], d["train"], len(bg))
    if expl == "kernel": return E.KernelRunner(f, bg, l1_reg=False)
    if expl == "kernel_dflt": return E.KernelRunner(f, bg, l1_reg="num_features(10)")
    if expl == "perm": return E.PermFast(f, bg)
    raise KeyError(expl)


def output_fn(model, space):
    return model.prob if space == "prob" else model.logit


def run_task(t, outdir):
    key = task_key(t); path = f"{outdir}/{key}.npz"
    if os.path.exists(path): return key, "exists"
    prep = prepare(t["ds"], t["model"]); d = D.load(t["ds"]); X = d["X"]
    f = output_fn(prep["model"], t.get("space", "prob")); r = make_runner(prep, t["expl"], f, d)
    ii = np.array(t["idx"]) if "idx" in t else np.arange(t["i0"], t["i1"]); ks = np.arange(t["k0"], t["k1"]); R = len(ks); dd = X.shape[1]
    phi = np.zeros((len(ii), R, dd)); fx = np.zeros(len(ii)); fn = np.zeros(len(ii)); ns = np.zeros((len(ii), R), int)
    t0 = time.time()
    for a, i in enumerate(ii):
        x = X[prep["inst"][i]]
        for a2, k in enumerate(ks):
            seed = E.run_seed(DS_ID[t["ds"]], MODEL_ID[t["model"]], EXPL_ID[t["expl"]], t["m"], i, k, 1 if t.get("space", "prob") == "logit" else 0)
            p, fxi, fni, nsi = r.run(x, t["m"], seed)
            phi[a, a2] = p; ns[a, a2] = nsi
        fx[a] = fxi; fn[a] = fni
    wall = time.time() - t0
    rows = r.cf.rows
    os.makedirs(outdir, exist_ok=True); tmp = f"{outdir}/{key}.tmp{os.getpid()}.npz"
    np.savez_compressed(tmp, phi=phi, fx=fx, fnull=fn, ns=ns, inst=ii, runs=ks, rows=rows, wall=wall, task=json.dumps(t))
    os.replace(tmp, path)
    return key, f"{wall:.1f}s rows={rows}"


def task_key(t):
    return "{ds}__{model}__{expl}__m{m}__{space}__i{i0}-{i1}__k{k0}-{k1}".format(**{**t, "space": t.get("space", "prob")})


def worker(taskfile, outdir):
    """Dynamic queue: tasks are claimed by an atomic mkdir; longest tasks first (file order)."""
    tasks = [json.loads(l) for l in open(taskfile) if l.strip()]
    os.makedirs(f"{outdir}/locks", exist_ok=True)
    for t in tasks:
        key = task_key(t)
        if os.path.exists(f"{outdir}/{key}.npz"): continue
        try: os.mkdir(f"{outdir}/locks/{key}")
        except FileExistsError: continue
        k, msg = run_task(t, outdir)
        print(f"done {k} {msg}", flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "worker": worker(sys.argv[2], sys.argv[3])
    elif cmd == "prepare":
        for ds in sys.argv[2].split(","):
            for k in sys.argv[3].split(","):
                p = prepare(ds, k); print(ds, k, {a: p["report"][a] for a in ("test_auc", "test_acc", "hp")}, "fastdiff", p["fastdiff"], flush=True)
