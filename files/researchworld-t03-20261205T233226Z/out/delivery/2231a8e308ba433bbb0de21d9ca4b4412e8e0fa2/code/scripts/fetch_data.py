"""Download the public data into $SHAPSTAB_RAW (default /hutian/data/raw). Needs network."""
import os, sys, urllib.request, zipfile
RAW = os.environ.get("SHAPSTAB_RAW", "/hutian/data/raw")
os.makedirs(RAW, exist_ok=True)
# German credit (UCI 144)
z = f"{RAW}/german.zip"
urllib.request.urlretrieve("https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip", z)
zipfile.ZipFile(z).extractall(f"{RAW}/german")
# Pima (OpenML 37 v1)
import openml
d = openml.datasets.get_dataset(37, download_data=True)
X, y, _, _ = d.get_data(target=d.default_target_attribute)
X["class"] = y.astype(str).values
X.to_csv(f"{RAW}/pima_openml37.csv", index=False)
# ACS income, California 2018 1-year (folktables 0.0.12)
from folktables import ACSDataSource
ACSDataSource(survey_year="2018", horizon="1-Year", survey="person", root_dir=f"{RAW}/acs").get_data(states=["CA"], download=True)
# Give Me Some Credit (OpenML 46929): download returned HTTP 404 on 2026-12-05; optional dataset, not used if absent
try:
    d = openml.datasets.get_dataset(46929, download_data=True)
    X, y, _, _ = d.get_data(target=d.default_target_attribute); X["class"] = y.astype(str).values
    X.to_csv(f"{RAW}/gmsc_openml46929.csv", index=False)
except Exception as e:
    print("GMSC unavailable:", type(e).__name__)
