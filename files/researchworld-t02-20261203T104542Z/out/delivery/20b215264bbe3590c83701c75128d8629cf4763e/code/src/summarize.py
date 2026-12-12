"""Per-run summary table from cell .npz files: t_fit/t_gen at tau in (0.9,0.95,0.99), delay, norms at 0/fit/gen, outcome class.
Outcome: A never fits; B fits and generalizes at the same eval (delay<=0, i.e. t_gen<=t_fit); C grok (t_gen>t_fit);
D fits, never generalizes within budget (censored delay).  Eval resolution = eval_every steps (delay is a multiple of it).
"""
import sys, os, glob, json, re
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grok

TAUS = (0.9, 0.95, 0.99)


def summarize_file(path):
    z = np.load(path)
    meta = json.loads(str(z['meta']))
    sv = z['steps']
    rows = []
    last = np.where(np.isnan(z['train_acc']), -1, np.arange(len(sv))[None]).max(1)  # last evaluated index per model
    for i, sp in enumerate(meta['specs']):
        r = dict(cell=meta['name'], p=meta['p'], alpha=meta['alpha'], d=meta['d'], w=meta['w'], param=meta['param'],
                 op=meta['op'], labels=meta['labels'], center=meta['center'], budget=meta['steps'], **sp)
        r['run_id'] = f"{meta['name']}/seed{sp['seed']}" + (f"/split{sp['split_seed']}" if 'split_seed' in sp else '')
        r['exp_id'] = meta.get('exp'); r['exp'] = re.sub(r'^(E3|E6|E7)(rand|true|add|sub|sq)\d*$', r'\1', meta['name'].split('_')[0])
        r['group'] = meta.get('group', '')
        r['gamma'] = sp.get('gamma', 1.0); r['eval_every'] = meta['eval_every']
        r['arch'] = meta.get('arch', 'mlp')
        r['depth'] = 1
        r['n_params'] = meta.get('n_params_override') or (meta['p'] * meta['d'] + 2 * meta['d'] * meta['w'] + meta['w'] + meta['w'] * meta['p'] + meta['p'])
        r['param_scheme'] = ('norm-matched' if sp.get('norm0') is not None else meta['param'] if meta['param'] != 'std' else
                             ('output-multiplier' if (sp.get('gamma', 1.0) != 1.0 or meta['center']) else 'standard'))
        r['init_scale_s'] = sp.get('s', 1.0); r['out_mult'] = sp.get('gamma', 1.0)
        r['seed_init'] = sp['seed']; r['seed_split'] = sp.get('split_seed', sp['seed'])
        r['last_step'] = int(sv[last[i]])
        r['censor_step'] = int(meta['steps'])  # right-censoring step when outcome is A or D (run not finished within budget)
        for tau in TAUS:
            tf = grok.crossing(z['train_acc'][i:i+1], sv, tau)[0]
            tg = grok.crossing(z['test_acc'][i:i+1], sv, tau)[0]
            tag = f'{int(tau*100)}'
            r['t_fit' + tag], r['t_gen' + tag] = tf, tg
            r['delay' + tag] = tg - tf if (tf >= 0 and tg >= 0) else np.nan
            r['outcome' + tag] = 'A' if tf < 0 else ('D' if tg < 0 else ('B' if tg <= tf else 'C'))
        j = lambda t: int(np.searchsorted(sv, t)) if t >= 0 else None
        for nm in ('n_tot', 'n_E', 'n_W1', 'n_W2'):
            r[nm + '_0'] = float(z[nm][i, 0])
            tf, tg = r['t_fit99'], r['t_gen99']
            r[nm + '_fit'] = float(z[nm][i, j(tf)]) if tf >= 0 else np.nan
            r[nm + '_gen'] = float(z[nm][i, j(tg)]) if tg >= 0 else np.nan
            r[nm + '_end'] = float(z[nm][i, last[i]])
            for tau in (0.9, 0.95):  # norms at the other thresholds' crossings (robustness analyses at tau=.90/.95)
                tag = f'{int(tau*100)}'
                tf, tg = r['t_fit' + tag], r['t_gen' + tag]
                r[f'{nm}_fit{tag}'] = float(z[nm][i, j(tf)]) if tf >= 0 else np.nan
                r[f'{nm}_gen{tag}'] = float(z[nm][i, j(tg)]) if tg >= 0 else np.nan
        r['max_test_acc'] = float(np.nanmax(z['test_acc'][i])); r['max_train_acc'] = float(np.nanmax(z['train_acc'][i]))
        # threshold-free proxies: first eval with held-out loss < 0.1 / train loss < 0.01  (loss "eps" proxies)
        for nm, key, eps in (('t_gen_loss', 'test_loss', 0.1), ('t_fit_loss', 'train_loss', 0.01)):
            ok = np.nan_to_num(z[key][i], nan=1e9) < eps
            r[nm] = int(sv[ok.argmax()]) if ok.any() else -1
        r['t_fit50'] = int(grok.crossing(z['train_acc'][i:i+1], sv, 0.5)[0])
        r['t_gen50'] = int(grok.crossing(z['test_acc'][i:i+1], sv, 0.5)[0])
        r['seconds_batch'] = meta['info']['seconds']
        rows.append(r)
    return rows


def summarize_dir(d):
    rows = []
    for f in sorted(glob.glob(os.path.join(d, '*.npz'))):
        rows += summarize_file(f)
    return pd.DataFrame(rows)


if __name__ == '__main__':
    df = summarize_dir(sys.argv[1])
    df.to_csv(sys.argv[2], index=False)
    print(df.groupby('cell')[['t_fit99', 't_gen99', 'delay99']].median())
