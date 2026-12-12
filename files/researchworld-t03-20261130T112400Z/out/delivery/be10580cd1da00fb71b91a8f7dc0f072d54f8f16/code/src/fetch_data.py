"""Download the public datasets into $SHAPREL_DATA (default /hutian/data). Run once:  python3 src/fetch_data.py
german   UCI Statlog German Credit (CC BY 4.0), static zip of https://archive.ics.uci.edu/dataset/144
pima     OpenML data id 37 (fetched on first use by src/common.py through the openml package; cached under $SHAPREL_DATA/openml)
gmsc     Give Me Some Credit, original Kaggle cs-training.csv. DEVIATION: OpenML 46929 returned 404 for the data file in this
         environment, so the file is taken from the Hugging Face mirror algcache/GiveMeSomeCredit.
acs      folktables 0.0.12, ACS PUMS 2018 1-Year person file for Michigan (psam_p26.csv), download from census.gov
"""
import os, io, zipfile, urllib.request
DATA = os.environ.get("SHAPREL_DATA", "/hutian/data")


def get(url):
    with urllib.request.urlopen(url, timeout=300) as r: return r.read()


def german():
    os.makedirs(f"{DATA}/german", exist_ok=True)
    zipfile.ZipFile(io.BytesIO(get("https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip"))).extractall(f"{DATA}/german")


def gmsc():
    os.makedirs(f"{DATA}/gmsc", exist_ok=True)
    zipfile.ZipFile(io.BytesIO(get("https://huggingface.co/datasets/algcache/GiveMeSomeCredit/resolve/main/Give-Me-Some-Credit.zip"))).extractall(f"{DATA}/gmsc")


def acs():
    from folktables import ACSDataSource
    ACSDataSource(survey_year="2018", horizon="1-Year", survey="person", root_dir=f"{DATA}/acs").get_data(states=["MI"], download=True)


def pima():
    import openml
    openml.config.set_root_cache_directory(f"{DATA}/openml")
    openml.datasets.get_dataset(37, download_data=True)


if __name__ == "__main__":
    for f in (german, gmsc, acs, pima):
        try: f(); print("ok", f.__name__)
        except Exception as e: print("FAILED", f.__name__, e)
