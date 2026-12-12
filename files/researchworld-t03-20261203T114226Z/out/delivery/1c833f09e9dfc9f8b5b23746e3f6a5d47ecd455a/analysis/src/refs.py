"""Reference attributions (the estimand each cell is compared with), per (dataset, model):
  exact      all 2^d coalitions, same background and output space as the runs (d <= 16: first 40 instances; d 18-21: first 10)
  treeshap   interventional TreeSHAP, same background, probability output (RF/GBM; first 100 instances)
  lr_logit   closed form of the interventional Shapley value of a logistic regression in log-odds (first 100 instances)
Writes {out}/{ds}__{model}.npz (inst, phi, kind). Dynamic queue like pipeline.worker.
  python3 refs.py worker <out_dir> ; python3 refs.py list"""
import os, sys, numpy as np, time
sys.path.insert(0, os.path.dirname(__file__))
import pipeline as P, data as D, explain as E, plan as PL

def jobs():
    out = []
    for ds in ("pima", "acs_income", "acs_employment"):
        for m in ("mlp", "svm"): out.append((ds, m, "exact", 40))
    for ds in ("acs_pubcov", "german", "acs_mobility", "acs_wide20"):
        for m in ("mlp", "svm"): out.append((ds, m, "exact", 10))
    for ds in PL.CALIB_DS:
        for m in ("rf", "gbm"): out.append((ds, m, "treeshap", 100))
        out.append((ds, "lr", "lr_logit", 100))
    out.sort(key=lambda j: -(2 ** PL.DIM[j[0]]) * j[3] if j[2] == "exact" else 0)
    return out

def run(ds, model, kind, n, outdir):
    path = f"{outdir}/{ds}__{model}.npz"
    if os.path.exists(path) and kind != "lr_logit": return
    prep = P.prepare(ds, model); X = D.load(ds)["X"]; bg = prep["bg"]; mdl = prep["model"]
    xs = np.stack([X[prep["inst"][i]] for i in range(n)])
    if kind == "exact":
        phi = np.stack([E.exact_shapley(mdl.prob, bg, x)[0] for x in xs])
    elif kind == "treeshap":
        phi = E.tree_reference(mdl.est, bg, xs)
    elif kind == "lr_logit":
        phi = np.stack([E.lr_closed_form(mdl, bg, x) for x in xs]); path = f"{outdir}/{ds}__lr_logit.npz"
    np.savez_compressed(path + ".tmp.npz", inst=np.arange(n), phi=phi, kind=kind); os.replace(path + ".tmp.npz", path)

def inst_tasks():
    """Per-instance split of the exact references (checkpointable; same numbers as `run`): (ds, model, i)."""
    out = []
    for ds, m, kind, n in jobs():
        if kind == "exact": out += [(ds, m, kind, i) for i in range(n)]
        else: out.append((ds, m, kind, -1))
    return out

def run_instance(ds, model, kind, i, outdir):
    """One instance of an exact reference -> {out}/inst/{ds}__{model}__i{i}.npz; kinds treeshap/lr_logit run whole (i = -1)."""
    if i < 0: return run(ds, model, kind, dict((j[0], j[3]) for j in jobs() if j[:2] == (ds, model))[ds], outdir)
    path = f"{outdir}/inst/{ds}__{model}__i{i}.npz"
    if os.path.exists(path): return
    prep = P.prepare(ds, model); X = D.load(ds)["X"]
    phi = E.exact_shapley(prep["model"].prob, prep["bg"], X[prep["inst"][i]])[0]
    os.makedirs(f"{outdir}/inst", exist_ok=True)
    np.savez_compressed(path + ".tmp.npz", i=i, phi=phi); os.replace(path + ".tmp.npz", path)

def merge(outdir):
    """Assemble {ds}__{model}.npz from per-instance files when all instances of a job are present."""
    for ds, m, kind, n in jobs():
        final = f"{outdir}/{ds}__{m}.npz"
        if kind != "exact" or os.path.exists(final): continue
        fs = [f"{outdir}/inst/{ds}__{m}__i{i}.npz" for i in range(n)]
        if all(os.path.exists(f) for f in fs):
            phi = np.stack([np.load(f)["phi"] for f in fs])
            np.savez_compressed(final + ".tmp.npz", inst=np.arange(n), phi=phi, kind=kind); os.replace(final + ".tmp.npz", final)
            print("merged", ds, m, n, flush=True)

if __name__ == "__main__":
    if sys.argv[1] == "iworker":      # per-instance dynamic queue (claims by atomic mkdir); then merge
        out = sys.argv[2]; os.makedirs(f"{out}/ilocks", exist_ok=True)
        for t in inst_tasks():
            if os.path.exists(f"{out}/{t[0]}__{t[1]}.npz") and t[2] != "lr_logit": continue
            try: os.mkdir(f"{out}/ilocks/{t[0]}__{t[1]}__{t[3]}")
            except FileExistsError: continue
            t0 = time.time(); run_instance(*t, out); print("done", t, round(time.time() - t0), flush=True)
        merge(out); sys.exit()
    if sys.argv[1] == "merge": merge(sys.argv[2]); sys.exit()
    if sys.argv[1] == "list":
        for j in jobs(): print(j)
    else:
        out = sys.argv[2]; os.makedirs(f"{out}/locks", exist_ok=True)
        for j in jobs():
            lock = f"{out}/locks/{j[0]}__{j[1]}"
            try: os.mkdir(lock)
            except FileExistsError: continue
            t = time.time(); run(*j, out); print("done", j, round(time.time() - t), flush=True)
