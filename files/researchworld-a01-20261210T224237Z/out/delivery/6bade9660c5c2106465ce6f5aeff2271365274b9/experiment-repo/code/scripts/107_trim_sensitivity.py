"""Sensitivity of the HELM trimmed-mean verdicts to the stopped MILPs: C1 is an upper bound where the long re-solve stopped at its time limit ('timelimit') or has not run ('unverified'); C1_lb is the dual bound (NaN for unverified).
Re-computes the verdicts with C1 := C1_lb for 'timelimit' cases (the cheapest cost the solver could not exclude; 'unverified' cases are left at the incumbent) and compares them with the verdicts on the incumbents.
python3 107_trim_sensitivity.py CASES_DIR VERDICT_DIR OUT.csv [B=500]   (runs 91_verdicts.py on the modified cases in a temporary directory)"""
import sys, os, subprocess, tempfile, shutil, pandas as pd, numpy as np
cd, vd, out = sys.argv[1:4]; B = sys.argv[4] if len(sys.argv) > 4 else '500'
here = os.path.dirname(os.path.abspath(__file__))
c = pd.read_parquet(os.path.join(cd, 'cases_helm.parquet'))
st = c.solver_status.astype(str); m = (st == 'timelimit') & np.isfinite(c.C1_lb)
print('cases set to the dual bound:', int(m.sum()), 'unverified left at the incumbent:', int((st == 'unverified').sum()))
c['C1'] = np.where(m, c.C1_lb, c.C1)
with tempfile.TemporaryDirectory() as t:
    os.makedirs(os.path.join(t, 'cases')); c.to_parquet(os.path.join(t, 'cases', 'cases_helm.parquet'), index=False)
    for f in ('unsolved_helm.csv',):
        if os.path.exists(os.path.join(cd, f)): shutil.copy(os.path.join(cd, f), os.path.join(t, 'cases', f))
    subprocess.run([sys.executable, os.path.join(here, '91_verdicts.py'), 'helm', os.path.join(t, 'cases'), os.path.join(t, 'v'), B], check=True, stdout=subprocess.DEVNULL)
    lo = pd.read_csv(os.path.join(t, 'v', 'verdicts_helm.csv'))
hi = pd.read_csv(os.path.join(vd, 'verdicts_helm.csv')); k = ['target_set', 'unit', 'rule', 'stratum']
d = hi.merge(lo, on=k, suffixes=('_incumbent', '_dualbound'))
d = d[d.rule.astype(str).str.startswith('trim') & (d.stratum == 'all')]
d = d[k + ['ratio_median_incumbent', 'ratio_median_dualbound', 'ci_lo_incumbent', 'ci_hi_incumbent', 'ci_lo_dualbound', 'ci_hi_dualbound', 'verdict_incumbent', 'verdict_dualbound']]
d['verdict_changed'] = d.verdict_incumbent != d.verdict_dualbound; d.to_csv(out, index=False)
print(d[['unit', 'rule', 'ratio_median_incumbent', 'ratio_median_dualbound', 'verdict_incumbent', 'verdict_dualbound']].to_string()); print('verdicts changed:', int(d.verdict_changed.sum()), 'of', len(d))
