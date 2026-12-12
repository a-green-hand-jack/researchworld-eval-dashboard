"""Join pinned HF contents to pinned run records; decompose the BBH family."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

from archive_fetch import (get_index, candidates, sample, file_url, RESULTS_SHA,
                           AUDIT_SEED, PER_DECILE)
from census import targets, ABS
from inputs import check_sources, HF_TASKS
from sensitivity import variant

BBH_COUNTS={
    'boolean_expressions':2,'causal_judgement':2,'date_understanding':6,'disambiguation_qa':3,
    'formal_fallacies':2,'geometric_shapes':11,'hyperbaton':2,'logical_deduction_five_objects':5,
    'logical_deduction_seven_objects':7,'logical_deduction_three_objects':3,'movie_recommendation':6,
    'navigate':2,'object_counting':19,'penguins_in_a_table':5,'reasoning_about_colored_objects':18,
    'ruin_names':6,'salient_translation_error_detection':6,'snarks':2,'sports_understanding':2,
    'temporal_sequences':4,'tracking_shuffled_objects_five_objects':5,'tracking_shuffled_objects_seven_objects':7,
    'tracking_shuffled_objects_three_objects':3,'web_of_lies':2,
}
BBH=['leaderboard_bbh_'+s for s in sorted(BBH_COUNTS)]
MU={'leaderboard_musr_murder_mysteries':2,'leaderboard_musr_object_placements':5,
    'leaderboard_musr_team_allocation':3}
DATASETS=['wis-k/instruction-following-eval','SaylorTwift/bbh','lighteval/MATH-Hard','Idavidrein/gpqa',
          'TAUR-Lab/MuSR','TIGER-Lab/MMLU-Pro']
FAMILY=['leaderboard_ifeval','leaderboard_bbh','leaderboard_math_hard','leaderboard_gpqa','leaderboard_musr','leaderboard_mmlu_pro']
NSHOT=[0,3,4,0,0,5]
MATCH_TOL=1e-10


def family_metrics(r,j):
    """Return raw+displayed scores and BBH children if family configuration is complete."""
    ky=FAMILY[j]; rr=r['results']; cfg=r['configs']; v=r['versions']
    if ky not in rr:
        raise ValueError('family_missing')
    children=sorted(r['group_subtasks'].get(ky,[ky]))
    if len(children)!=[1,24,7,3,3,1][j]: raise ValueError('incomplete_child_set')
    for k in children:
        split = ((None,'train') if j==3 else
                 (('train' if j==0 else k.removeprefix('leaderboard_musr_') if j==4 else 'test'),None))
        if k not in cfg or cfg[k].get('dataset_path')!=DATASETS[j] or (cfg[k].get('test_split'),cfg[k].get('validation_split'))!=split:
            raise ValueError('dataset_or_split_mismatch')
        ns=r['n-samples'][k]
        if ns['effective']!=ns['original'] or ns['original']<=0: raise ValueError('limited_sample')
        if r['n-shot'][k]!=NSHOT[j]: raise ValueError('nshot_mismatch')
    if j==0:
        if v[ky]!=2.: raise ValueError('ifeval_version')
        raw=(rr[ky]['prompt_level_strict_acc,none']+rr[ky]['inst_level_strict_acc,none'])/2
        display=raw
    elif j==1:
        if children!=BBH: raise ValueError('bbh_noncanonical')
        n_opt=np.array([len(cfg[k]['doc_to_choice']) for k in children])
        if not all(isinstance(cfg[k]['doc_to_choice'],list) and cfg[k].get('dataset_name')==k.removeprefix('leaderboard_bbh_') and v[k]==0. for k in children):
            raise ValueError('bbh_choice_or_version')
        if list(n_opt)!=[BBH_COUNTS[k.removeprefix('leaderboard_bbh_')] for k in children]:
            raise ValueError('bbh_not_fixed_canonical_choices')
        child_raw=np.array([rr[k]['acc_norm,none'] for k in children]); chance=1/n_opt
        child=np.maximum(0.,(child_raw-chance)/(1-chance))
        raw=np.mean(child_raw); display=np.mean(child)
        return float(raw),float(display),child,child_raw
    elif j==2:
        if any(v[k] not in (1.,2.,3.) for k in children): raise ValueError('math_version')
        raw=rr[ky]['exact_match,none']; display=raw
    elif j==3:
        if any(v[k]!=1. or len(cfg[k]['doc_to_choice'])!=4 for k in children): raise ValueError('gpqa_choice_or_version')
        raw=rr[ky]['acc_norm,none']; display=max(0.,(raw-.25)/.75)
    elif j==4:
        if set(children)!=set(MU) or any(v[k]!=1. for k in children): raise ValueError('musr_children_or_version')
        vals=np.array([rr[k]['acc_norm,none'] for k in children]); ch=np.array([1/MU[k] for k in children]);
        raw=np.mean(vals); display=np.maximum(0.,(vals-ch)/(1-ch)).mean()
    else:
        if v[ky]!=.1: raise ValueError('mmlupro_version')
        raw=rr[ky]['acc,none']; display=max(0.,(raw-.10)/.90)
    return float(raw),float(display),None,None


def identity(r,model,sha,dtype,chat):
    c=r.get('config',{})
    args=dict(a.split('=',1) for a in c.get('model_args','').split(',') if '=' in a)
    if r.get('model_name')!=model: return 'model_name_conflict'
    if c.get('model_dtype','').removeprefix('torch.')!=dtype or args.get('dtype')!=dtype: return 'precision_conflict'
    if bool(r.get('chat_template_sha'))!=chat or bool(r.get('chat_template'))!=chat: return 'chat_template_conflict'
    if r.get('model_source')!='hf' or c.get('limit') is not None: return 'backend_or_limited_run'
    if args.get('peft'):
        if args.get('peft')!=model or c.get('peft_sha')!=sha: return 'adapter_identity_conflict'
    else:
        if args.get('pretrained')!=model or c.get('model_sha')!=sha: return 'revision_or_name_conflict'
        rev=args.get('revision','')
        if re.fullmatch('[0-9a-f]{40}',rev) and rev!=sha: return 'explicit_revision_conflict'
    return 'identity_match'


def archive_date(path):
    f=path.rsplit('/',1)[-1]
    if not re.fullmatch(r'results_\d{4}-\d\d-\d\dT\d\d-\d\d-\d\d(?:\.\d+)?\.json',f):
        raise ValueError(f'Unexpected result filename timestamp syntax: {f}')
    # Fixed-width lexical order is chronological for these timestamped filenames.
    return f.removesuffix('.json')


def run(root,out):
    ix=get_index(root); by=candidates(ix)
    p=pd.read_parquet(root/'hf.parquet')
    wanted=sample(root)
    wanted['archive_candidates']=wanted.fullname.map(lambda v:len(by.get(v,[])))
    wanted['status']='not_sampled'
    fl=json.loads((root/'archive_downloads.json').read_bytes())
    rowlog=[]; filelog=[]; match=[]; cases=[]
    for ii,q in wanted.loc[wanted.sampled].iterrows():
        rawp=p.loc[ii,[v+' Raw' for v in HF_TASKS]].to_numpy(float)
        dispp=p.loc[ii,HF_TASKS].to_numpy(float)/100
        chosen=[None]*6; all_identity=[]
        files=sorted(by.get(q.fullname,[]),key=lambda z:archive_date(z['path']))
        for z in files:
            path=z['path']
            record=dict(id=q.eval_name,path=path,url=file_url(z),git_oid=z['oid'],archive_bytes=z['size'],**fl[path])
            if fl[path]['status']!='downloaded':
                filelog.append(record); continue
            body=(root/'hf_archive'/f"{z['oid']}.json").read_bytes()
            assert sha256(body).hexdigest()==fl[path]['sha256']
            r=json.loads(body)
            match_id=identity(r,q.fullname,q['Model sha'],q.Precision,q['Chat Template'])
            record['identity']=match_id
            record['run_date']=r.get('date')
            record['harness_git']=r.get('git_hash')
            record['template_sha']=r.get('chat_template_sha')
            if match_id=='identity_match':
                all_identity.append(path)
                for j,fam in enumerate(HF_TASKS):
                    lab=fam+'_cfg'
                    try:
                        v=family_metrics(r,j)
                    except (ValueError,KeyError,TypeError) as e:
                        record[lab]=str(e)
                        continue
                    if not (np.isfinite(v[0]) and np.isfinite(v[1])):
                        record[lab]='nonfinite'; continue
                    record[lab]='eligible'
                    record[fam+'_raw_residual']=v[0]-rawp[j]
                    record[fam+'_display_residual']=v[1]-dispp[j]
                    # Selection is by filename date after identity/configuration filters.
                    # Residual checks never promote older or closer-scoring files.
                    chosen[j]=(path,*v)
            filelog.append(record)
        rec=dict(id=q.eval_name,fullname=q.fullname,precision=q.Precision,model_sha=q['Model sha'],rank=q['rank'],
                 decile=q.decile,leader_included=q.leader,n_candidates=len(files),n_identity=len(all_identity))
        er=np.full(6,np.nan); en=np.full(6,np.nan)
        for j,fam in enumerate(HF_TASKS):
            if chosen[j] is None:
                rec[fam+'_file']=''; continue
            rec[fam+'_file']=chosen[j][0]
            er[j]=chosen[j][1]-rawp[j]; en[j]=chosen[j][2]-dispp[j]
            rec[fam+'_raw_residual']=er[j]; rec[fam+'_display_residual']=en[j]
        if not files: status='no_path'
        elif not all_identity: status='no_identity_match'
        elif any(v is None for v in chosen): status='incomplete_family_configuration'
        elif np.max(np.abs(er))>MATCH_TOL or np.max(np.abs(en))>MATCH_TOL: status='unreconciled_scores'
        else: status='verified'; match.append((q.eval_name,dispp,rawp,chosen[1][3],chosen[1][4],q['rank']))
        rec['status']=status; rowlog.append(rec); wanted.loc[ii,'status']=status
    out.mkdir(parents=True,exist_ok=True)
    oo=pd.DataFrame(rowlog)
    dd=pd.DataFrame(filelog)
    seen=pd.DataFrame([{k:v for k,v in z.items() if k not in ['url']} for z in ix['items']])
    seen.to_parquet(out/'results_index.parquet',index=False)
    wanted.drop(columns=['order']).to_parquet(out/'audit_population.parquet',index=False)
    dd.to_parquet(out/'archive_candidates.parquet',index=False)
    oo.to_parquet(out/'archive_joins.parquet',index=False)
    (out/'index_pages.json').write_text(json.dumps(ix['pages'],indent=2)+'\n')
    if len(match)<2:
        raise ValueError('Too few reconciled scorecards for an audited finer board')
    ids,baseline,_,child,_,_=zip(*match)
    baseline=np.asarray(baseline); child=np.asarray(child)
    assert np.max(np.abs(np.mean(child,axis=1)-baseline[:,1]))<=MATCH_TOL
    xx=np.column_stack((baseline[:,0],child,baseline[:,2:]))
    s,t,l,r=targets(baseline)
    tr=pd.DataFrame(dict(paired_median=~l[:,:2].any(axis=1),near=r<=(len(r)+9)//10),index=list(ids))
    grids=[]; churn=[]
    for name,matrix in [('matched_six_families',baseline),('matched_BBH_children',xx)]:
        cs,g,h=variant('hf_task_unit',name,matrix,list(ids),base_tr=tr,caps=ABS)
        cases.extend(cs); grids.extend(g); churn.append(h)
    pd.concat(cases,ignore_index=True).to_parquet(out/'task_unit_cases.parquet',index=False)
    pd.DataFrame(grids).to_csv(out/'task_unit_grid.csv',index=False)
    pd.DataFrame(churn).to_csv(out/'task_unit_cohort.csv',index=False)
    score_fields=[HF_TASKS[0],*BBH,*HF_TASKS[2:]]
    res=dict(results_commit=RESULTS_SHA,results_release_date='2025-03-15',full_eligible=len(wanted),
             full_exact_name_path_coverage=int((wanted.archive_candidates>0).sum()),
             count_distinct_candidate_paths=int(len(set(dd.path))),count_download_failures=int((dd.status!='downloaded').sum()),
             result_index_n_files=sum(len(ls) for ls in by.values()),result_index_size_bytes=sum(a['size'] for ls in by.values() for a in ls),
             sample_seed=AUDIT_SEED,sample_per_decile=PER_DECILE,selected=len(oo),
             selected_baseline_leaders=int(oo.leader_included.sum()),
             verified_count=len(match),statuses=dict(Counter(oo.status)),
             n_identity_multiple=int((oo.n_identity>1).sum()),
             max_absolute_verified_residual=float(oo.loc[oo.status=='verified',oo.columns.str.endswith('_residual')].abs().max().max()),
             verified_by_mean_decile={int(k):int(v) for k,v in oo.loc[oo.status=='verified'].decile.value_counts().sort_index().items()},
             tasks=score_fields,bbh_n_choices=BBH_COUNTS,absolute_tolerance=MATCH_TOL)
    (out/'audit_overview.json').write_text(json.dumps(res,indent=2)+'\n')
    print(json.dumps(res,indent=2),flush=True)


def main():
    p=argparse.ArgumentParser(__doc__); p.add_argument('--data',type=Path,required=True); p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(); check_sources(a.data); run(a.data,a.out)


if __name__=='__main__':
    main()
