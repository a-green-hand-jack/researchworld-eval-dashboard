"""Run any cell list (same format as results/e4_cells.csv) with a dynamic work queue over (cell, rep-chunk), longest first.
Usage: E6_DIAG=1 OMP_NUM_THREADS=1 python3 -u scripts/run_grid.py CELLS.csv RAWDIR DATA_DIR NPROC
Writes RAWDIR/<dataset>_<n>_<N>_<learners>.npz per finished cell (skips existing ones)."""
import os, sys, csv, time
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, ".")
from src import realsim as S

CH = 250


def main(cells_csv, rawdir, ddir, nproc):
    os.makedirs(rawdir, exist_ok=True)
    cells = list(csv.DictReader(open(cells_csv)))
    tasks, meta = [], {}
    for c in cells:
        L = c["learners"].split(";")
        fn = f"{rawdir}/{c['dataset']}_{c['n']}_{c['N']}_{'-'.join(L)}.npz"
        if os.path.exists(fn): continue
        n, N, R = int(c["n"]), int(c["N"]), int(c["R"])
        meta[fn] = dict(c=c, L=L, n=n, N=N, R=R, parts={})
        cost = (0.012 + 1.3e-6 * (n + N) * len(L)) * (15 if "gbm" in L else 1)
        for r0 in range(0, R, CH):
            tasks.append((cost, (c["dataset"], n, N, L, 5, r0, min(r0 + CH, R), ddir), fn))
    tasks.sort(key=lambda t: -t[0])
    print(len(tasks), "chunks", flush=True)
    fn_of = {}
    for _, a, fn in tasks: fn_of[(a[0], a[1], a[2], tuple(a[3]), a[5])] = fn
    t0, done = time.time(), 0
    with Pool(nproc) as pool:
        for args, res in pool.imap_unordered(S.run_chunk, [t[1] for t in tasks]):
            fn = fn_of[(args[0], args[1], args[2], tuple(args[3]), args[5])]
            m = meta[fn]; m["parts"][args[5]] = res; done += 1
            if sum(len(v) for v in m["parts"].values()) == m["R"]:
                res_all = np.concatenate([m["parts"][k] for k in sorted(m["parts"])])
                Y = S.load_pool(args[0], ddir)[0]
                out = S.finalize(res_all, Y.mean(), m["n"])
                names = S.method_names(m["L"], S._hasX(S.load_pool(args[0], ddir)[1]))
                np.savez_compressed(fn, names=np.array(names), n=m["n"], N=m["N"], **out)
                del m["parts"]; m["parts"] = {}
                print(f"{time.time()-t0:.0f}s done {fn} ({done}/{len(tasks)})", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]))
