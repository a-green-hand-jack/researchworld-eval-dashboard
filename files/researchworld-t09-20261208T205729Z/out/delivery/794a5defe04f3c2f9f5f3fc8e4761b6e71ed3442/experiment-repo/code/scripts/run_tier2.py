"""Tier 2 (H5): Latin-hypercube sample of settings. 420 synthetic settings (dcsbm / ba / ws; ws is the held-out family)
+ 2x60 settings on the real graphs. Usage: python3 scripts/run_tier2.py NPROC. Rows in results/raw/t2/."""
import sys, os, time, numpy as np, pandas as pd
from multiprocessing import Pool
from scipy.stats import qmc
sys.path.insert(0, "code")
from netgate.sim import *

DKIND = ["bern", "complete", "gcr", "gcr_div"]
def settings():
    S = []
    def draw(fam, N, seed, G, R):
        u = qmc.LatinHypercube(d=11, seed=seed).random(N)
        for i, r in enumerate(u):
            n = [1000, 2000, 4000][int(r[0] * 3)]; d = float(np.exp(np.log(5) + r[1] * (np.log(100) - np.log(5))))
            p = 0.1 + 0.8 * r[2]; kind = DKIND[int(r[3] * 4)]
            mech = ("exp", -4 + 8 * r[4]) if r[5] < 0.8 else ("thr", 0.2 + 0.6 * (r[5] - 0.8) / 0.2)
            gamma = 0.25 + 1.75 * r[6]; sigma = 0.3 + 1.7 * r[7]; a_comm = float(r[8])
            K = [20, 50][int(r[9] * 2)]
            gr = dict(fam=fam, n=n, d=d)
            if fam == "dcsbm": gr.update(K=K, kc=K, mix=float(r[10]), sigma_w=float(1.2 * r[8]))
            S.append(dict(name=f"t2_{fam}_{i:03d}", graph=gr, design=dict(kind=kind, p=float(p)), mech=mech, gamma=float(gamma),
                          noise=dict(sigma=float(sigma), a_comm=a_comm if fam == "dcsbm" else 0.0), G=G, R=R))
    draw("dcsbm", 200, 1, 2, 25); draw("ba", 110, 2, 2, 25); draw("ws", 110, 3, 2, 25)
    for gname, sd in (("stanford3", 4), ("ego", 5)): draw(gname, 60, sd, 1, 50)
    for s in S:
        if s["graph"]["fam"] in ("stanford3", "ego"): s["graph"] = dict(fam=s["graph"]["fam"])
    return S

def work(s):
    out = f"results/raw/t2/{s['name']}.csv.gz"
    if os.path.exists(out): return s["name"]
    spec = dict(graph=s["graph"], design=s["design"], mech=s["mech"], gamma=s["gamma"], noise=s["noise"])
    rows = run_cell(spec, ["ols_frac", "ols_deg"], s["G"], s["R"], cell_seed(s["name"]), diag=True, intervals=True, proj=True)
    df = pd.DataFrame(rows)
    df["cell"] = s["name"]; df["fam"] = s["graph"]["fam"]; df["design"] = s["design"]["kind"]; df["p"] = s["design"]["p"]
    df["mech_kind"] = s["mech"][0]; df["mech_k"] = s["mech"][1]; df["gamma"] = s["gamma"]; df["sigma"] = s["noise"]["sigma"]
    df["a_comm"] = s["noise"]["a_comm"]; df["d_nominal"] = s["graph"].get("d", np.nan)
    df["mix"] = s["graph"].get("mix", np.nan); df["sigma_w"] = s["graph"].get("sigma_w", np.nan); df["K"] = s["graph"].get("K", np.nan)
    df.to_csv(out + ".tmp", index=False, compression="gzip"); os.replace(out + ".tmp", out)
    return s["name"]

if __name__ == "__main__":
    S = settings(); os.makedirs("results/raw/t2", exist_ok=True)
    for g in ("stanford3", "ego"): real_graph(g)
    t0 = time.time(); print(len(S), "settings", flush=True)
    with Pool(int(sys.argv[1])) as pool:
        for i, nm in enumerate(pool.imap_unordered(work, S)):
            if i % 25 == 0: print(i + 1, nm, f"{time.time()-t0:.0f}s", flush=True)
    print(f"HUTIAN_WAKE: t2 done in {time.time()-t0:.0f}s", flush=True)
