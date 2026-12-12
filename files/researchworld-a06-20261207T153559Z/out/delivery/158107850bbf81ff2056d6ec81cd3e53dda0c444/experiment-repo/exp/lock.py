"""Freeze question and inferencer masks separately from synthetic audit-budget selection."""
import argparse
from pathlib import Path
import json

from .infer import CTX, Decoder, atomic_json, fingerprint, json_rows
from .panels import ROOT, SOURCES, digest
from .prompts import BANK, prompt


def make_lock(panels, model, preflight, out, threads):
    out.parent.mkdir(parents=True,exist_ok=True)
    model_sha=digest(model)
    if model_sha!=SOURCES['model']['sha256']:
        raise ValueError('model digest failed')
    split=json.loads((panels/'split.json').read_text())
    pilot=json.loads(preflight.read_text())
    expected=dict((p,split['hashes'][p+'.jsonl']) for p in ('E','F'))
    if (pilot['failed'] or pilot['cold_disagreements'] or
            pilot['unique_correctness_vectors'] < 20 or pilot['unique_correctness_first16'] < 13):
        raise ValueError('validation fidelity/diversity gate requires a documented repair before lock')
    if pilot['n_cases']!=70 or pilot['producer']['threads']!=threads:
        raise ValueError('pilot incomplete or thread count differs')
    lock={'model':SOURCES['model'],'split_sha256':digest(panels/'split.json'),
          'manifest_sha256':digest(panels/'ids.csv'),'validation_pilot_sha256':digest(preflight),
          'analysis_plan_sha256':digest(ROOT/'config/analysis_plan.json'),
          'input_hashes':expected,'producers':{},'contexts':{},'threads':threads,
          'bank_order':[list(x) for x in BANK],'audit_budget_pending_synthetic_gate':True}
    # Input-only tokenizer check on whole panel; never compute logits or load keys.
    dec=Decoder(model,threads)
    for p in ('E','F'):
        f=panels/f'{p}.jsonl'
        if digest(f)!=expected[p]:
            raise ValueError(f'changed {p} input')
        ident,fp=fingerprint(model_sha,expected[p],threads,p)
        sizes=[]
        for r in json_rows(f):
            for k in range(len(BANK)):
                text,_,_=prompt(r,k)
                sizes.append(len(dec.encode(text)))
        if max(sizes)>=CTX:
            raise ValueError(f'context boundary in {p}: {max(sizes)}; no truncation allowed')
        lock['producers'][p]=fp
        lock['contexts'][p]={'min':min(sizes),'max':max(sizes),'n_pairs':len(sizes)}
    atomic_json(out,lock)
    print(lock,flush=True)


def main():
    p=argparse.ArgumentParser(__doc__)
    for name in ('panels','model','preflight','out'):
        p.add_argument(f'--{name}',required=True,type=Path)
    p.add_argument('--threads',type=int,default=3)
    a=p.parse_args()
    make_lock(**vars(a))


if __name__=='__main__':
    main()
