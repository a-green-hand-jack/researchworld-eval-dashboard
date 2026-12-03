"""Write results/MANIFEST.json: code commit, pinned data revisions, input pickles (size, sha256 of first 1 MB + length), CSVs with row counts."""
import os, json, glob, hashlib, subprocess, time
R = os.path.join(os.path.dirname(__file__), '..'); RES = '/hutian/data/results'
def sh(p): 
    h = hashlib.sha256(); f = open(p, 'rb'); h.update(f.read(1 << 20)); return h.hexdigest()[:16]
m = dict(generated_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
         code_commit=subprocess.run(['git', '-C', R, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip(),
         code_dirty=bool(subprocess.run(['git', '-C', R, 'status', '--porcelain', 'code'], capture_output=True, text=True).stdout.strip()),
         data=dict(mteb='embeddings-benchmark/results@6dabbcc68c28ea5f180ce7df79347b3ca9cc6383 (CC0)', ollb1='huggingface open-llm-leaderboard-old/results@23474373f8874f9057d23b97e5a41e911d2721c5 (licence not declared)'),
         seeds=dict(outer_org_folds=7, target_folds=2024, selector_draws='sha256 of key data|scheme|outer|selector|k|draw (exp.seed_of)', bootstrap='B=1000, seed from bytes of data+cond (analyse_main.py)'),
         main_grid_pickles={os.path.basename(f): dict(bytes=os.path.getsize(f), sha256_head=sh(f)) for f in sorted(glob.glob(f'{RES}/*_*_*.pkl')) if 'quick' not in f},
         csv={os.path.basename(f): sum(1 for _ in open(f)) - 1 for f in sorted(glob.glob(f'{R}/results/*.csv'))})
json.dump(m, open(f'{R}/results/MANIFEST.json', 'w'), indent=1); print('manifest', len(m['main_grid_pickles']), 'pickles', len(m['csv']), 'csvs')
