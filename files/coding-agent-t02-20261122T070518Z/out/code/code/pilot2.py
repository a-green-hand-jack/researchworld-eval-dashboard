import sys
sys.path.insert(0, "/work/code")
from grok import run_one
from multiprocessing import Pool
def go(c):
    r = run_one(c); r.pop("curve"); return r
if __name__ == "__main__":
    base = dict(arch="mlp", p=97, op="add", frac=0.4, split_seed=0, init_seed=0, max_steps=20000, lr=1e-3, wd=1.0)
    cfgs = [dict(base, width=w, random_labels=True) for w in (16, 32, 64, 128, 256, 512)]
    cfgs += [dict(base, arch="tf", width=w, max_steps=3000) for w in (32,128)]
    with Pool(8) as pool:
        for r in pool.imap(go, cfgs):
            c = r["cfg"]; print(c["arch"], c["width"], c.get("random_labels"), r["nparams"], r["status"], r["t_fit"], r["t_gen"], r["final_tr_acc"], r["final_va_acc"], round(r["wall"]), flush=True)
