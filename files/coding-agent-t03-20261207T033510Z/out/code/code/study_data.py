"""Pinned data acquisition and the only split/fit policy."""
from pathlib import Path
from hashlib import sha256
from urllib.request import urlretrieve
from zipfile import ZipFile
import sys
import numpy as np
import pandas as pd
from scipy.io import arff
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[1]
DSETS = ('german','acs','pima')
MODELS = ('lr','rf')
INPUTS = {
    'german.zip': ('https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip', 'e12d9d5def6845c0622634a1cd2ab87fa470668c4298f1ec52a4e403376a435b'),
    'csv_pca.zip': ('https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/csv_pca.zip', 'fa3e473e13b09bb6d9f915c7f5c58b8405a8e48d22c43f30d43055a8a6c52882'),
    'diabetes.arff': ('https://api.openml.org/data/v1/download/37/diabetes.arff', '4eddd5b2b64679e8888348e306520a393d6a28e1ddc9643cfb76fc5d912d6d40'),
}


def seed(*key):
    return int.from_bytes(sha256('|'.join(map(str, (20261207,*key))).encode()).digest()[:8], 'little')


def rng(*key):
    return np.random.default_rng(seed(*key))


def files(download=False):
    for name,(url,hexdigest) in INPUTS.items():
        p=ROOT/'data'/name
        if not p.exists() and download:
            p.parent.mkdir(exist_ok=True)
            temp=p.with_suffix('.part')
            urlretrieve(url,temp)
            if sha256(temp.read_bytes()).hexdigest()!=hexdigest:
                raise ValueError(f'Wrong digest for {temp}')
            temp.replace(p)
        if sha256(p.read_bytes()).hexdigest()!=hexdigest:
            raise ValueError(f'Wrong digest for {p}')


def load(d):
    base=ROOT/'data'
    if d=='german':
        cols=['checking','duration','credit_history','purpose','credit_amount','savings','employment',
              'installment_rate','personal_status','other_debtors','residence','property','age',
              'other_installment','housing','existing_credits','job','dependents','telephone','foreign_worker']
        with ZipFile(base/'german.zip') as z, z.open('german.data') as f:
            q=pd.read_csv(f,sep=r'\s+',header=None,names=cols+['y'])
        cat=[k for k in cols if q[k].dtype.kind not in 'iuf']
        y=q.pop('y').to_numpy()==2
    elif d=='pima':
        q=pd.DataFrame(arff.loadarff(base/'diabetes.arff')[0]); cat=[]
        y=q.pop('class').to_numpy()==b'tested_positive'
    elif d=='acs':
        from folktables import ACSIncome
        from folktables.acs import adult_filter
        cols=ACSIncome.features
        source_cols=['RELSHIPP' if k=='RELP' else k for k in cols]
        with ZipFile(base/'csv_pca.zip') as z, z.open('psam_p06.csv') as f:
            q=pd.read_csv(f, usecols=source_cols+['PINCP','PWGTP','SERIALNO'],dtype={'SERIALNO':str})
        q=adult_filter(q.rename(columns={'RELSHIPP':'RELP'}))
        features,y,_=ACSIncome.df_to_numpy(q)
        cat=[k for k in cols if k not in ('AGEP','SCHL','WKHP')]
        group=q.SERIALNO.to_numpy()
        q=pd.DataFrame(features,columns=cols,index=q.index)
    else:
        raise KeyError(d)
    # Lossless raw categorical tokens can be replaced by arbitrary numeric IDs; the
    # train-only encoders below learn categories/unknowns from train rows only.
    for k in cat:
        if q[k].dtype.kind not in 'iuf':
            q[k]=q[k].map(lambda tok: int(tok[1:]))
    if d!='acs':
        group=pd.util.hash_pandas_object(q,index=False).astype(str).to_numpy()
    assert np.isfinite(q.to_numpy()).all() and not pd.isna(group).any()
    tr,te=next(GroupShuffleSplit(n_splits=1,train_size=.70,random_state=seed('split',d)%2**32)
               .split(q,y,group))
    assert set(group[tr]).isdisjoint(group[te])
    b0,b1=np.split(rng('background',d).choice(tr,32,replace=False),2)
    draws=rng('draws',d).choice(te,320,replace=True)
    return q,np.asarray(y,dtype=int),group,tr,te,b0,b1,draws,cat


def fit(q,y,tr,cat,model,d):
    num=[k for k in q if k not in cat]
    if model=='lr':
        prep=ColumnTransformer([('num',StandardScaler(),num),
                ('cat',OneHotEncoder(handle_unknown='ignore'),cat)])
        est=LogisticRegression(C=1,max_iter=2000)
    elif model=='rf':
        prep=ColumnTransformer([('num','passthrough',num),
                ('cat',OrdinalEncoder(handle_unknown='use_encoded_value',unknown_value=-1),cat)])
        est=RandomForestClassifier(n_estimators=80,max_depth=8,min_samples_leaf=5,n_jobs=1,
                                   random_state=seed('forest',d)%2**32)
    else:
        raise KeyError(model)
    return make_pipeline(prep,est).fit(q.iloc[tr],y[tr])


if __name__=='__main__':
    files('--download' in sys.argv)
