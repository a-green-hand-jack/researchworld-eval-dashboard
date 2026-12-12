"""A-T1: exactness table of the solvers (solver, instance set, reference, max disagreement, tolerance, number of cases) from the validation logs and the production status counts.
Inputs: results/validation/score_rules.json (30_validate_scores.py), results/validation/brute_force.log, trim_check.json (31_trim_check.py), the rank/Copeland jsonl files (status of every production solve), cases parquet (solver_status).
python3 code/scripts/100_exactness.py VALDIR TRIM_CHECK.json RESDIR OUT.csv"""
import sys, os, re, json, glob, collections, pandas as pd
vd, tj, res, out = sys.argv[1:5]; rows = []
S = json.load(open(os.path.join(vd, 'score_rules.json')))
for k, v in S.items():
    if isinstance(v, dict): rows.append(dict(solver=f'score rule {k} (exact)', instances='toy boards n=8, m=6, scores on a 0.5 grid in [0,4], random per-task unit costs', reference='enumeration of all 9^6 grid gain vectors (step 0.5)', max_disagreement=v['max_exact_minus_grid'], disagreement_def='max (exact cost - best grid cost) (must be <= 0)', tolerance=1e-9, n_cases=v['cases']))
    else: rows.append(dict(solver='closed form of the mean rule (cost = m (tau - mean score), raw units) vs the knapsack solver', instances='real board: ' + k.split('_')[-1] + ', all targets', reference='knapsack solver', max_disagreement=v, disagreement_def='max abs difference', tolerance=1e-9, n_cases='all targets'))
txt = open(os.path.join(vd, 'brute_force.log')).read()
m1 = re.search(r'validate_borda_grid_bruteforce.py\n(\d+) cases, mismatches (\d+)', txt); m2 = re.search(r'validate_copeland_bruteforce.py\n(\d+) cases, mismatches (\d+)', txt); m3 = re.search(r"\{'wc': \[(\d+), (\d+)\], 'bo': \[(\d+), (\d+)\]\}", txt)
if m1: rows.append(dict(solver='Borda MILP, grid mode (eps>0)', instances='toy boards (random integer scores)', reference='enumeration of all integer gain vectors', max_disagreement=int(m1[2]), disagreement_def='number of mismatching cases', tolerance=1e-9, n_cases=int(m1[1])))
if m2: rows.append(dict(solver='Copeland MILP', instances='toy boards (random integer scores)', reference='enumeration of all integer gain vectors', max_disagreement=int(m2[2]), disagreement_def='number of mismatching cases', tolerance=1e-9, n_cases=int(m2[1])))
if m3:
    rows.append(dict(solver='win-count MILP (infimum)', instances='toy boards (random integer scores)', reference='enumeration, +1e-6 on every task', max_disagreement=int(m3[2]), disagreement_def='number of mismatching cases', tolerance=1e-9, n_cases=int(m3[1])))
    rows.append(dict(solver='Borda MILP (infimum)', instances='toy boards (random integer scores)', reference='enumeration, +1e-6 on every task', max_disagreement=int(m3[4]), disagreement_def='number of mismatching cases', tolerance=1e-9, n_cases=int(m3[3])))
T = json.load(open(tj)) if os.path.exists(tj) else {}
for k, v in T.items():
    if k.startswith('oll_'): rows.append(dict(solver=f'trimmed-mean MILP {k.split("_")[1]} ({k.split("_")[2]})', instances='Open LLM (m=6), random targets', reference='exact enumeration of the dropped-low set L + one LP per L', max_disagreement=v['max_rel_diff'], disagreement_def='max relative cost difference', tolerance=1e-6, n_cases=v['cases']))
    else:
        rows.append(dict(solver=f'trimmed-mean MILP {k.split("_")[1]} ({k.split("_")[2]}), 20 s limit', instances='HELM (m=57), random targets', reference='same MILP with a 200 s limit', max_disagreement=v['max_rel_cost_change_200s'], disagreement_def=f"max relative cost change; status counts {v['status_counts']}; max MIP gap {v['max_gap_20s']}", tolerance=1e-6, n_cases=v['cases']))
for b in ('oll', 'helm'):
    f = os.path.join(res, 'cases', f'cases_{b}.parquet')
    if not os.path.exists(f): continue
    cs = pd.read_parquet(f, columns=['rule', 'solver_status'])
    for rule, g in cs.groupby('rule'):
        if rule not in ('borda', 'wincount', 'copeland', 'trimmed'): continue
        cnt = g.solver_status.astype(str).value_counts().to_dict(); tot = len(g)
        ok = cnt.get('optimal', 0) + cnt.get('already', 0) + cnt.get('infeasible', 0)
        rows.append(dict(solver=f'{rule} MILP, production runs (final status per case)', instances=f'{b}: every case of the study (units raw/sd/hr/fte*)', reference='solver status', max_disagreement=tot - ok, disagreement_def=f'number of cases not proven optimal (status {cnt}); the time-limit incumbent is kept as an upper bound on C1; unverified = only the first-pass 20 s incumbent, no long re-solve yet', tolerance=1e-9, n_cases=tot))
pd.DataFrame(rows).to_csv(out, index=False); print(pd.DataFrame(rows)[['solver', 'max_disagreement', 'n_cases']].to_string())
