"""Grid execution: a cell spec (plain dict) -> per-rep parquet. Cells run in a process pool; finished cells are skipped
(resumable). Usage: python3 experiments/<family>.py [--procs N] [--R R] [--pilot]"""
import os, sys, json, time, argparse, itertools
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np, pandas as pd
from multiprocessing import Pool
from gatelib import graphs, outcomes, designs, runner, theory, learners

RES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")

def build_instance(s):
    if s["graph"] in graphs.FAMILIES:
        kw = {"K": s["K0"], "homophily": s["h"]} if s["graph"] == "SBM" else {}
        return graphs.make(s["graph"], s["n"], s["deg"], s["gseed"], **kw)
    if s["graph"] == "Stanford3": inst = graphs.stanford3()
    elif s["graph"] == "egoFB": inst = graphs.ego_facebook()
    else: raise ValueError(s["graph"])
    if s.get("sub"): inst = graphs.induced_subsample(inst, s["n"], s["gseed"], s["sub"])
    return inst

def coarse_partition(inst, k, noise, seed):
    """cluster labels with k clusters from the graph's blocks (SBM) -- merge consecutive blocks if k < K0, split each
    block at random if k > K0 -- then relabel a fraction `noise` of nodes at random (partitioner quality)."""
    K0 = int(inst.blocks.max()) + 1
    rng = np.random.default_rng([inst.seed, 7, seed])
    if k <= K0: lab = inst.blocks * k // K0
    else:
        s = int(np.ceil(k / K0)); lab = inst.blocks * s + rng.integers(0, s, inst.n)
    if noise > 0:
        m = rng.random(inst.n) < noise; lab = lab.copy(); lab[m] = rng.integers(0, lab.max() + 1, m.sum())
    _, lab = np.unique(lab, return_inverse=True)
    return lab

def build_design(s, inst):
    d = s["design"]
    if d["kind"] == "bern": return designs.Design("bern", d["p"]), None
    if inst.blocks.max() > 0 and "k" in d: lab = coarse_partition(inst, d["k"], d.get("noise", 0.0), s["gseed"])
    else: lab = inst.partition(seed=s["gseed"])
    return designs.Design(d["kind"], d["p"], lab, d.get("spread", 0.0)), lab

def build_outcomes(specs):
    return [outcomes.Outcome(**o) for o in specs]

def execute(args):
    path, s = args
    if os.path.exists(path): return path, "skipped"
    t = time.time()
    inst = build_instance(s)
    des, lab = build_design(s, inst)
    ocs = build_outcomes(s["outcomes"])
    ci_labels = lab if lab is not None else (inst.partition(seed=s["gseed"]) if s.get("ci_blocks") else None)
    df = runner.run_cell(inst, des, ocs, s["estimators"], s["R"], key=s["key"], ci_for=s.get("ci_for", ()), B=s.get("B", 200),
                         ci_labels=ci_labels, ci_want=tuple(s.get("ci_want", ("hc", "cl", "bi", "bb"))), diag=tuple(s.get("diag", ())),
                         gbm_factory=learners.factory if any(e.startswith(("gbm", "tree", "gcn")) for e in s["estimators"]) else None)
    meta = dict(graph=inst.name, n=inst.n, mean_deg=float(inst.mean_deg), harm_deg=float(1 / theory.m_k(inst.deg, 1)),
                iso_frac=float(inst.iso.mean()), gseed=s["gseed"], design=des.kind, p=des.p, spread=des.spread,
                n_clusters=int(lab.max() + 1) if lab is not None else 0,
                cut_frac=inst.cut_fraction(lab) if lab is not None else np.nan,
                code_rev=runner.code_rev(), tag=s.get("tag", ""), **{k: v for k, v in s.get("extra", {}).items()})
    for k, v in meta.items(): df[k] = v
    # outcome parameters (so a row is self-describing)
    om = {o.label: o for o in ocs}
    df["tau"] = df.outcome.map(lambda l: om[l].tau); df["gamma"] = df.outcome.map(lambda l: om[l].gamma)
    df["sigma"] = df.outcome.map(lambda l: om[l].sigma); df["alpha_sd"] = df.outcome.map(lambda l: om[l].alpha_sd)
    df["form"] = df.outcome.map(lambda l: om[l].form); df["par"] = df.outcome.map(lambda l: om[l].par)
    for c in df.columns:
        if df[c].dtype == np.float64: df[c] = df[c].astype(np.float32) if c not in ("est", "gate", "err") else df[c]
    df.to_parquet(path + ".tmp", index=False); os.replace(path + ".tmp", path)
    return path, "%.1fs" % (time.time() - t)

def run_grid(name, specs, procs=4):
    d = os.path.join(RES, name); os.makedirs(d, exist_ok=True)
    jobs = [(os.path.join(d, "cell_%05d.parquet" % i), s) for i, s in enumerate(specs)]
    json.dump(specs, open(os.path.join(d, "specs.json"), "w"), default=str)
    print(f"{name}: {len(jobs)} cells", flush=True)
    done = 0
    with Pool(procs) as pool:
        for path, st in pool.imap_unordered(execute, jobs):
            done += 1
            if done % 10 == 0 or done == len(jobs): print(f"  {done}/{len(jobs)} {os.path.basename(path)} {st}", flush=True)
    print(f"{name}: finished", flush=True)

def args():
    ap = argparse.ArgumentParser(); ap.add_argument("--procs", type=int, default=4); ap.add_argument("--R", type=int, default=None)
    ap.add_argument("--pilot", action="store_true"); return ap.parse_args()

def load(name, **filters):
    d = os.path.join(RES, name)
    df = pd.concat([pd.read_parquet(os.path.join(d, f)) for f in sorted(os.listdir(d)) if f.endswith(".parquet")], ignore_index=True)
    return df

def OC(form="linear", par=0.0, **kw): return dict(form=form, par=par, **kw)
