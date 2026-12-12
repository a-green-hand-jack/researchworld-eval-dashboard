import sys, json, time
sys.path.insert(0, "/work/code")
from grok import run_one
from multiprocessing import Pool
def go(c): 
    r = run_one(c); r.pop("curve"); return r
if __name__ == "__main__":
    base = dict(arch="mlp", p=97, op="add", frac=0.4, split_seed=0, init_seed=0, max_steps=20000, lr=1e-3, wd=1.0)
    cfgs = [dict(base, width=w) for w in (8, 16, 32, 64, 128, 256)]
    with Pool(6) as pool:
        for r in pool.imap(go, cfgs):
            c = r["cfg"]; print(c["width"], r["nparams"], r["status"], r["t_fit"], r["t_gen"], r["final_tr_acc"], r["final_va_acc"], round(r["wall"]), flush=True)
