"""Retrieve immutable summary inputs and parse complete comparable scorecards."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pandas as pd

HELM = 'https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/'
HF_COMMIT = '9c09a7cae43334062a82cb164f2ef255013dafa2'
SOURCE = {
    'helm_accuracy.json': (HELM + 'groups/json/mmlu_subjects_accuracy.json',
                           '52aab598045fb2678d5328dc00be919dd1855bea7b1cd050bde17bc04f43976b'),
    'helm_summary.json': (HELM + 'summary.json', 'd4eb487e79bcdd7329bdcb10f5116364c2501842fe5e58da6e0bd717f90ee71e'),
    'hf.parquet': (f'https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/{HF_COMMIT}/data/train-00000-of-00001.parquet',
                   'f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5'),
}
HF_TASKS = ['IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO']


def fetch(root, file, url, digest=None):
    dst = root / file
    if not dst.exists():
        with urlopen(url, timeout=75) as response:
            blob = response.read()
        if digest is not None and sha256(blob).hexdigest() != digest:
            raise ValueError(f'SHA256 mismatch: {file}')
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_suffix(dst.suffix + '.part')
        tmp.write_bytes(blob)
        tmp.replace(dst)
    digest_actual = sha256(dst.read_bytes()).hexdigest()
    if digest is not None and digest_actual != digest:
        raise ValueError(f'SHA256 mismatch: {file}')
    return {'file': file, 'url': url, 'sha256': digest_actual, 'bytes': dst.stat().st_size}


def check_sources(root):
    out = []
    for f, (url, digest) in SOURCE.items():
        p = root / f
        assert sha256(p.read_bytes()).hexdigest() == digest, f'SHA256 mismatch: {p}'
        out.append(dict(file=f, url=url, sha256=digest, bytes=p.stat().st_size))
    return out


@dataclass
class Board:
    name: str
    x: np.ndarray
    tasks: list
    roster: pd.DataFrame  # all physical rows; included identifies rows of x in source order
    cells: np.ndarray | None = None

    @property
    def ids(self):
        return self.roster.loc[self.roster.included, 'id'].tolist()


def records_from_release(root):
    a = json.loads((root / 'helm_accuracy.json').read_bytes())
    release = json.loads((root / 'helm_summary.json').read_bytes())
    assert release['release'] == 'v1.13.0' and release['date'] == '2025-01-10'
    assert a['header'][1]['metadata'] == {'metric': 'EM', 'run_group': 'MMLU All Subjects'}
    assert all(h['metadata']['metric'] == 'EM' for h in a['header'][2:])
    assert len(a['header']) == 59
    return a


def parse_helm(root):
    a = records_from_release(root)
    x, ids, records, all_specs = [], [], [], []
    tasks = None
    for i, row in enumerate(a['rows']):
        scores, specs, pars = [], [], []
        assert len(row) == len(a['header'])
        for cell in row[2:]:
            spec, = cell['run_spec_names']
            suite, params = spec.split(':', 1)
            p = dict(s.split('=', 1) for s in params.split(','))
            assert suite == 'mmlu' and p['method'] == 'multiple_choice_joint' and p['eval_split'] == 'test'
            assert p['groups'] == 'mmlu_' + p['subject']
            assert set(p) == {'subject', 'method', 'model', 'eval_split', 'groups'}
            scores.append(cell['value']); specs.append(spec); pars.append(p)
        model, = {p['model'] for p in pars}
        subjects = [p['subject'] for p in pars]
        if tasks is None:
            tasks = subjects
        assert subjects == tasks and len(set(subjects)) == 57
        assert set(specs) == set(row[1]['run_spec_names'])
        eligible = bool(np.all(np.isfinite(scores)) and np.min(scores) >= 0 and np.max(scores) <= 1)
        if eligible:
            x.append(scores); all_specs.append(specs)
        avg = float(row[1]['value'])
        records.append(dict(row=i, id=model, label=row[0]['value'], included=eligible,
                            exclusion='' if eligible else 'incomplete/out-of-bounds',
                            published_mean=avg, reconstructed_mean=np.mean(scores),
                            reconciliation_pp=100*(np.mean(scores)-avg)))
        ids.append(model)
    assert len(set(ids)) == len(ids)
    x = np.array(x)
    return Board('helm', x, tasks, pd.DataFrame(records), np.asarray(all_specs))


def parse_hf(root, raw=False, include_flags=False):
    p = pd.read_parquet(root / 'hf.parquet')
    assert p.eval_name.notna().all() and p.eval_name.is_unique
    assert (p.eval_name == p.fullname.str.replace('/', '_', regex=False) + '_' + p.Precision).all()
    assert p.Flagged.notna().all()
    d = p[HF_TASKS].to_numpy() / 100
    x = p[[t + ' Raw' for t in HF_TASKS]].to_numpy() if raw else d
    complete = np.isfinite(x).all(axis=1) & (x >= 0).all(axis=1) & (x <= 1).all(axis=1)
    inc = complete & (include_flags | ~p.Flagged)
    name = 'hf_raw' if raw else 'hf_flags' if include_flags else 'hf'
    rec = pd.DataFrame(dict(row=np.arange(len(p)), id=p.eval_name, label=p.fullname,
                            sha=p['Model sha'], precision=p.Precision, flagged=p.Flagged,
                            included=inc, exclusion=np.select([~complete, ~inc], ['incomplete/out-of-bounds','flagged'], default=''),
                            published_mean=p['Average ⬆️'] / 100, reconstructed_mean=d.mean(axis=1),
                            reconciliation_pp=p[HF_TASKS].mean(axis=1) - p['Average ⬆️']))
    return Board(name, x[inc], HF_TASKS, rec)


def subject_url(slug):
    return HELM + 'groups/json/mmlu_mmlu_subject:' + slug + '.json'


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--subjects', action='store_true')
    args = p.parse_args()
    log = [fetch(args.data,f,u,h) for f,(u,h) in SOURCE.items()]
    if args.subjects:
        reference = Path(__file__).resolve().parent / 'results' / 'helm_item' / 'subject_sources.json'
        expected = {x['file']:x['sha256'] for x in json.loads(reference.read_bytes())} if reference.exists() else {}
        def get(s):
            file = 'helm_subjects/'+s+'.json'
            return fetch(args.data, file, subject_url(s), expected.get(file))
        with ThreadPoolExecutor(max_workers=8) as pool:
            log.extend(pool.map(get, parse_helm(args.data).tasks))
    (args.data / 'manifest.json').write_text(json.dumps(log, indent=2)+'\n')


if __name__ == '__main__':
    main()
