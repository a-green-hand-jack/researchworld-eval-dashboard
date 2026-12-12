import pickle,sys,pol; from pol import *; from custom_selective import TARGET_COVERAGE_DEFAULT
exec(open('final_body.py').read())
cache=pickle.load(open(sys.argv[1],'rb')); seeds=range(8) if sys.argv[1]=='cache.pkl' else range(8,16)
for n,P in BASE.items(): show(n,evaluate(cache,P,seeds))
show('final',evaluate(cache,SelectivePolicy,seeds))
for d in ['adult','compas','law_school']:
    print(d,[SelectivePolicy(random_state=s).fit(cache[(d,s)]['cp'],cache[(d,s)]['cy'],cache[(d,s)]['cg']).band_width_ for s in seeds])
