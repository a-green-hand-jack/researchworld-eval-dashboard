#!/usr/bin/env python3
"""Download pinned SNAP file with TLS verification and reject wrong content."""
import hashlib, urllib.request
from pathlib import Path
url='https://snap.stanford.edu/data/facebook_combined.txt.gz'
expected='125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7'
path=Path('data/facebook_combined.txt.gz'); path.parent.mkdir(parents=True,exist_ok=True)
with urllib.request.urlopen(url,timeout=120) as r: data=r.read()
digest=hashlib.sha256(data).hexdigest()
if digest!=expected: raise ValueError(f'graph digest mismatch: {digest}')
path.write_bytes(data); print(f'Wrote {path}: sha256 {digest}, {len(data)} bytes')
