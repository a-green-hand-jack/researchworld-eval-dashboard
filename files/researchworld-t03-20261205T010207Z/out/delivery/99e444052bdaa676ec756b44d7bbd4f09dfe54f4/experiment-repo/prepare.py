"""Download separately, then create disjoint cohorts and train fixed models; no test evaluation."""
import hashlib,json,os,pickle,zipfile,time
import numpy as np,pandas as pd
from sklearn.ensemble import RandomForestClassifier,GradientBoostingClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from folktables import ACSIncome

os.makedirs('artifacts',exist_ok=True)
rng=np.random.default_rng(20261204)
g=pd.read_csv('data/german.data',sep=r'\s+',header=None)
y=(g.pop(20)==2).astype(int).to_numpy() # UCI bad credit is positive
# Fixed lexical coding for nominal fields; one field remains one player.
for c in g:
    if not pd.api.types.is_numeric_dtype(g[c]): g[c]=pd.Categorical(g[c]).codes
X=g.to_numpy(float)
# Split by covariate group: no repeated group in calibration/test; remaining duplicates fit.
groups=pd.util.hash_pandas_object(g,index=False).to_numpy(); u=np.unique(groups); rng.shuffle(u)
# Allocate groups approximating sizes, not individual records; sampling one row per held-out group.
testgroups=u[:250]; calgroups=u[250:400]; fitgroups=u[400:]
fit=np.flatnonzero(np.isin(groups,fitgroups)); cal=np.array([rng.choice(np.flatnonzero(groups==a)) for a in calgroups]); test=np.array([rng.choice(np.flatnonzero(groups==a)) for a in testgroups])
sets={'german':dict(X=X,y=y,fit=fit,cal=cal,test=test,names=[f'field_{i+1}' for i in range(20)],positive='bad credit')}
# 2024 PUMS renamed/revised household relationship to RELSHIPP; use it as
# the one relationship player, not as a numerical recode of historical RELP.
features=[('RELSHIPP' if c=='RELP' else c) for c in ACSIncome._features]
cols=list(set(features+['PINCP','PWGTP','SERIALNO']))
with zipfile.ZipFile('data/csv_pca.zip') as z:
    with z.open('psam_p06.csv') as f: acs=pd.read_csv(f,usecols=cols,low_memory=False)
acs=ACSIncome._preprocess(acs).copy().reset_index(drop=True)
# Drop records without SERIALNO. Sample one eligible person per held-out SERIALNO group;
# these may include group-quarters records and are not all private households.
acs=acs[acs.SERIALNO.notna()].reset_index(drop=True)
house=acs.SERIALNO.astype(str).to_numpy(); ids=np.unique(house); rng.shuffle(ids)
th=ids[:640]; ch=ids[640:890]; fh=ids[890:]
# Randomly permuting rows before deduplication samples one eligible person per SERIALNO group uniformly.
permutation=rng.permutation(len(house)); first=pd.DataFrame({'house':house[permutation],'row':permutation}).drop_duplicates('house').set_index('house')['row']
test=first.loc[th].to_numpy(); cal=first.loc[ch].to_numpy(); candidates=np.flatnonzero(pd.Series(house).isin(fh).to_numpy()); fit=rng.choice(candidates,size=min(20000,len(candidates)),replace=False)
X=acs[features].to_numpy(dtype=float); y=(acs.PINCP.to_numpy()>50000).astype(int)
# Fixed training median fill, field-local.
med=np.nanmedian(X[fit],axis=0); X=np.where(np.isfinite(X),X,med)
sets['acs']=dict(X=X,y=y,fit=fit,cal=cal,test=test,names=features,positive='annual income > $50,000',households=len(ids),medians=med.tolist())
summary={}
for name,s in sets.items():
    X,y,fit=s['X'],s['y'],s['fit']; s['background']=rng.choice(fit,32,replace=False)
    models={'rf':RandomForestClassifier(n_estimators=80,max_depth=6,min_samples_leaf=5,n_jobs=1,random_state=410), 'gb':GradientBoostingClassifier(n_estimators=80,max_depth=3,min_samples_leaf=10,learning_rate=.08,random_state=411)}
    if name=='acs': models['mlp']=make_pipeline(StandardScaler(),MLPClassifier(hidden_layer_sizes=(32,16),alpha=.001,max_iter=200,random_state=412,early_stopping=True))
    s['models']={}
    for key,model in models.items():
        t=time.perf_counter(); model.fit(X[fit],y[fit]); print(name,key,'fit sec',time.perf_counter()-t,flush=True); s['models'][key]=model
    with open('artifacts/'+name+'.pkl','wb') as f: pickle.dump(s,f,protocol=5)
    summary[name]={'fit':len(fit),'cal':len(s['cal']),'test':len(s['test']),'background_indices':s['background'].tolist(),'total_eligible':len(X),'fields':s['names'],'positive':s['positive'],'fit_class_rate':float(y[fit].mean())}
    # Historical output keys retain their original names for artifact compatibility;
    # both count SERIALNO groups, which can include group quarters.
    if name=='acs':summary[name]['eligible_households']=s['households']
    else:summary[name]['unique_covariate_groups']=len(u)
with open('artifacts/cohorts.json','w') as f:json.dump(summary,f,indent=2)
