"""Writes results/PROVENANCE.txt: for every benchmark the code revision(s) and data sha256 recorded in its raw cubes, the sha256 of each engine
file at each of those revisions (read from git history, whichever of fewitems/ or code/fewitems/ holds it), seeds, draws, package versions.
python3 code/scripts/write_provenance.py [--raw results/raw] [--out results/PROVENANCE.txt]"""
import argparse, glob, hashlib, json, os, platform, subprocess, sys
import numpy as np
ap = argparse.ArgumentParser()
ap.add_argument("--raw", default="results/raw"); ap.add_argument("--nsrc", default="results/raw_nsrc"); ap.add_argument("--out", default="results/PROVENANCE.txt")
ap.add_argument("--data", default="data/raw")
a = ap.parse_args()
ENGINE = ["estimators.py", "designs.py", "irt.py", "data.py", "run.py"]
SUMMARY = ["cells.py", "aggregate.py", "pool.py"]


def show(rev, name):
    for p in (f"code/fewitems/{name}", f"fewitems/{name}"):
        r = subprocess.run(["git", "show", f"{rev}:{p}"], capture_output=True)
        if r.returncode == 0:
            return hashlib.sha256(r.stdout).hexdigest()
    return None


by = {}
for d in (a.raw, a.nsrc):
    for f in sorted(glob.glob(f"{d}/*.npz")):
        m = json.loads(str(np.load(f)["meta"]))
        e = by.setdefault(m["bench"], dict(rev=set(), sha=set(), draws=set(), seed=set(), iters=set(), cubes=0, nsrc=0))
        e["rev"].add(m["code_revision"]); e["sha"].add(m["data_sha256"]); e["draws"].add(json.dumps(m["draws"], sort_keys=True)); e["seed"].add(m["root_seed"]); e["iters"].add(m["iters"])
        e["cubes" if d == a.raw else "nsrc"] += 1
head = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
L = [f"results delivered from code commit (HEAD when this file was written): {head}",
     "data: /initial-state benchmark records as fetched by code/scripts/fetch_data.sh into data/raw; per-file sha256 in data/raw/SHA256SUMS (and `data_sha256` below)",
     f"python {platform.python_version()}  numpy {np.__version__}  " + "  ".join(f"{p} {__import__(p).__version__}" for p in ("scipy", "pandas", "sklearn", "torch")),
     "seeds: every random choice is seeded from crc32 of its identifiers (benchmark, regime, split id, design, draw) with root_seed below; no global RNG state",
     "draws per split and design are listed per benchmark below (random/strat/latent/uneq 10, anchor 3, info 1; 40 for all four random-type designs in regime X; source-count ablation cubes: random only)", ""]
revs = sorted({r for e in by.values() for r in e["rev"]})
L.append("engine-file sha256 by code revision (identical hashes across revisions = identical engine):")
for n in ENGINE:
    L.append(f"  {n}: " + ", ".join(f"{(r[:8])}={str(show(r, n))[:12]}" for r in revs))
for n in SUMMARY:
    L.append(f"  [summary, not part of the cubes] {n}: HEAD={str(show(head, n))[:12]}")
L.append("")
for b in sorted(by):
    e = by[b]
    L.append(f"{b}: cubes={e['cubes']} nsrc_cubes={e['nsrc']} code_revision={sorted(x[:12] for x in e['rev'])} data_sha256={sorted(e['sha'])} root_seed={sorted(e['seed'])} iters={sorted(e['iters'])}")
    L.append(f"    draws={sorted(e['draws'])}")
open(a.out, "w").write("\n".join(L) + "\n")
print("\n".join(L[:20]))
