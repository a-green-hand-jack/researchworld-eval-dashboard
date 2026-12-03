import json, sys, numpy as np
r = json.load(open(sys.argv[1]))
print("=== Simulated linear-Gaussian DAGs (n=1000, 5 seeds per config); mean seconds per pipeline run ===")
print("A = causal-learn modular utilities; B = fully manual (own PC, CPDAG, metrics); B' = manual graph ops/metrics + causal-learn pc()")
print("d deg | setup A/B/B' | discovery A/B/B' | metrics A/B/B' | TOTAL A/B/B' | B/A B'/A | mean SHD A/B/B' | PC output identical (B vs A), same skeleton")
cfgs = sorted({(x['d'], x['deg']) for x in r['sim']})
for d, deg in cfgs:
    rows = [x for x in r['sim'] if x['d'] == d and x['deg'] == deg]
    m = lambda p, s: np.mean([x[p][s] for x in rows])
    f = lambda s: "%.4f/%.4f/%.4f" % (m('A', s), m('B', s), m('Bp', s))
    tot = [m(p, 'total') for p in ('A', 'B', 'Bp')]
    shd = [np.mean([x[k]['shd'] for x in rows]) for k in ('resA', 'resB', 'resBp')]
    print(d, deg, "|", f('setup'), "|", f('discovery'), "|", f('metrics'), "|", f('total'),
          "| %.2f %.2f" % (tot[1] / tot[0], tot[2] / tot[0]), "| %.1f/%.1f/%.1f" % tuple(shd),
          "| %d/%d %d/%d" % (sum(x['pc_equal'] for x in rows), len(rows), sum(x['skel_equal'] for x in rows), len(rows)))
S = r['sim']
print("manual CPDAG == dag2cpdag in %d/%d" % (sum(x['cpdag_equal'] for x in S), len(S)))
print("manual metrics on causal-learn PC output == causal-learn metrics in %d/%d" % (sum(x['metrics_agree_Bp_vs_A'] for x in S), len(S)))
for st in ('setup', 'discovery', 'metrics', 'total'):
    a, b, c = (np.mean([x[p][st] for x in S]) for p in ('A', 'B', 'Bp'))
    print("avg over all runs %-9s A=%.4f B=%.4f B'=%.4f  (A/B'=%.2f, A/B=%.2f)" % (st, a, b, c, a / c, a / b))
print("graph-ops+metrics only (setup+metrics) mean s: A=%.4f  manual=%.4f" % (
    np.mean([x['A']['setup'] + x['A']['metrics'] for x in S]), np.mean([x['Bp']['setup'] + x['Bp']['metrics'] for x in S])))
print("mean SHD A=%.2f B=%.2f B'=%.2f" % tuple(np.mean([x[k]['shd'] for x in S]) for k in ('resA', 'resB', 'resBp')))
print("=== Real datasets (PC discovery only; no truth graph shipped) ===")
for ds in ('sachs', 'boston_housing', 'airfoil'):
    rows = [x for x in r['real'] if x['dataset'] == ds]
    print(ds, "A %.3fs  manual-PC %.3fs  identical output: %d/%d" % (np.mean([x['A_discovery'] for x in rows]),
          np.mean([x['B_discovery'] for x in rows]), sum(x['pc_equal'] for x in rows), len(rows)))
