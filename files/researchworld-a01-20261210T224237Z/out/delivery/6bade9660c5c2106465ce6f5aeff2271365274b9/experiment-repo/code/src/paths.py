"""Data and results locations: the directories data/ and results/ next to code/ in this tree, or the environment variables DATA_ROOT and RESULTS_ROOT.
results/ doubles as the working directory of the solver jobs (raw JSON lines and .npz at its top level, tables in its sub-directories)."""
import os
_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DATA = os.environ.get('DATA_ROOT', os.path.join(_root, 'data'))
RES = os.environ.get('RESULTS_ROOT', os.path.join(_root, 'results'))
