#!/usr/bin/env python3
"""Generate round-trippable publication strings from keyed result rows."""
import argparse
import json
from pathlib import Path


AUDIT = Path(__file__).resolve().parent
ROOT = AUDIT.parents[1]


def select(value, keys):
    for key in keys:
        if isinstance(key, dict):
            (value,) = (r for r in value if all(r.get(k) == v for k, v in key.items()))
        else:
            value = value[key]
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='compare with the staged export without writing')
    args = parser.parse_args()
    data, display = {}, []
    for spec in json.loads((AUDIT / 'display_sources.json').read_text()):
        path = spec['path']
        if path not in data:
            data[path] = json.loads((ROOT / path).read_text())
        value = select(data[path], spec['select'])
        scale = spec.get('scale', 1)
        display.append({
            **{f: spec[f] for f in ('claim_id', 'unit', 'scope')},
            'display': format(value * scale, spec['format']),
            'source_ref': f'{path}: {json.dumps(spec["select"], sort_keys=True)}',
        })
    output = AUDIT / 'display_values.json'
    payload = json.dumps(display, indent=2) + '\n'
    if args.check:
        if output.read_text() != payload:
            raise SystemExit('Publication values differ from the producing rows')
    else:
        output.write_text(payload)


if __name__ == '__main__':
    main()
