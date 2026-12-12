"""Shared helpers for the analysis scripts: loading result files, design labels, assertions."""
import glob, os
import numpy as np, pandas as pd

DESIGN = {"arena55k": "crowd", "arena140k": "crowd", "mt_human": "expert", "mt_gpt4": "judge", "nba": "sports"}


def family(ds):
    return ds.split(":")[0].split("+")[0]


def load_dir(pattern):
    fs = sorted(glob.glob(pattern))
    assert fs, f"no files match {pattern}"
    df = pd.concat([pd.read_csv(f, keep_default_na=False, na_values=[""]).assign(file=os.path.basename(f)) for f in fs], ignore_index=True)
    return df


def label_design(df):
    df["family"] = df.dataset.map(family)
    df["design"] = df.family.map(DESIGN)
    assert df.design.notna().all(), df[df.design.isna()].dataset.unique()
    df["subset"] = df.dataset.map(lambda s: s.partition(":")[2].partition("+")[0])
    return df


def claim_id(df):
    return (df.dataset + "|" + df.adv + "|" + df.type + "|" + df.k.astype(str) + "|" + df.nameA.astype(str) + "|" + df.nameB.fillna("").astype(str))
