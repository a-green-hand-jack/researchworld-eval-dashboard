"""Loader for results/e1_synth.csv. Rows of D=5 tasks were appended without the two optional columns (log10leb, leb_nan),
so in the file their t_task value sits in the log10leb column. This loader undoes that shift."""
import numpy as np, pandas as pd
def load_e1(path):
    df = pd.read_csv(path)
    m = df.D == 5
    assert df.loc[m, 'leb_nan'].isna().all()
    df.loc[m, 't_task'] = df.loc[m, 'log10leb']
    df.loc[m, ['log10leb', 'leb_nan']] = np.nan
    return df
