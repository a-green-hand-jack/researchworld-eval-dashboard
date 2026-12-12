"""Load HELM-MMLU v1.13.0 score matrix (models x 57 subjects), n_q per subject, and the board's 'All Subjects' EM."""
import json, numpy as np
def load_helm(root):
    tabs = json.load(open(f"{root}/groups/mmlu.json"))
    allt = tabs[0]; subj = tabs[1:]
    names = [r[0]['value'] for r in allt['rows']]
    ix = allt['header']; em = [h['value'] for h in ix].index('EM'); ne = [h['value'] for h in ix].index('# eval')
    board = np.array([r[em].get('value', np.nan) for r in allt['rows']], float)
    tasks, S, NQ = [], [], []
    for t in subj:
        assert [r[0]['value'] for r in t['rows']] == names
        tasks.append(t['title'].replace('subject: ', ''))
        S.append([r[em].get('value', np.nan) for r in t['rows']])
        NQ.append([r[ne].get('value', np.nan) for r in t['rows']])
    S = np.array(S, float).T; NQ = np.array(NQ, float).T
    return dict(models=names, tasks=tasks, S=S, NQ=NQ, board=board)
