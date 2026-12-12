"""Boundary, allocation, access and paired-reduction tests (no real scores)."""
from fractions import Fraction
from hashlib import sha256
from itertools import combinations,product
import json
from math import comb
import os
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from audit import ALPHA, allocation, budget_ladder, classify_counts, count_above, hg_count, hg_count_vec, strata
from fetch import MODEL
from inference import CANDIDATES, common_prefix, render
from panel import read_shard
from record_runtime import dispatch_group
from power import counts,power
from replay import audit_frame, observe_audits, search_block, swap_statistics, trial_draw
from summarize import as_search, evaluate_audit, join_search, paired_difference, points, search_contrasts


def exhaustive_hg(M,m,x,alpha):
    keep=[]
    for W in range(x,M-m+x+1):
        den=comb(M,m)
        p=[comb(W,j)*comb(M-W,m-j) for j in range(m+1)]
        if Fraction(sum(p[:x+1]),den)>=alpha/2 and Fraction(sum(p[x:]),den)>=alpha/2:
            keep.append(W)
    return min(keep),max(keep)


class Design(unittest.TestCase):
    def test_hypergeom_inversion(self):
        cells=list((M,m,x) for M in range(11) for m in range(M+1) for x in range(m+1))
        M,m,x=np.asarray(cells).T
        for a in (Fraction(1,20),Fraction(1,40),Fraction(1,640),Fraction(1,5)):
            known=[exhaustive_hg(*cell,a) for cell in cells]
            actual=[hg_count(*cell,float(a)) for cell in cells]
            self.assertEqual(known,actual)
            vec=list(zip(*hg_count_vec(M,m,x,float(a))))
            self.assertEqual(known,vec)
        # P(X>=1)=.1 exactly at W=1 with M=10 and m=1, so include under strict rejection.
        self.assertEqual(hg_count(10,1,1,.2),(1,10))

    def test_allocations(self):
        for M in range(31):
            for B,m in product(range(M+1),repeat=2):
                m0,m1=allocation(M,B,m)
                self.assertEqual(m0+m1,m)
                self.assertTrue(0<=m0<=M-B and 0<=m1<=B)
                if m>=2 and 0<B<M:
                    self.assertGreaterEqual(min(m0,m1),1)
        self.assertEqual(allocation(20,10,5),(3,2))

    def test_stratum_bounds_missing_singleton_census(self):
        p,lo,hi=strata(10,np.array([3,10,1]),np.array([7,0,9]),np.array([0,10,1]),np.array([4,0,2]),np.array([0,7,1]))
        self.assertTrue(np.isnan(p[0]))
        self.assertEqual((lo[0],hi[0]),(4,7))
        np.testing.assert_allclose(p[1:],[.7,.3])
        np.testing.assert_array_equal(lo[1:],[7,3]);np.testing.assert_array_equal(hi[1:],[7,3])
        np.testing.assert_array_equal(classify_counts(np.array([52,53,51]),np.array([54,54,52]),50,100,2),[-1,1,0])
        np.testing.assert_array_equal(count_above(np.array([0,1,3]),50,2),[False,False,True])
        np.testing.assert_array_equal(count_above(np.array([1000,-1000],dtype='int16'),1920,2),[True,False])

    def test_exact_power_enumeration(self):
        M,m=13,6
        B,s0,s1=counts(M,Fraction(1,2),Fraction(2,5),Fraction(0),Fraction(1,5))
        b=np.arange(M)>=M-B
        y=(np.arange(M)<s0)|(b&(np.arange(M)<M-B+s1))
        a=power(M,m,B,s0,s1,Fraction(0))
        d=[]
        for A in combinations(range(M),m):
            x=int(y[list(A)].sum())
            d.append(hg_count(M,m,x)[0]>B)
        self.assertAlmostEqual(a[0],np.mean(d))
        m0,m1=allocation(M,B,m)
        mult=[]
        for A0,A1 in product(combinations(range(M-B),m0),combinations(range(M-B,M),m1)):
            L=hg_count(M-B,m0,int(y[list(A0)].sum()),ALPHA/2)[0]+hg_count(B,m1,int(y[list(A1)].sum()),ALPHA/2)[0]
            mult.append(L>B)
        self.assertAlmostEqual(a[1],np.mean(mult))

    def test_unexposed_audit_and_flow(self):
        b=np.arange(192)%3==0
        y=(np.arange(192)%7<3).astype('int8')
        seen=[]
        def oracle(idx):
            self.assertEqual(len(np.unique(idx)),len(idx))
            self.assertLess(len(idx),len(b))
            seen.append(idx.copy())
            return y[idx]
        budgets=budget_ladder(len(y))
        raw=observe_audits(b,oracle,np.random.default_rng(42),budgets)
        self.assertEqual(len(seen),3)
        np.testing.assert_array_equal(raw[:,1],budgets)
        f=audit_frame(raw,np.repeat(24,len(raw)),len(y))
        self.assertNotIn('W',f.columns)
        f['W']=y.sum()
        for m,a in f.groupby('m'):
            fs,ds,ps=evaluate_audit(a.reset_index(drop=True),m,key=dict(dataset='test'),real=True)
            self.assertEqual(len(fs),16)
            self.assertEqual(len(ps),5*(4+2*3*3))
            self.assertEqual({(p['method'],p['baseline']) for p in ps},
                             {('paired_srs','direct_srs'),('poststrat_srs','direct_srs'),('allocated','direct_srs'),
                              ('allocated','poststrat_srs'),('allocated','paired_srs')})
            self.assertTrue(any(d['units_n']==0 and np.isnan(d['value']) for d in ds))
            self.assertTrue(all(d['units_n']<=1 for d in ds))

    def test_cached_reuse_large_count_interval_direction(self):
        # B is persisted as int16; the rational numerator 100*500 does not fit.
        raw=np.repeat([[500,128,32,20,12,33,20,12]],3,axis=0)
        q=audit_frame(raw,np.arange(3),1920,T=np.array([70,10,34]),K=32,N=2048)
        q['W']=[700,450,550]
        _,d,_=evaluate_audit(q,0,key=dict(dataset='test'),real=True)
        for tau in (0,.02):
            a={r['outcome']:r['count'] for r in d if r['method']=='reuse' and r['tau']==tau and
                 r['truth_class']=='all' and r['margin_group']=='all'}
            self.assertEqual(a,dict(promote=1,rule_out=1,abstain=1))
        f,_,p=evaluate_audit(q,128,key=dict(dataset='test'),real=True,include_zero=True)
        self.assertEqual(len(f),16)
        self.assertEqual(len(p),13*(4+2*3*(3+6)))
        projected=[r for r in p if r['baseline']=='projected' and r['metric']=='rmse']
        self.assertEqual(len(projected),4)
        self.assertTrue(all(r['units_n']==0 and np.isnan(r['value']) for r in projected))

    def test_search_join_and_truth_denominators(self):
        N=162
        y=np.zeros((N,33),dtype=np.int8)
        y[:,0]=1  # impossible improvement at threshold zero, intentional
        perms,orders=map(np.stack,zip(*(trial_draw(N,0,i) for i in range(5))))
        tab,au=search_block(y,y.sum(axis=0),128,perms,orders,0,0,'real',clones=True,audit=True)
        tab=as_search(tab)
        self.assertEqual(len(au),5*len(budget_ladder(N-128)))
        self.assertTrue((tab.reuse==0).all() and (tab.fresh==0).all() and (tab.swap_switches==0).all())
        lv,tr=search_contrasts(tab)
        main=tr[tr.primary&(tr.tau==0)&(tr.metric=='nontransfer_given_reuse_lift')].iloc[0]
        self.assertTrue(np.isnan(main.value))
        self.assertEqual(main.units_n,0)
        q=points(tab)
        q=q[(q.tau==0)&(q.method=='both_on_t')&(q.outcome=='promote')&(q.truth_class=='improved')]
        self.assertTrue((q.units_n==0).all() and q.value.isna().all())
        a=tab[(tab.K==4)&(tab.scenario=='real')];b=tab[(tab.K==32)&(tab.scenario=='real')]
        with self.assertRaises(ValueError):
            join_search(a,b.iloc[:-1])
        with self.assertRaises(pd.errors.MergeError):
            join_search(pd.concat([a,a]),b)

    def test_paired_empty_and_zero_discordance(self):
        x = np.zeros(400,dtype=bool)
        r = paired_difference(x,x,binary=True)
        self.assertEqual((r['value'],r['units_n'],r['discordant_plus'],r['discordant_minus']),(0,400,0,0))
        self.assertAlmostEqual(r['mc_hi'],1-(.0125)**(1/400))
        self.assertAlmostEqual(r['mc_lo'],-r['mc_hi'])
        self.assertEqual(r['mc_interval'],'bonferroni_exact_discordance')
        r = paired_difference([],[],binary=True)
        self.assertEqual(r['units_n'],0)
        self.assertTrue(np.isnan(r['mc_hi']))

    def test_exact_swap_expectation_and_priority(self):
        y=np.array([[1,0,0],[1,1,0],[0,0,1],[1,0,1],[0,1,1],[0,0,0]])
        for order in ((0,1,2),(2,1,0),(1,2,0)):
            Y=y[:,order]
            for n in (1,2,4):
                gap,lev=Fraction(0),Fraction(0)
                switch_total=0
                for T in combinations(range(len(Y)),n):
                    V=sorted(set(range(len(Y)))-set(T))
                    ref_counts=Y[list(T)].sum(axis=0)
                    i=int(np.argmax(ref_counts))
                    gap+=Fraction(int(ref_counts[i]),n)-Fraction(int(Y[V,i].sum()),len(V))
                    after=np.stack([Y[list((set(T)-{out})|{ins})].sum(axis=0) for out,ins in product(T,V)])
                    count,twice=swap_statistics(ref_counts[None,:],after[None,:,:],np.array([i]))
                    self.assertEqual(count[0],sum(int(a.argmax())!=i for a in after))
                    lev+=Fraction(int(twice[0]),2*len(after))
                    switch_total+=int(count[0])
                self.assertGreater(switch_total,0)
                # Both are sums over the same uniform T. No division by n in the half-leverage count.
                self.assertEqual(gap,lev)

    def test_dispatch_times_not_confused_with_runtime(self):
        launches=[('first',dict(ref='A',created_at=100.)),('last',dict(ref='B',created_at=120.))]
        seen=[dict(ended=[dict(ref='A',state='succeeded',closed_at=200.,ran=65.)])]
        with tempfile.TemporaryDirectory() as d:
            for name,mtime in [('first',180.),('last',220.)]:
                out=Path(d)/name; out.touch(); os.utime(out,(mtime,mtime))
            ledger=dispatch_group(seen,launches,lambda name:Path(d)/name)
            self.assertEqual(ledger['submit_to_last_artifact_write_seconds'],120.)
            self.assertNotIn('submit_to_last_scheduler_completion_seconds',ledger)
            self.assertEqual(ledger['jobs'][0]['scheduler_ran_seconds'],65.)
            self.assertIsNone(ledger['jobs'][1]['completed_at'])
            seen[0]['ended'].append(dict(ref='B',state='failed',closed_at=250.))
            with self.assertRaisesRegex(ValueError,'terminal state failed'):
                dispatch_group(seen,launches,lambda name:Path(d)/name)

    def test_retained_shard_prompt_and_score_integrity(self):
        ids = [24]
        gold = {24:dict(question='Choose the even number.',options=['2','3','5'],answer='A',category='fixture')}
        rows = []
        for p in CANDIDATES:
            prompt = render(p,gold[24]['question'],gold[24]['options'])
            rows.append(dict(item_id=24,prompt_id=p,answer='A',choice='B',correct=False,subject='fixture',n_choices=3,
                             prompt_tokens=32,prefill_tokens=16,prompt_sha256=sha256(prompt.encode()).hexdigest(),
                             eval_seconds=1.,logit_margin=.1))
        settings = dict(shard=0,shards=1,items=1,calls=33,workers=1,threads=1,model=MODEL,llama_cpp='0.3.38',
                        standalone_predictions_checked=0,prompt_tokens=32*33,physical_prefill_tokens=16*33,
                        choice_tokens_committed=33,additional_decoding_steps=0)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); path=root/'shard-00.parquet'
            path.with_suffix('.json').write_text(json.dumps(settings))
            pq.write_table(pa.Table.from_pylist(rows),path)
            out,_=read_shard(ids,gold,root,1,0)
            self.assertEqual(len(out),33)
            rows[-1]['prompt_sha256']='0'*64
            pq.write_table(pa.Table.from_pylist(rows),path)
            with self.assertRaisesRegex(ValueError,'scoring/data/encoding mismatch'):
                read_shard(ids,gold,root,1,0)

    def test_prefix(self):
        self.assertEqual(common_prefix([[1,2,3,4],[1,2,3,5]]),3)
        self.assertEqual(common_prefix([[1,2,3,4],[1,2,3]]),2)


if __name__=='__main__':
    unittest.main()
