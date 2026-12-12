import json, sys, numpy as np
r = json.load(open(sys.argv[1]))
print("dag2cpdag manual-vs-causal-learn equivalence:", r["dag2cpdag_equivalence"])
print("\n== Simulated (linear-Gaussian ER, avg deg 2, n=2000, 5 seeds): median-over-seeds seconds ==")
print("d  | arm | assemble  discover  metrics   total | SHD  adjP  adjR  arrP  arrR (mean) | graphs differing vs A (mean SHD)")
for d in sorted({x["d"] for x in r["sim"]}):
    rows = [x for x in r["sim"] if x["d"] == d]
    for arm in ("A", "B1", "B2"):
        g = lambda k: np.mean([x[arm][k] for x in rows])
        mv = lambda k: np.nanmean([x[arm]["metrics_values"][k] for x in rows])
        diff = "" if arm == "A" else f"{np.mean([x['est_diff_A_'+arm] for x in rows]):.2f}"
        print(f"{d:3d}| {arm:3s} | {g('assemble'):.4f}  {g('discover'):.4f}  {g('metrics'):.4f}  {g('total'):.4f} | "
              f"{mv('shd'):.2f} {mv('adj_prec'):.2f} {mv('adj_rec'):.2f} {mv('arr_prec'):.2f} {mv('arr_rec'):.2f} | {diff}")
    # paired total-time ratios
    for arm in ("B1", "B2"):
        ratio = [x["A"]["total"] / x[arm]["total"] for x in rows]
        print(f"     total time A/{arm}: mean {np.mean(ratio):.3f}  (A faster in {sum(q < 1 for q in ratio)}/{len(rows)} graphs)")
ratios = {arm: [x["A"]["total"] / x[arm]["total"] for x in r["sim"]] for arm in ("B1", "B2")}
for arm in ("B1", "B2"):
    print(f"ALL sims: A_total/{arm}_total mean {np.mean(ratios[arm]):.3f}, A faster in {sum(q<1 for q in ratios[arm])}/{len(ratios[arm])}")
for arm in ("B1", "B2"):
    print(f"ALL sims: median A/{arm} total ratio {np.median(ratios[arm]):.3f}; summed time A={sum(x['A']['total'] for x in r['sim']):.2f}s, {arm}={sum(x[arm]['total'] for x in r['sim']):.2f}s")
    print(f"ALL sims: share of A total spent in discovery: {sum(x['A']['discover'] for x in r['sim'])/sum(x['A']['total'] for x in r['sim']):.3f}")
print("\n== Real datasets (median of 3 reps, seconds) ==")
for x in r["real"]:
    print(x["dataset"], x["shape"], "truth" if x["has_truth"] else "no truth")
    for arm in ("A", "B1", "B2"):
        print("  ", arm, {k: round(v, 4) for k, v in x[arm].items() if k != "metrics_values"}, x[arm]["metrics_values"])
    print("   est. graph SHD A-vs-B1:", x["est_diff_A_B1"], " A-vs-B2:", x["est_diff_A_B2"])
print("\n== Graph operations only (build 2 graphs, DAG->CPDAG, SHD/P/R); seconds, mean over 3 seeds ==")
for d in sorted({x["d"] for x in r["graphops"]}):
    rows = [x for x in r["graphops"] if x["d"] == d]
    a = np.mean([x["A"]["convert"] + x["A"]["metrics"] for x in rows]); b = np.mean([x["B"]["convert"] + x["B"]["metrics"] for x in rows])
    same = all(x["A"]["m"]["shd"] == x["B"]["m"]["shd"] for x in rows)
    print(f"d={d}: A={a:.4f}s B={b:.4f}s  A/B={a/b:.1f}x  identical SHD={same}")
print("\n== dag2pag (A only) ==", r["pag"])
print("\n== Lines of code ==", json.dumps(r["loc"], indent=1))
