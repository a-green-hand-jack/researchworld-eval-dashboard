"""Writes results/pool_b_selection.csv: every raw pool B instruction (sampling order), whether the reconstructed filter
(`filter_pool_b.passes`) accepts it, and its position among the 80 delivered instructions (`data/pool_b_instructions.json`, the list
that was actually scored), empty if not kept.  usage: python3 pool_b_selection.py [DATA_DIR] [OUT_CSV]"""
import csv, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from filter_pool_b import passes

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "data")
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "..", "results", "pool_b_selection.csv")
    raw = json.load(open(os.path.join(d, "pool_b_instructions_raw.json"))); kept = json.load(open(os.path.join(d, "pool_b_instructions.json")))
    pos = {t: i for i, t in enumerate(kept)}
    assert len(pos) == len(kept) and all(t in raw for t in kept)
    with open(out, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["raw_index", "reconstruction_passes", "kept_index", "instruction"])
        for i, t in enumerate(raw):
            w.writerow([i, int(passes(t)), pos.get(t, ""), t])
    ok = [t for t in raw if passes(t)]
    print(len(raw), "raw;", len(ok), "pass the reconstruction;", len(kept), "kept;",
          "kept but failing the reconstruction:", sum(not passes(t) for t in kept),
          "; passing but not kept:", sum(passes(t) and t not in pos for t in raw))
