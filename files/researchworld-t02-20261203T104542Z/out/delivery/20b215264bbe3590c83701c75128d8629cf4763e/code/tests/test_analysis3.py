"""Known-answer tests for src/analysis3.py (python3 tests/test_analysis3.py): planted contrasts, planted t_fit slope, thesis-world vs no-norm-world in Q2a."""
import sys, os, tempfile
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import analysis2 as A, analysis3 as B

A.OUT = tempfile.mkdtemp()
rng = np.random.default_rng(0)
assert B.verdict(-0.05, 0.05, 0.1) == 'equivalent' and B.verdict(0.2, 0.3, 0.1) == 'refuted' and B.verdict(-0.05, 0.2, 0.1) == 'undecided'


def e1_frame(delay_of_w, tfit_slope=-1.5, thesis_world=False, nrep=10, ws=(32, 64, 128, 256, 512)):
    rows = []
    for w in ws:
        for rep in range(nrep):
            lw = 1e-3
            nfit = 60 * np.exp(0.3 * rng.standard_normal()) if thesis_world else 60.0
            ngen = 58.0
            c = 2.0 + 0.03 * rng.standard_normal()
            delay = (c + np.log(nfit / ngen)) / lw if thesis_world else delay_of_w(w) * np.exp(0.03 * rng.standard_normal())
            tfit = 2e4 * (w / 32.0) ** tfit_slope * np.exp(0.02 * rng.standard_normal())
            rows.append(dict(cell=f'E1_std_w{w}', exp='E1', out='C', labels='true', param_scheme='standard', w=w, d=w // 2, n_params=1000 * w, rep=rep, run_id=f'E1_std_w{w}/{rep}',
                             lrwd=lw, lr=1e-3, wd=1.0, delay=delay, tfit=tfit, tgen=tfit + delay, n_tot_fit=nfit, n_tot_gen=ngen, n_E_fit=nfit / 2, n_E_gen=ngen / 2,
                             has_delay=True, cens=False, ln_delay=np.log(delay), ln_w=np.log(w), eval_every=20, budget=60000, cens_tfit=False, ln_tfit=np.log(tfit),
                             ln_tgen=np.log(tfit + delay), cens_tgen=False, c_tot=delay * lw - np.log(nfit / ngen), c_E=delay * lw - np.log(nfit / ngen), p=59, alpha=0.6))
    return pd.DataFrame(rows)


# adjacent contrasts: flat delay -> equivalent everywhere; a planted step of 0.4 in ln delay between 256 and 512 -> refuted there only
flat = e1_frame(lambda w: 2000.0)
ac = B.adjacent_contrasts(flat); a = ac[ac.quantity == 'ln_delay']
assert (a.verdict == 'equivalent').all(), a[['w_lo', 'w_hi', 'diff_hi_minus_lo', 'ci90_lo', 'ci90_hi', 'verdict']]
step = e1_frame(lambda w: 2000.0 if w < 512 else 2000.0 * np.exp(-0.4))
a = B.adjacent_contrasts(step); a = a[a.quantity == 'ln_delay'].set_index('w_hi')
assert a.loc[512, 'verdict'] == 'refuted' and a.loc[256, 'verdict'] == 'equivalent' and abs(a.loc[512, 'diff_hi_minus_lo'] + 0.4) < 0.05
# planted t_fit slope -1.5 recovered, and flagged as confirmed
q = B.q2b(step.assign(cell=lambda x: x.cell))
r = q[(q.source.str.startswith('E1 ')) & (q.width_rule == 'all widths') & (q.tfit_value == 'observed grid point')].iloc[0]
assert abs(r.slope + 1.5) < 0.03 and r.verdict_Q2b.startswith('confirmed'), r
# Q2a: thesis world (delay driven by the per-run norm ratio) -> thesis beats the constant-delay control with CI > 0; no-norm world -> it does not
for world, thesis_should_win in ((True, True), (False, False)):
    f = e1_frame(lambda w: 2000.0, thesis_world=world)
    f['n_params'] = f.w * 1000
    res = B.q2a_with_r0(f)
    row = res[(res.set == 'E1/standard') & (res.heldout_unit == 'all') & (res.model == 'R0_const_delay')].iloc[0]
    if thesis_should_win:
        assert row.diff_abs_ln_err_lo90 > 0 and row.thesis_vs_this.startswith('thesis better'), row
    else:
        assert row.diff_abs_ln_err_lo90 <= 0 <= row.diff_abs_ln_err_hi90 + 1e-9 or row.diff_abs_ln_err_hi90 < 0, row
print('tests_analysis3 OK')
