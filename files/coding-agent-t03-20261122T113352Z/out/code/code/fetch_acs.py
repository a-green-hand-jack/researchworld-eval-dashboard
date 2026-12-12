"""Download ACS PUMS 2018 1-year person records for one state via folktables; argv: datadir state(e.g. CA)"""
import sys, os
from folktables import ACSDataSource
datadir, st = sys.argv[1], sys.argv[2]
src = ACSDataSource(survey_year="2018", horizon="1-Year", survey="person", root_dir=os.path.join(datadir, "acs"))
df = src.get_data(states=[st], download=True)
print(st, df.shape)
