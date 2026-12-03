"""Second result exporter: synthetic.csv (H5), anatomy*.csv, rank.csv and the theory-check tables.
python scripts/33_export_misc.py [--runs /hutian/results] [--out results] [--only synthetic,anatomy,rank,theory]
Bootstrap seed 12345 (resampling of independent synthetic replicates / test models).
"""
import os, sys, glob, argparse, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
import data as dd, methods as mt

ap = argparse.ArgumentParser()
ap.add_argument('--runs', default='/hutian/results'); ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'results'))
ap.add_argument('--only', default='')
args = ap.parse_args()
os.makedirs(args.out, exist_ok=True)
ONLY = set(args.only.split(',')) if args.only else None
def want(n): return ONLY is None or n in ONLY


SEEDS = {'synthetic': 'scripts/20_synthetic.py (data/selection seed = crc32 of "kind-M-snr-rep"), bootstrap seed 12345',
         'anatomy': 'no randomness (descriptive statistics of the matrices)',
         'rank': 'scripts/22_rank_check.py: history draw default_rng(300+rep), fold seed rep',
         'theory': 'scripts/21_theory_checks.py seed 2024'}
def write(name, df, lines):
    key = name.split('_')[0].split('.')[0]
    with open(os.path.join(args.out, name), 'w') as f:
        if not any('produced by' in l for l in lines): f.write('# produced by scripts/33_export_misc.py (section %s)\n' % key)
        for l in lines: f.write('# ' + l + '\n')
        f.write('# seeds: %s\n' % SEEDS.get(key, 'see section header'))
        df.to_csv(f, index=False, float_format='%.6g')
    print('wrote', name, len(df), flush=True)


# ============================================================================================ synthetic (H5)
if want('synthetic'):
    p = os.path.join(args.runs, 'synth_h5.parquet')
    if os.path.exists(p):
        d = pd.read_parquet(p)
        d['uneq'] = d.kind.str.endswith('_uneq')
        d['spectrum'] = d.kind.str.replace('_uneq', '')
        rng = np.random.default_rng(12345)
        rows = []
        preds = [c for c in ('p_plugin', 'p_corr', 'p_trunc', 'p_bayes') if c in d.columns]
        for (kind, mode, M, snr, k), x in d.groupby(['kind', 'rank_mode', 'M', 'snr', 'k']):
            n = len(x)
            meas = x.measured.values
            idx = rng.integers(0, n, (1000, n))
            bm = np.sqrt(meas[idx].mean(1))
            row = dict(spectrum=kind.replace('_uneq', ''), unequal_psi=kind.endswith('_uneq'), M=M, N=80, snr=snr, k=k, rank_mode=mode, n_replicates=n,
                       measured_rmse=float(np.sqrt(meas.mean())), measured_lo=float(np.percentile(bm, 2.5)), measured_hi=float(np.percentile(bm, 97.5)),
                       r_hat_mean=float(x.r_hat.mean()))
            if 'rank_eff' in x: row['rank_eff_mean'] = float(x.rank_eff.mean())
            if 'bound' in x: row['bound_rmse'] = float(np.sqrt(x.bound.mean()))
            for c in preds:
                v = float(np.sqrt(x[c].mean()))
                g = abs(v - row['measured_rmse']) / row['measured_rmse']
                row[c[2:] + '_rmse'] = v; row[c[2:] + '_gap'] = g; row[c[2:] + '_h5_pass'] = bool(g <= 0.10)
                if M == 500:
                    row[c[2:] + '_within_ci'] = bool(row['measured_lo'] <= v <= row['measured_hi'])
            rows.append(row)
        S = pd.DataFrame(rows)
        write('synthetic.csv', S, ['produced by scripts/33_export_misc.py from scripts/20_synthetic.py output (synth_h5.parquet); N=80, 400 fresh test rows per replicate, greedy A-optimal selection on the FITTED model',
                                   'measured_rmse = sqrt(mean over replicates of the test MSE on the complement of S); *_rmse = closed form averaged over replicates (plugin: fitted parameters; corr: + finite-history term (d1); trunc: (d2) BBP truncation; bayes: true parameters)',
                                   '*_gap = relative RMSE gap to measured; *_h5_pass: gap <= 10%; *_within_ci (M=500 only): closed form inside the 95% bootstrap interval of the measurement over replicates',
                                   'rank_mode true = factor model fitted at the true rank; cv = rank chosen by held-out likelihood'])
        out = []
        for (mode, uneq_incl), x in [((m, u), S[(S.rank_mode == m)] if u else S[(S.rank_mode == m) & (~S.unequal_psi)]) for m in S.rank_mode.unique() for u in (False, True)]:
            for c in [c[2:] for c in preds]:
                col = c + '_h5_pass'
                r = dict(rank_mode=mode, includes_unequal_psi_cells=uneq_incl, prediction=c, n_pairs=len(x), frac_pass=float(x[col].mean()), H5_passes=bool(x[col].mean() >= 0.90))
                if c + '_within_ci' in x and x[c + '_within_ci'].notna().any(): r['frac_M500_within_ci'] = float(x[c + '_within_ci'].dropna().mean())
                out.append(r)
                for g_, y in x.groupby(['spectrum', 'M']):
                    pass
        write('synthetic_h5_summary.csv', pd.DataFrame(out), ['H5 as pre-declared: share of (cell, k) pairs with relative RMSE gap <= 10%, must be >= 90%; with and without the unequal-psi cells; M=500 within-CI share'])
    else:
        print('synth_h5.parquet not there yet')

# ============================================================================================ anatomy
if want('anatomy'):
    rows, sv = [], []
    for name, loader in (('mteb_A', lambda: dd.load_mteb('A')), ('mteb_B', lambda: dd.load_mteb('B')), ('oll_v1', dd.load_oll)):
        D = loader(); X = D['X']; M, N = X.shape
        obs = ~np.isnan(X)
        mu = np.nanmean(X, 0); sd = np.nanstd(X, 0) + 1e-9
        Z = np.where(obs, (X - mu) / sd, 0.0)
        s = np.linalg.svd(Z / np.sqrt(M), compute_uv=False)
        ev = s ** 2
        pr = float(ev.sum() ** 2 / (ev ** 2).sum())
        rows.append(dict(matrix=name, M=M, N=N, density=float(obs.mean()), n_observed_cells=int(obs.sum()), min_obs_per_model=int(obs.sum(1).min()), median_obs_per_model=float(np.median(obs.sum(1))),
                         min_obs_per_task=int(obs.sum(0).min()), median_obs_per_task=float(np.median(obs.sum(0))), participation_ratio=pr,
                         top1_variance_share=float(ev[0] / ev.sum()), top3_variance_share=float(ev[:3].sum() / ev.sum()),
                         note='dense' if obs.all() else 'sparse: singular values of the standardised matrix with unobserved cells set to 0 (a guide only)'))
        for i, v in enumerate(ev[:min(60, len(ev))]):
            sv.append(dict(matrix=name, index=i + 1, eigenvalue_of_correlation_like=float(v), variance_share=float(v / ev.sum())))
        if not obs.all():
            write(f'anatomy_{name}_task_counts.csv', pd.DataFrame(dict(task=D['tasks'], n_models_observed=obs.sum(0), type=D['types'])), ['number of observed models per task'])
            write(f'anatomy_{name}_model_counts.csv', pd.DataFrame(dict(model=D['models'], n_tasks_observed=obs.sum(1))), ['number of observed tasks per model'])
    write('anatomy.csv', pd.DataFrame(rows), ['produced by scripts/33_export_misc.py from the matrices built by scripts/02_build_matrices.py and 03_build_oll.py; scores standardised per column over the observed cells'])
    write('anatomy_singular_values.csv', pd.DataFrame(sv), ['eigenvalues of the (column-standardised) covariance, i.e. squared singular values / M, first 60; variance_share = eigenvalue / sum'])

# ============================================================================================ effective rank
if want('rank'):
    fs = {'mteb_A': 'rank_A.csv', 'oll_v1': 'rank_OLL.csv'}
    parts = []
    for k, f in fs.items():
        p = os.path.join(args.runs, 'theory', f)
        p20 = p.replace('rank_', 'rank20_')           # the 20-replicate run supersedes the 4-replicate pilot
        if os.path.exists(p20): p = p20
        if os.path.exists(p): parts.append(pd.read_csv(p).assign(matrix=k))
    if parts:
        R = pd.concat(parts)
        agg = R.groupby(['matrix', 'M']).agg(N=('N', 'first'), threshold_sqrt_N_over_M=('threshold_sqrt_N_over_M', 'first'), r_hat_median=('r_hat_likelihood', 'median'),
                                            r_hat_min=('r_hat_likelihood', 'min'), r_hat_max=('r_hat_likelihood', 'max'), rank_eff_mp_median=('rank_eff_mp', 'median'),
                                            rank_eff_white_median=('rank_eff_white', 'median'), n_fit_rho_above_median=('n_fit_rho_above', 'median'), n_reps=('rep', 'count')).reset_index()
        # pre-declared H1 rank clause (idea-repo method_and_theory.md section 4): fails if |rank_eff - r_hat| > 1 when r_hat <= 3, else > 2
        tol = np.where(R.r_hat_likelihood <= 3, 1, 2)
        for col in ('rank_eff_mp', 'rank_eff_white', 'n_fit_rho_above'):
            R['clause_fail_' + col] = (R[col] - R.r_hat_likelihood).abs() > tol
        fc = [c for c in R.columns if c.startswith('clause_fail_')]
        agg = agg.merge(R.groupby(['matrix', 'M'])[fc].mean().reset_index().rename(columns={c: 'frac_' + c for c in fc}), on=['matrix', 'M'])
        write('rank.csv', agg, ['produced by scripts/22_rank_check.py (history of M random models, 5-fold likelihood rank) and scripts/33_export_misc.py',
                                'rank_eff_mp: sample-covariance eigenvalues above the finite-size MP/TW edge; rank_eff_white: eigenvalues of Psi^-1/2 S Psi^-1/2 above (1+sqrt(N/M))^2; n_fit_rho_above: eigenvalues of Lambda\' Psi^-1 Lambda of the likelihood-rank fit above sqrt(N/M)',
                                'frac_clause_fail_<count>: share of replicates in which the pre-declared H1 rank clause fails (|count - r_hat| > 1 if r_hat <= 3 else > 2); the clause as declared uses rank_eff_white'])
        write('rank_replicates.csv', R, ['one row per replicate of scripts/22_rank_check.py; columns as in rank.csv'])

# ============================================================================================ theory checks
if want('theory'):
    for f in sorted(glob.glob(os.path.join(args.runs, 'theory', '*_*.csv'))):
        b = os.path.basename(f)
        if b.startswith('rank'): continue
        df = pd.read_csv(f)
        pre = b.split('_')[0]
        write('theory_' + b, df, ['produced by scripts/21_theory_checks.py --data %s (seed 2024); %s' % ('mteb_A' if pre == 'A' else 'oll', {
            'code': 'closed forms vs Schur complement / Monte Carlo / explicit gain (200 random instances): describe() of the absolute and relative errors',
            'bound_random': 'Ky Fan tail bound on random instances: latent error of greedy and random sets vs the tail eigenvalue sum',
            'bound_real': 'tail bound on the history-fitted real model, all-benchmark and per-group weights',
            'greedy_opt': 'greedy / optimum ratio (exhaustive on pools of 40; swap local search beyond)',
            'gamma': 'crude and restricted submodularity-ratio estimates and the implied greedy guarantee 1 - exp(-gamma)',
            'stability': 'overlap of the greedy set across bootstrap resamples of the history'}.get(b.split('_', 1)[1][:-4], ''))])
print('done')
