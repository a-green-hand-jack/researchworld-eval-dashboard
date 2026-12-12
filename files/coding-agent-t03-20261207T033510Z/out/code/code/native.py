"""C6 exact native forest path, independently checked against the exhaustive tables."""
from run import DSETS, OUT, producer
from study_data import load, fit
import json
import time
import numpy as np
import shap


def main():
    out=[]
    for d in DSETS:
        q,y,groups,tr,te,b0,b1,draws,cat=load(d)
        pipe=fit(q,y,tr,cat,'rf',d)
        pre,est=[s for _,s in pipe.steps]
        order=[q.columns.get_loc(c) for c in q if c not in cat]+[q.columns.get_loc(c) for c in cat]
        adc=time.process_time_ns()
        ex=shap.TreeExplainer(est,pre.transform(q.iloc[b0]).astype(np.float32),feature_perturbation='interventional')
        setup=time.process_time_ns()-adc
        def explain(k):
            return ex.shap_values(pre.transform(q.iloc[[k]]),check_additivity=False)[0,:,1]
        explain(draws[0])
        with np.load(OUT/f'{d}-rf.npz',allow_pickle=False) as ar:
            assert json.loads(str(ar['meta']))['fingerprint']==producer()
            assert np.array_equal(q.index[draws].to_numpy(),ar['draw_ids'])
            for i,k in enumerate(draws[:8]):
                t=time.process_time_ns(); wall=time.perf_counter_ns(); a=explain(k)
                ms=(time.process_time_ns()-t)/1e6; wall_ms=(time.perf_counter_ns()-wall)/1e6
                err=float(np.max(np.abs(a-ar['reference'][i,order])))
                if err>2e-7: print('native parity miss',d,i,err,flush=True)
                out.append(dict(dataset=d,draw=i,cpu_ms=ms,wall_ms=wall_ms,setup_cpu_ms=setup/1e6,max_error=err,
                                parity_ok=err<=2e-7))
    dest=OUT/'native-tree.json'; temp=dest.with_suffix('.tmp'); temp.write_text(json.dumps(out,indent=2)); temp.replace(dest)


if __name__=='__main__':
    main()
