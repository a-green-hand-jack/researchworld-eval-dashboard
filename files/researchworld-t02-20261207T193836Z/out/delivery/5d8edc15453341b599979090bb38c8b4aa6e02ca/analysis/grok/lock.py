"""Check the original pin or its narrow, separately published analysis amendment."""
from __future__ import annotations

import json
from pathlib import Path

from .worker import ROOT, sha

AMENDMENT = 'confirmation-analysis-amendment-01.json'
PRESERVED_TRAINER = ('grok/engine.py','grok/worker.py','grok/shard.py')


def verify_source(planpath,plan):
    if plan['phase']!='confirmation':
        return None
    base=plan['source_file_sha256']
    candidate=Path(planpath).with_name(AMENDMENT)
    expected=dict(base)
    analysis_digest=None
    if candidate.exists():
        a=json.loads(candidate.read_text())
        assert a['kind']=='failure_paths_only' and a['base_plan_sha256']==sha(planpath)
        for name,entry in a['files'].items():
            if name in PRESERVED_TRAINER or not name.startswith('grok/') or Path(name).parent!=Path('grok'):
                raise ValueError(f'Unpermitted amendment target: {name}')
            assert base.get(name)==entry['before_sha256']
            expected[name]=entry['after_sha256']
        analysis_digest=sha(candidate)
    for name,want in expected.items():
        if sha(ROOT/name)!=want:
            raise ValueError('Source differs from archived pin: '+name)
    return analysis_digest
