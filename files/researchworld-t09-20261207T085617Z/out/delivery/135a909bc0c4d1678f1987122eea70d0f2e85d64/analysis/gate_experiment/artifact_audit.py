"""Bind exact derived files to the checked raw-ledger revision and diff replayed bytes."""
import argparse
import json
from pathlib import Path
from .graphs import sha
from .run import write_json


def inventory(p):
    return {str(x.relative_to(p)):dict(sha256=sha(x),bytes=x.stat().st_size)
            for x in sorted(p.rglob('*.csv')) if x.is_file()}


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ('ledger','summary','rebuilt','checks','out'):
        parser.add_argument('--'+k,type=Path,required=True)
    args=parser.parse_args()
    a=inventory(args.summary); b=inventory(args.rebuilt)
    if not a or a!=b:
        raise ValueError('Derived CSV replay failed: ' + str({k for k in a.keys() | b.keys() if a.get(k)!=b.get(k)}))
    checks=json.loads(args.checks.read_text())
    if checks['ledger_sha256']!=sha(args.ledger/'manifest.json'):
        raise ValueError('Verification receipt belongs to another raw ledger')
    here=Path(__file__).resolve().parent
    s={name:sha(here/name) for name in ('summarize.py','inference.py','verify.py','artifact_audit.py')}
    write_json(args.out,dict(raw_manifest_sha256=checks['ledger_sha256'],summary_files=a,
                             summary_exact_replay=True,analysis_source_sha256=s,
                             verification_sha256=sha(args.checks)))
    print(f'Exact regenerated CSV bytes: {len(a)} files; verification {sha(args.checks)}')
