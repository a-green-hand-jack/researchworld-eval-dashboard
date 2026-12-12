"""Download public datasets into /work/data/raw/<name>/ (run once). python -I code/download_data.py"""
import os, sys
import openml
RAW = "/work/data/raw"
openml.config.set_root_cache_directory(os.path.join(RAW, "openml_cache"))
for name, did in [("pima", 37), ("gmsc", 46929)]:
    ds = openml.datasets.get_dataset(did, download_data=True, download_qualities=False, download_features_meta_data=True)
    X, y, cat, names = ds.get_data(target=ds.default_target_attribute)
    df = X.copy(); df["__target__"] = y
    df.to_csv(f"{RAW}/{name}/{name}.csv", index=False)
    print(name, ds.name, ds.version, ds.upload_date, ds.licence, df.shape, ds.default_target_attribute)
# ACS via folktables: California 2018 1-year person survey
from folktables import ACSDataSource
src = ACSDataSource(survey_year="2018", horizon="1-Year", survey="person", root_dir=f"{RAW}/acs")
d = src.get_data(states=["CA"], download=True)
print("ACS CA 2018", d.shape)
