"""Data and results locations: the directories data/ and results/raw/ of the delivered tree (code/ sits next to them), or the environment variables DATA_ROOT and RESULTS_ROOT."""
import os
_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DATA = os.environ.get('DATA_ROOT', os.path.join(_root, 'data'))
RES = os.environ.get('RESULTS_ROOT', os.path.join(_root, 'results', 'raw'))
NQ = os.path.join(RES, 'oll_nq.json') if os.path.exists(os.path.join(RES, 'oll_nq.json')) else os.path.join(_root, 'results', 'oll_nq.json')  # item counts per Open LLM task (07_oll_nq.py)
