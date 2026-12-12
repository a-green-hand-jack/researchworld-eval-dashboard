#!/usr/bin/env python3
"""Fetch and verify the only input data asset (no account, no node attributes)."""
import hashlib
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'data/facebook_combined.txt.gz'
URL = 'https://snap.stanford.edu/data/facebook_combined.txt.gz'
SHA256 = '125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7'


def verify(blob):
    if hashlib.sha256(blob).hexdigest() != SHA256:
        raise ValueError('Unexpected SNAP archive hash; do not silently change data versions')


def main():
    if DEST.exists():
        verify(DEST.read_bytes())
    else:
        with urlopen(URL, timeout=45) as response:
            blob = response.read()
        verify(blob)
        DEST.parent.mkdir(exist_ok=True)
        DEST.write_bytes(blob)
    print(f'Verified {DEST.name}: {SHA256}')


if __name__ == '__main__':
    main()
