"""Build and cache graphs and Louvain cluster labels used by the grids (one job per graph spec)."""
import sys, json
import grid
from nia import designs as D

def keys(exp_names):
    seen = {}
    for e in exp_names:
        for t in grid.EXPS[e]():
            g = t["graph"]
            seen.setdefault(json.dumps(g, sort_keys=True), g)
    return list(seen.values())

if __name__ == "__main__":
    part, nparts = int(sys.argv[1]), int(sys.argv[2])
    specs = keys(["e1", "e2", "e3", "e4", "e5", "e6", "e7", "e8"])
    for i, g in enumerate(specs):
        if i % nparts != part:
            continue
        A = grid.get_graph(g)
        need = set()
        for e in ("e4", "e5", "e7"):
            for t in grid.EXPS[e]():
                if t["graph"] == g:
                    if t["design"] == "cluster":
                        need.add(t["res"])
                    if t.get("cr_res"):
                        need.add(t["cr_res"])
        for res in sorted(need):
            lab = grid.get_labels(g, A, res)
            print(g["kind"], g["seed"], res, D.cluster_stats(A, lab), flush=True)
