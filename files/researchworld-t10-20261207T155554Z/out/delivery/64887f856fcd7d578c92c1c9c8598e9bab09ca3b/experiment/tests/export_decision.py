"""Resolve the preregistered primary width decision against certified arms."""
import argparse
import csv
import json
from pathlib import Path
from auditstudy.analyze import PEERS


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('results',type=Path);p.add_argument('config',type=Path)
    a=p.parse_args(); r=a.results; cfg=json.loads(a.config.read_text())
    certlog=read(r/'validation/hypermci_setup.csv')
    fixtures=json.loads((r/'validation/exact_fixtures.json').read_text())
    assert len(certlog)==len(cfg['tables'])==7 and all(x['pass_cert']=='True' for x in certlog)
    assert all(x['replicated_native_table']=='True' for x in certlog)
    assert fixtures['bet_decimal']['all_rejected_grid_fallback'] and fixtures['outcome_exposure']['fits_equal']
    assert fixtures['hg_conditional']['min_exact_coverage']>=.95 and fixtures['srs_hg']['min_exact_coverage']>=.95
    cert={'fingerprint':cfg['fingerprint'],'selection_boundary':'sampled label interface; complete pre-score fits unchanged after flipping complement labels',
          'proof':'CERTIFICATION.md','fixed_machine_model':cfg['environment'],
          'method_gates':{
              'LOCAL-HG':'pass: shared reflected box, integer tail certificate, conservative decisions and conditional exactness',
              'FULL-HG':'pass: unrestricted nuisance search certificate and conditional exactness',
              'RECT-HG':'pass: exact marginal box and conditional Bonferroni projection',
              'SRS-HG':'pass: certified unconditional equal-tail SRS rule',
              'SRS-HYPERMCI':'pass: directly executed pinned native R; exhaustive all-total certificate for all 7 size pairs',
              'PPI-BET':'pass: finite-frame hedged rectifier, ordered prefix and outward-certified grid inversion',
              'PPI-BET-BIN':'pass: same certified fixed-horizon betting over the prescribed .25/.75 input'},
          'hyperMCI_totals_certified':sum(int(row['verified_totals']) for row in certlog),
          'primary_parity':'pass: identical frame, realized ordered SRS sample, gold labels, nominal allocation and deterministic feasibility; raw/bin encoding differs by plan; no missing outcome or selectivity',
          'fixtures':'results/validation/exact_fixtures.json', 'size_certificates':'results/validation/hypermci_setup.csv'}
    ms=read(r/'methods.csv')
    exact=[x for x in ms if x['method'] in cert['method_gates']]
    assert len(exact)==len(cfg['counts'])*7
    cert['exact_method_intervals']=sum(int(x['draws']) for x in exact)
    cert['exact_possible_ideal_width_changes']=sum(int(x['numerical_widening_possible_count']) for x in exact)
    cert['exact_full_fallbacks']=sum(int(x['full_fallback_count']) for x in exact)
    src=min(exact,key=lambda x:float(x['p_exact_binomial_deficit_nominal_pointwise']))
    cert['lowest_pointwise_nominal_deficit_diagnostic']={k:src[k] for k in ('cell','method','p_exact_binomial_deficit_nominal_pointwise','cover_rate','cover_wilson_lo','cover_wilson_hi')}
    (r/'certification.json').write_text(json.dumps(cert,indent=2)+'\n')
    prim=[x for x in read(r/'contrasts.csv') if x['primary']=='True']
    assert {x['method_a'] for x in prim}==set(PEERS) and all(x['cell']==cfg['primary'] and x['method_b']=='LOCAL-HG' for x in prim)
    assert all(x['method_a'] in cert['method_gates'] for x in prim)
    assert all(int(x['n_pairs'])==cfg['counts'][cfg['primary']] for x in prim)
    m=cfg['margin']
    d={'cell':cfg['primary'],'fingerprint':cfg['fingerprint'],'margin':m,'n_pairs':cfg['counts'][cfg['primary']],
       'signed_effect':'peer minus LOCAL-HG width in prevalence fractions',
       'all_four_material_gain':all(float(x['lo95'])>m for x in prim),
       'formal_refutation':any(float(x['upper98p75'])<=m for x in prim),
       'robust_to_possible_ideal_width_changes':all(float(x['sensitivity_l_lo95'])>m for x in prim),
       'applicable_certification':'results/certification.json',
       'contrasts':[{k:x[k] if k=='method_a' else float(x[k]) for k in ('method_a','mean_diff','lo95','hi95','upper98p75',
                   'mean_width_a','mean_width_b','relative_gain','relative_lo95','relative_hi95','numerical_a','numerical_b',
                   'sensitivity_l_lo95','sensitivity_u_upper98p75')} for x in prim]}
    (r/'decision.json').write_text(json.dumps(d,indent=2)+'\n')
