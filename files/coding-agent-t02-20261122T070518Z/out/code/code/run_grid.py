"""Usage: python run_grid.py GRID [WORKERS]. Appends one JSON line per finished run to results/GRID.jsonl; resumable."""
import sys, os, json, time, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multiprocessing import Pool
import grok, grids

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHA = hashlib.md5(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "grok.py"), "rb").read()).hexdigest()[:10]

def work(c):
    r = grok.run_one(c)
    r["code_sha"] = SHA; r["torch"] = grok.torch.__version__
    return r

if __name__ == "__main__":
    name = sys.argv[1]; nw = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    out = os.path.join(ROOT, "results", name + ".jsonl")
    done = set()
    if os.path.exists(out):
        done = {json.loads(l)["key"] for l in open(out)}
    cfgs = [c for c in grids.grid(name) if grok.cfg_key(c) not in done]
    assert len({grok.cfg_key(c) for c in cfgs}) == len(cfgs), "duplicate configs"
    # rep-major (keeps partial results balanced), longest first inside a rep
    cfgs.sort(key=lambda c: (c["rep"], -grids.cost(c)))
    print(f"{name}: {len(cfgs)} runs to do ({len(done)} done), code {SHA}", flush=True)
    t0 = time.time(); n = 0
    with Pool(nw) as pool, open(out, "a") as f:
        for r in pool.imap_unordered(work, cfgs, chunksize=1):
            f.write(json.dumps(r) + "\n"); f.flush(); n += 1
            c = r["cfg"]
            print(f"[{n}/{len(cfgs)} {time.time()-t0:.0f}s] {c['arch']} p={c['p']} f={c['frac']} w={c['width']} rep={c['rep']} rl={c.get('random_labels',False)} "
                  f"fit={r['t_fit']} gen={r['t_gen']} va={r['final_va_acc']:.3f} wall={r['wall']:.0f}", flush=True)
