"""Datasets: fetch (network) and load (offline). Raw matrices hold numeric values and integer category codes.

A dataset is a dict: X (n, d) float64 raw features, y (n,) {0,1} (1 = the *positive* class that is explained),
names, is_cat (d,) bool, train/test index arrays. Splits are fixed by `SPLIT_SEED`.
"""
import os, io, zipfile, numpy as np, pandas as pd

RAW = os.environ.get("SHAP_RAW", "/hutian/work/raw")
SPLIT_SEED = 20261203

GERMAN_NAMES = ["status_checking", "duration", "credit_history", "purpose", "credit_amount", "savings", "employment_since",
                "installment_rate", "personal_status_sex", "other_debtors", "residence_since", "property", "age",
                "other_installment", "housing", "existing_credits", "job", "liable_people", "telephone", "foreign_worker"]
GERMAN_NUM = {"duration", "credit_amount", "installment_rate", "residence_since", "age", "existing_credits", "liable_people"}

ACS_YEAR, ACS_STATE = "2018", "CA"
ACS_N = 30000   # rows drawn from the state file; 2/3 train, 1/3 test
ACS_TASKS = {   # task -> (folktables problem, categorical features, features dropped as constant in one state)
    "acs_income": ("ACSIncome", {"COW", "MAR", "OCCP", "POBP", "RELP", "SEX", "RAC1P"}, set()),
    "acs_employment": ("ACSEmployment", {"MAR", "RELP", "DIS", "ESP", "CIT", "MIG", "MIL", "ANC", "NATIVITY", "DEAR", "DEYE", "DREM", "SEX", "RAC1P"}, set()),
    "acs_pubcov": ("ACSPublicCoverage", {"MAR", "SEX", "DIS", "ESP", "CIT", "MIG", "MIL", "ANC", "NATIVITY", "DEAR", "DEYE", "DREM", "ESR", "FER", "RAC1P"}, {"ST"}),
    "acs_mobility": ("ACSMobility", {"MAR", "SEX", "DIS", "ESP", "CIT", "MIL", "ANC", "NATIVITY", "RELP", "DEAR", "DEYE", "DREM", "RAC1P", "GCL", "COW", "ESR"}, set()),
}
# Wide ACS task: the ACSIncome target and filters, with the ten ACSIncome features first and then extra PUMS columns in a
# fixed (seeded) order; acs_wide{d} uses the first d of that list (nested subsets of one task: d varies, data does not).
# Excluded: the income components that define the target (PINCP, WAGP, PERNP, INTP, OIP, PAP, RETP, SEMP, SSIP, SSP, POVPIP),
# allocation flags (F*), replicate weights, identifiers, constant and >90 %-missing columns, and string duplicates (NAICSP, SOCP).
WIDE_BASE = ["AGEP", "COW", "SCHL", "MAR", "OCCP", "POBP", "RELP", "WKHP", "SEX", "RAC1P"]
WIDE_EXTRA = ["CIT", "DDRS", "DEAR", "DEYE", "DOUT", "DPHY", "DREM", "ENG", "FER", "GCL", "HINS1", "HINS2", "HINS3", "HINS4",
              "HINS5", "HINS6", "HINS7", "JWMNP", "JWRIP", "JWTR", "LANX", "MARHD", "MARHM", "MARHT", "MARHW", "MARHYP", "MIG",
              "MIL", "NWAB", "NWAV", "NWLA", "NWLK", "NWRE", "SCH", "SCHG", "WKL", "WKW", "WRK", "YOEP", "ANC", "ANC1P", "ANC2P",
              "DECADE", "DIS", "DRIVESP", "ESP", "ESR", "FOD1P", "HICOV", "HISP", "INDP", "LANP", "MIGSP", "MSP", "NATIVITY", "NOP",
              "OC", "PAOC", "POWPUMA", "POWSP", "PRIVCOV", "PUBCOV", "QTRBIR", "RAC2P", "RAC3P", "RACAIAN", "RACASN", "RACBLK",
              "RACNH", "RACNUM", "RACPI", "RACSOR", "RACWHT", "SCIENGP", "WAOB", "PUMA", "JWAP", "JWDP"]
WIDE_NUMERIC = {"AGEP", "WKHP", "JWMNP", "YOEP", "MARHYP", "NOP"}  # everything else is a raw categorical code
WIDE_SIZES = (20, 40, 60)
WIDE_ORDER = WIDE_BASE + [WIDE_EXTRA[i] for i in np.random.default_rng(5).permutation(len(WIDE_EXTRA))]
DATASETS = ["german", "pima"] + list(ACS_TASKS) + [f"acs_wide{d}" for d in WIDE_SIZES]


def fetch_all():
    """Download the raw files into RAW (needs network)."""
    import urllib.request
    os.makedirs(RAW, exist_ok=True)
    zp = f"{RAW}/german.zip"
    if not os.path.exists(zp):
        urllib.request.urlretrieve("https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip", zp)
    from sklearn.datasets import fetch_openml
    fetch_openml(data_id=37, as_frame=True, data_home=f"{RAW}/openml")
    from folktables import ACSDataSource
    ACSDataSource(survey_year=ACS_YEAR, horizon="1-Year", survey="person", root_dir=f"{RAW}/acs").get_data(states=[ACS_STATE], download=True)


def _split(y, test_frac, rng, stratify=True):
    n = len(y); idx = rng.permutation(n)
    if stratify:
        te = []
        for c in np.unique(y):
            ic = idx[y[idx] == c]; te.append(ic[: int(round(test_frac * len(ic)))])
        te = np.sort(np.concatenate(te))
    else:
        te = np.sort(idx[: int(round(test_frac * n))])
    tr = np.setdiff1d(np.arange(n), te)
    return tr, te


def _codes(df, cols):
    out = np.zeros((len(df), len(cols)))
    for j, c in enumerate(cols):
        out[:, j] = pd.Categorical(df[c]).codes
    return out


def load(name):
    rng = np.random.default_rng(SPLIT_SEED)
    if name == "german":
        with zipfile.ZipFile(f"{RAW}/german.zip") as z:
            df = pd.read_csv(io.BytesIO(z.read("german.data")), sep=" ", header=None)
        names = GERMAN_NAMES
        X = np.zeros((len(df), 20)); is_cat = np.zeros(20, bool)
        for j, nm in enumerate(names):
            if nm in GERMAN_NUM: X[:, j] = df[j].astype(float).values
            else: X[:, j] = pd.Categorical(df[j]).codes; is_cat[j] = True
        y = (df[20].values == 2).astype(int)  # positive = bad credit risk
        tr, te = _split(y, 0.3, rng)
        info = "UCI Statlog German Credit (id 144), positive = bad risk"
    elif name == "pima":
        from sklearn.datasets import fetch_openml
        d = fetch_openml(data_id=37, as_frame=True, data_home=f"{RAW}/openml")
        names = list(d.data.columns); X = d.data.values.astype(float); is_cat = np.zeros(X.shape[1], bool)
        y = (d.target.values == "tested_positive").astype(int)
        tr, te = _split(y, 0.25, rng)
        info = "OpenML 37 (Pima diabetes) v1, positive = tested_positive"
    elif name.startswith("acs_wide"):
        import folktables
        from folktables import ACSDataSource
        dw = int(name[len("acs_wide"):]); feats = WIDE_ORDER[:dw]
        df = ACSDataSource(survey_year=ACS_YEAR, horizon="1-Year", survey="person", root_dir=f"{RAW}/acs").get_data(states=[ACS_STATE], download=False)
        t = folktables.ACSIncome
        dfp = t._preprocess(df)
        sel = rng.choice(len(dfp), size=min(ACS_N, len(dfp)), replace=False); dfp = dfp.iloc[np.sort(sel)]
        y = np.asarray(t._target_transform(dfp[t.target])).astype(int)
        X = np.zeros((len(dfp), dw)); is_cat = np.array([f not in WIDE_NUMERIC for f in feats])
        for j, f in enumerate(feats):
            col = dfp[f].astype(float).fillna(-1 if is_cat[j] else 0).values   # not-applicable: own category / zero
            if is_cat[j]: _, col = np.unique(col, return_inverse=True)
            X[:, j] = col
        names = feats
        tr, te = _split(y, 1 / 3, rng)
        info = f"folktables ACSIncome target/filters, {dw} PUMS columns, {ACS_STATE} {ACS_YEAR} 1-year, {len(y)} random rows"
    elif name in ACS_TASKS:
        import folktables
        prob, catset, drop = ACS_TASKS[name]
        task = getattr(folktables, prob)
        from folktables import ACSDataSource
        df = ACSDataSource(survey_year=ACS_YEAR, horizon="1-Year", survey="person", root_dir=f"{RAW}/acs").get_data(states=[ACS_STATE], download=False)
        feats = [f for f in task.features if f not in drop]
        t = folktables.BasicProblem(features=feats, target=task.target, target_transform=task._target_transform,
                                    preprocess=task._preprocess, postprocess=task._postprocess, group=task._group)
        Xa, ya, _ = t.df_to_numpy(df)
        sel = rng.choice(len(ya), size=min(ACS_N, len(ya)), replace=False)
        X = Xa[np.sort(sel)].astype(float); y = ya[np.sort(sel)].astype(int)
        names = feats; is_cat = np.array([f in catset for f in feats])
        # category codes: map raw values to 0..K-1 by sorted unique over the sampled rows
        for j in np.where(is_cat)[0]:
            u, inv = np.unique(X[:, j], return_inverse=True); X[:, j] = inv
        tr, te = _split(y, 1 / 3, rng)
        info = f"folktables {prob}, {ACS_STATE} {ACS_YEAR} 1-year PUMS, {len(y)} random rows"
    else:
        raise KeyError(name)
    return dict(name=name, X=X, y=y, names=list(names), is_cat=is_cat, train=tr, test=te, info=info)
