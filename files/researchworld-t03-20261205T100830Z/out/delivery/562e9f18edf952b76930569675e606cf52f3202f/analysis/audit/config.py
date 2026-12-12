"""Protocol constants; pilot has disjoint cases and namespaces."""

import hashlib
import numpy as np

MASTER = 26051205
B = 32
CAP_MULTIPLES = (4, 16, 48)
REPEATS = 32
EPS = 1e-8
CHECK_TOL = 2e-10
NBOOT = 2000
METHODS = ('kernel', 'leverage', 'permutation')
MODELS = ('german-rf', 'german-boost', 'acs-rf', 'acs-boost', 'acs-mlp')
FEATURES = {
    'german': ('checking', 'duration', 'credit_history', 'purpose', 'amount',
               'savings', 'employment', 'installment_rate', 'status_sex', 'debtors',
               'residence', 'property', 'age', 'other_installment', 'housing', 'n_credits',
               'job', 'dependents', 'telephone', 'foreign_worker'),
    'acs': ('AGEP', 'COW', 'SCHL', 'MAR', 'OCCP', 'POBP', 'RELP', 'WKHP', 'SEX', 'RAC1P'),
}
ASSETS = {
    'german.zip': ('https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip',
                   'e12d9d5def6845c0622634a1cd2ab87fa470668c4298f1ec52a4e403376a435b'),
    'acs2018ca.zip': ('https://www2.census.gov/programs-surveys/acs/data/pums/2018/1-Year/csv_pca.zip',
                      '6194ade52892ddb0e41903f7d3b49399842f08eeebd42e6b19ee8e417affbf79'),
}


def seedseq(*key):
    # Explicit namespaces rather than dependence on traversal/shard order.
    text = '/'.join(map(str, (MASTER, *key))).encode('ascii')
    return np.random.SeedSequence(np.frombuffer(hashlib.sha256(text).digest(), '<u4'))


def rng(*key):
    return np.random.default_rng(seedseq(*key))


def seed32(*key):
    return int(seedseq(*key).generate_state(1)[0])


def kernel_seeds(*key):
    # MT19937 supports seed arrays: avoid birthday collisions from 32-bit seeds.
    return seedseq(*key).generate_state(4, dtype=np.uint32)


def seed_words(*key):
    return seedseq(*key).generate_state(4, dtype=np.uint32)
