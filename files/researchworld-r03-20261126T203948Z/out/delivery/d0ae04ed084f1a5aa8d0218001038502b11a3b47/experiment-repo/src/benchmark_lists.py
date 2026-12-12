"""Dump task-name lists of selected official MTEB benchmarks (needs mteb>=2 venv). usage: python benchmark_lists.py out.json"""
import sys, json, mteb
names = ['MTEB(eng, v1)', 'MTEB(eng, v2)', 'MTEB(Multilingual, v2)', 'MTEB(Europe, v1)', 'MTEB(deu, v1)', 'MTEB(fra, v1)', 'MTEB(rus, v1.1)', 'MTEB(cmn, v1)', 'MTEB(Code, v1)', 'MTEB(indic, v1)', 'MTEB(pol, v1)', 'MTEB(jpn, v1)', 'MTEB(kor, v1)', 'MTEB(Medical, v1)', 'MTEB(Law, v1)', 'MTEB(Scandinavian, v1)', 'MTEB(Multilingual, v1)']
out = {}
for n in names:
    try: out[n] = [t.metadata.name for t in mteb.get_benchmark(n).tasks]
    except Exception as e: print('skip', n, type(e).__name__)
json.dump(out, open(sys.argv[1], 'w'), indent=0); print({k: len(v) for k, v in out.items()})
