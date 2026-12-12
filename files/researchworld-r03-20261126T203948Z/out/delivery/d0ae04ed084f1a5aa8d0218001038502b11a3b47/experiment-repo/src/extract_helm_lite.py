"""HELM Lite v1.13.0 run-level matrix: one column per run spec (scenario / sub-scenario), one row per model, main metric on the test split.
usage: python -m src.extract_helm_lite RUNS_JSON OUT_CSV
RUNS_JSON = https://storage.googleapis.com/crfm-helm-public/lite/benchmark_output/releases/v1.13.0/runs.json (117 MB, not kept).
Main metric per scenario family: openbookqa/med_qa/mmlu exact_match, gsm final_number_exact_match, narrative_qa/natural_qa f1_score, legalbench quasi_exact_match,
math math_equiv_chain_of_thought, wmt_14 bleu_4 (the metric HELM Lite's own tables use). Percent scale (x100, BLEU-4 included). Split: test, or valid where a scenario only has that (NaturalQuestions)."""
import sys, json, re
import numpy as np, pandas as pd

METRIC = {'commonsense': 'exact_match', 'gsm': 'final_number_exact_match', 'med_qa': 'exact_match', 'mmlu': 'exact_match', 'narrative_qa': 'f1_score',
          'natural_qa': 'f1_score', 'legalbench': 'quasi_exact_match', 'math': 'math_equiv_chain_of_thought', 'wmt_14': 'bleu_4'}


def col_name(spec):
    fam, _, rest = spec.partition(':')
    kv = dict(p.split('=', 1) for p in rest.split(',') if '=' in p)
    key = kv.get('dataset') or kv.get('subject') or kv.get('subset') or kv.get('mode') or kv.get('language_pair') or ''
    return {'commonsense': 'openbookqa'}.get(fam, fam) + (f':{key}' if key and fam not in ('commonsense', 'gsm', 'med_qa', 'narrative_qa') else '')


def main(runs_path, out):
    runs = json.load(open(runs_path))
    rows = {}
    for r in runs:
        spec = r['run_spec']['name']; fam = spec.split(':')[0]
        model = r['run_spec']['adapter_spec']['model']
        want = METRIC[fam]
        v = [s['mean'] for s in r['stats'] if s['name']['name'] == want and s['name'].get('split') == 'test' and not s['name'].get('perturbation')]
        if not v:   # NaturalQuestions is evaluated on its validation split only
            v = [s['mean'] for s in r['stats'] if s['name']['name'] == want and s['name'].get('split') == 'valid' and not s['name'].get('perturbation')]
        if not v: continue
        scale = 100
        key = (model, col_name(spec))
        assert key not in rows or rows[key] == v[0] * scale, key   # the `stop=none` re-runs of one (model, scenario) agree or are the only one
        rows[key] = v[0] * scale
    X = pd.Series(rows).unstack()
    X.to_csv(out)
    print(X.shape, f'observed {X.notna().mean().mean():.3f}')


if __name__ == '__main__':
    main(*sys.argv[1:3])
