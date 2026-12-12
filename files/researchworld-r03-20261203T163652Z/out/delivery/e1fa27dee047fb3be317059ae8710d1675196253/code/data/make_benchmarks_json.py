"""Task lists of the named MTEB benchmarks (suites), from the `mteb` package (mteb==2.27.35).
usage: make_benchmarks_json.py OUT_JSON    (run with an interpreter that has `mteb` installed)"""
import json, sys, mteb
out = {}
for b in mteb.get_benchmarks():
    out[b.name] = [t.metadata.name for t in b.tasks]
json.dump(out, open(sys.argv[1], "w"))
print(len(out), "benchmarks")
