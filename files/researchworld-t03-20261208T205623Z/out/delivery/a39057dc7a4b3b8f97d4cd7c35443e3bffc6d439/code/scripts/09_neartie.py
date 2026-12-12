"""Near-tie stratum: the N_NT pool instances of a cell with the smallest reference top-3 gap |phi|(3)-|phi|(4) (gap relative to max|phi|; the 60 random
pool instances of the core sweep), R=200 runs each: E1 (l1_reg=False) at 256 coalitions and at the library default, E1 as deployed (default l1_reg), E2 at the default.
Usage: 09_neartie.py <dataset> <model> <shard> <nshards> -> results/neartie/<dataset>_<model>_inst<id>.npz  (resumable); `summary` aggregates -> results/neartie_cells.csv"""
import sys, os, glob, pickle, zlib, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from common import *
R_NT, N_NT, LOW = 200, 20, 256
def sid(*a): return int(np.random.SeedSequence([zlib.crc32(str(x).encode()) for x in a]).generate_state(1)[0] % 2**31)

def select(name, kind):
    rows = []
    for f in sorted(glob.glob(f"results/raw/{name}_{kind}/inst*.npz")):
        r = np.load(f)
        if str(r["stratum"]) != "pool": continue
        ref = r["ref_exact"] if not np.isnan(r["ref_exact"]).any() else 0.5 * (r["ref_e1_0"] + r["ref_e1_1"])
        a = np.sort(np.abs(ref))[::-1]; rows.append((float((a[2] - a[3]) / a[0]), int(r["test_idx"])))
    rows.sort(); return rows[:N_NT], len(rows)

def run(name, kind, shard, nshards):
    sel, n = select(name, kind)
    if n < 60: print("core cell incomplete (%d/60 pool instances)" % n); return
    A = pickle.load(open(f"{ART}/{name}.pkl", "rb")); B = A["B"]; d = B.shape[1]; mdl = A["models"][kind]["model"]
    e1 = KernelE1(mdl, B); e2 = UnbiasedKS(d); dflt = default_nsamples(d); v0 = float(mdl.predict(B).mean())
    os.makedirs("results/neartie", exist_ok=True)
    for j, (gap, ti) in enumerate(sel):
        if j % nshards != shard: continue
        fn = f"results/neartie/{name}_{kind}_inst{ti}.npz"
        if os.path.exists(fn): continue
        x = A["Xte"][ti]; p = float(mdl.predict(x[None])[0]); rec = dict(test_idx=ti, rel_gap3=gap, p=p, v0=v0, d=d, default=dflt, low=LOW)
        for tag, nb in (("E1_low", LOW), ("E1_default", dflt)):
            rec[tag] = np.array([e1.explain(x, nb, sid(name, kind, ti, tag, r), l1_reg=False)[0] for r in range(R_NT)])
        rec["E1d_default"] = np.array([e1.explain(x, dflt, sid(name, kind, ti, "E1d", r), l1_reg="num_features(10)")[0] for r in range(R_NT)])
        rec["E2_default"] = np.array([e2.explain(mdl, x, B, dflt, np.random.default_rng(sid(name, kind, ti, "E2", r)), v0=v0, v1=p)[0] for r in range(R_NT)])
        np.savez_compressed(fn, **rec); print(name, kind, "inst", ti, "done", flush=True)

def summary():
    import pandas as pd
    sys.path.insert(0, os.path.dirname(__file__)); from importlib import import_module
    an = import_module("03_analyze"); rows = []
    for c in sorted(set(os.path.basename(f).rsplit("_inst", 1)[0] for f in glob.glob("results/neartie/*_inst*.npz"))):
        name, kind = c.rsplit("_", 1); fs = sorted(glob.glob(f"results/neartie/{c}_inst*.npz"))
        for tag in ("E1_low", "E1_default", "E1d_default", "E2_default"):
            q3, q1, qr = [], [], []
            for f in fs:
                r = np.load(f); P = r[tag]
                q3.append(an.pair_flip_U(an.topk_code(P, 3))); q1.append(an.pair_flip_U(an.topk_code(P, 1)))
            for lab, v in (("q3", q3), ("q1", q1)):
                mu, lo, hi = an.boot_mean(v); rows.append(dict(dataset=name, model=kind, est_budget=tag, n_inst=len(fs), R=R_NT, metric=lab, mean=mu, lo=lo, hi=hi, frac_gt10=float((np.array(v) > 0.10).mean())))
    pd.DataFrame(rows).to_csv("results/neartie_cells.csv", index=False)

if __name__ == "__main__":
    if sys.argv[1] == "summary": summary()
    else: run(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
