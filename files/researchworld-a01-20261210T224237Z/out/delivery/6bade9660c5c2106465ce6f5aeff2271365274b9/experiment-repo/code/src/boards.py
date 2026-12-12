"""The two boards as score matrices: Open LLM Leaderboard `contents` (n=4497 after dedupe, m=6, floor-normalised 0-100) and HELM-MMLU v1.13.0 (n=79, m=57, accuracy 0-1)."""
import numpy as np, pandas as pd
from data_helm import load_helm
OLL_COLS = ['IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO']

class Board:
    def __init__(self, name, S, U, tasks, models, eps=None, meta=None):
        self.name, self.S, self.U, self.tasks, self.models, self.eps, self.meta = name, S, U, tasks, models, eps, meta
        self.n, self.m = S.shape
        self.sigma = S.std(0)                                  # cross-model SD per task (population)

def load_oll(path, dedupe='best', scale='floor'):
    """dedupe: 'best' (highest Average per fullname) | 'latest' (most recent submission); scale: 'floor' (board's floor-normalised columns, as published) | 'raw' (unnormalised accuracy x100)"""
    d = pd.read_parquet(path)
    if dedupe == 'best':   d = d.sort_values('Average ⬆️', ascending=False, kind='stable').drop_duplicates('fullname')
    elif dedupe == 'latest': d = d.sort_values('Submission Date', ascending=False, kind='stable').drop_duplicates('fullname')
    cols = OLL_COLS if scale == 'floor' else [c + ' Raw' for c in OLL_COLS]
    X = d[cols].values.astype(float) * (1.0 if scale == 'floor' else 100.0)
    o = np.argsort(-(d['Average ⬆️'].values if scale == 'floor' else X.mean(1)), kind='stable')
    d = d.iloc[o].reset_index(drop=True); X = X[o]
    return Board('oll', X, np.full(6, 100.0), OLL_COLS, d['fullname'].tolist(), None, d)

def load_helm_board(root):
    h = load_helm(root)
    o = np.argsort(-h['S'].mean(1), kind='stable')
    return Board('helm', h['S'][o], np.ones(h['S'].shape[1]), h['tasks'], [h['models'][i] for i in o], 1.0 / h['NQ'][0], dict(nq=h['NQ'][0]))
