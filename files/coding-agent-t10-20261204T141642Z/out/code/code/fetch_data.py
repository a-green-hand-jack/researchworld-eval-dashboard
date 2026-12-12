"""Fetch the exact archived UCI Wine Quality snapshot, if absent."""
import hashlib
from pathlib import Path
from urllib.request import urlopen

p = Path('data/winequality.zip')
url = 'https://archive.ics.uci.edu/static/public/186/wine+quality.zip'
expected = '3ed56667f4b828242bd732d7d1dd7f2861e54432239d7fa63877014cbb0304d4'
if p.exists():
    payload = p.read_bytes()
else:
    with urlopen(url, timeout=45) as f:
        payload = f.read()
if hashlib.sha256(payload).hexdigest() != expected:
    raise SystemExit(f'SHA-256 mismatch: {p} (see README.md; refusing to replace existing data)')
if not p.exists():
    p.parent.mkdir(exist_ok=True)
    p.write_bytes(payload)
print(f'{p}: verified SHA-256 {expected}')
