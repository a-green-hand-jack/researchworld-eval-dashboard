"""usage: python src/run_cells.py CELLS_FILE TAG PARALLEL   (run from the repo root). One subprocess (src/grid.py) per line.
Line: `dataset model part n_exact spec_json` or `dataset model part n_exact seed bg_seed spec_json` (spec has no spaces)."""
import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
cells, tag, par = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 4
bgm = sys.argv[4] if len(sys.argv) > 4 else None   # optional number of background rows (default 100)
env = dict(os.environ, TMPDIR=os.environ.get("TMPDIR", "/hutian/tmp" if os.path.isdir("/hutian/tmp") else "/tmp"), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONWARNINGS="ignore")
os.makedirs(f"results/{tag}", exist_ok=True); os.makedirs("logs", exist_ok=True)
lines = []
for l in open(cells):
    f = l.split()
    if not f: continue
    ds, mk, part, ne, spec = f[0], f[1], f[2], f[3], f[-1]
    sd, bg = (f[4], f[5]) if len(f) == 7 else ("0", "")
    lines.append((ds, mk, part, ne, sd, bg, spec))
def run(l):
    ds, mk, part, ne, sd, bg, spec = l
    cmd = [sys.executable, "-u", "src/grid.py", "--dataset", ds, "--model", mk, "--spec", spec, "--n-exact", ne, "--part", part,
           "--seed", sd, "--tag", tag, "--out", "results"] + (["--bg-seed", bg] if bg != "" else []) + (["--sampler-seed", "0"] if part.startswith("e3r") else []) + (["--m", bgm] if bgm else [])
    with open(f"logs/{tag}__{ds}__{mk}__s{sd}b{bg}__{part}.log", "w") as f:
        rc = subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT, env=env)
    print(f"HUTIAN_DONE {ds} {mk} s{sd}b{bg} {part} rc={rc}", flush=True)
    return rc
lines.sort(key=lambda l: (not (l[2] == "ref" and l[1] == "mlp"), -len(l[6])))
with ThreadPoolExecutor(par) as ex: rcs = list(ex.map(run, lines))
sys.exit(int(any(rcs)))
