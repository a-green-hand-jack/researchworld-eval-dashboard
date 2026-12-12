"""Core sweep for one (dataset, model, shard). Usage: 02_run.py <dataset> <model> <shard> <nshards>
Writes results/raw/<dataset>_<model>/inst<ID>.npz (resumable; one file per instance)."""
import sys, os, pickle, time, zlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from common import *
R = 30
N_REF_COAL = 65536
EXACT_MAX_D = 16      # exact for every instance if d <= 16
EXACT_N_BIG = 12      # d in 17..20: exact only for the first EXACT_N_BIG pool instances
N_POOL_USE, N_BOUND_USE = 60, 20

def budgets(d, sweep=False):
    if sweep:  # d-sweep: the same absolute grid at every d, clipped at full enumeration
        return sorted(set(min(b, 2 ** d - 2) for b in (64, 256, 1024, default_nsamples(d), 4096)))
    if d <= 11:
        cap = 2 ** d - 2
        return sorted(set(max(4, int(cap * f)) for f in (1 / 16, 1 / 8, 1 / 4, 1 / 2, 1.0)))
    return [64, 256, 1024, default_nsamples(d), 4096]

def sid(*a): return np.random.SeedSequence([zlib.crc32(str(x).encode()) for x in a])

def main(name, kind, shard, nshards):
    A = pickle.load(open(f"{ART}/{name}.pkl", "rb")); B = A["B"]; d = B.shape[1]
    md = A["models"][kind]; mdl = md["model"]
    sweep = "_d" in name and "_o" in name
    npool, nbound = (24, 6) if sweep else (N_POOL_USE, N_BOUND_USE)
    pl = [("pool", int(i)) for i in md["pool"][:npool]]; bd = [("bound", int(i)) for i in md["boundary"][:nbound]]
    inst = []  # interleave strata (3 pool : 1 boundary) so that partial results cover both
    while pl or bd:
        inst += pl[:3]; pl = pl[3:]; inst += bd[:1]; bd = bd[1:]
    outdir = f"results/raw/{name}_{kind}"; os.makedirs(outdir, exist_ok=True)
    bud = budgets(d, sweep); dflt = default_nsamples(d)
    e1 = KernelE1(mdl, B); e2 = UnbiasedKS(d)
    v0 = float(mdl.predict(B).mean())
    for k, (stratum, ti) in enumerate(inst):
        if k % nshards != shard: continue
        fn = f"{outdir}/inst{k:03d}.npz"
        if os.path.exists(fn): continue
        t0 = time.time(); x = A["Xte"][ti]; rec = dict(stratum=stratum, test_idx=ti, p=float(mdl.predict(x[None])[0]), v0=v0, d=d, budgets=np.array(bud), default=dflt)
        # reference: exact (small d / first pool instances), else two independent E1 runs at N_REF_COAL coalitions
        have_exact = d <= EXACT_MAX_D or (stratum == "pool" and k < EXACT_N_BIG)
        if have_exact:
            ex, v0_, v1_ = exact_shapley(mdl, x, B); rec["ref_exact"] = ex
        else:
            rec["ref_exact"] = np.full(d, np.nan)
        for j in range(2):
            ph, _, _, _ = e1.explain(x, N_REF_COAL, int(sid(name, kind, k, "ref", j).generate_state(1)[0] % 2**31)); rec[f"ref_e1_{j}"] = ph
        # sweep
        for est in ["E1", "E2"]:
            for bi, nb in enumerate(bud):
                P = np.zeros((R, d)); S = np.full((R, d), np.nan); U = np.zeros(R); NE = np.zeros(R); T = np.zeros(R)
                for r in range(R):
                    seed = int(sid(name, kind, k, est, bi, r).generate_state(1)[0] % 2**31); t = time.time()
                    if est == "E1":
                        P[r], S[r], U[r], NE[r] = e1.explain(x, nb, seed, l1_reg=False, n_boot=30)
                    else:
                        P[r], S[r], U[r] = e2.explain(mdl, x, B, nb, np.random.default_rng(seed), v0=v0, v1=rec["p"]); NE[r] = 0
                    T[r] = time.time() - t
                rec[f"{est}_b{bi}_phi"], rec[f"{est}_b{bi}_se"], rec[f"{est}_b{bi}_used"], rec[f"{est}_b{bi}_enum"], rec[f"{est}_b{bi}_t"] = P, S, U, NE, T
        # as deployed: shap default (nsamples auto, l1_reg num_features(10)), E1
        if d > 10:
            P = np.zeros((R, d)); U = np.zeros(R)
            for r in range(R):
                seed = int(sid(name, kind, k, "E1d", r).generate_state(1)[0] % 2**31)
                P[r], _, U[r], _ = e1.explain(x, "auto" if False else dflt, seed, l1_reg="num_features(10)")
            rec["E1d_phi"], rec["E1d_used"] = P, U
        rec["wall_s"] = time.time() - t0
        np.savez_compressed(fn, **rec)
        print(name, kind, "inst", k, "done in %.0fs" % rec["wall_s"], flush=True)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
