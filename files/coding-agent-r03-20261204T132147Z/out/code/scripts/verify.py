"""Verify major invariants in the finished artifact and the body page limit."""
from pathlib import Path
import re
import numpy as np
import pandas as pd
from pypdf import PdfReader
from experiment import DATASETS, OUT, fold_sets, load

ROOT=Path(__file__).resolve().parents[1]


def main():
    records=pd.read_csv(OUT/'losses.csv.gz',keep_default_na=False,usecols=[
        'dataset','split','history','fold','rep','design','model','cluster','complete','k','method','count','visible','sq','absolute'])
    ps=pd.read_csv(OUT/'panels.csv',keep_default_na=False)
    for row in ps.itertuples():
        probes=row.probes.split(';') if row.probes else []
        targets=row.target_block.split(';')
        assert len(set(probes))==row.k
        if row.design=='audit':
            assert set(probes).isdisjoint(targets)
    for name in DATASETS:
        x, meta, _=load(name)
        known=dict(zip(meta.index,np.isfinite(x).sum(axis=1)))
        for split, f, tr, te, _ in fold_sets(name,x,meta):
            rows=records.query('dataset==@name and split==@split and fold==@f and history=="Native"')
            assert set(rows.model)==set(meta.index[te])
            assert set(rows.model).isdisjoint(meta.index[tr])
            audit=rows[rows.design=='audit']
            np.testing.assert_array_equal(audit['count'],audit.model.map(known))
            for col in ['sq','absolute','count']:
                am=audit.pivot(index=['model','k'],columns='method',values=col)
                np.testing.assert_array_equal(am.Trace,am.Transfer)
            assert (rows.visible<=rows.k+1e-10).all()
            complete_deployment=rows[rows.complete & (rows.design=='deployment')]
            np.testing.assert_allclose(complete_deployment['count'],x.shape[1]-complete_deployment.k)
            np.testing.assert_allclose(complete_deployment.visible,complete_deployment.k)
    pdf=PdfReader(ROOT/'paper'/'main.pdf')
    pages=[pg.extract_text() for pg in pdf.pages]
    ref=next(i for i,s in enumerate(pages) if re.search(r'(?m)^(?:\d+\s*)?References(?:\d+)?[ \t]*$',s))
    assert ref<=9, ref
    assert 'NeurIPS Paper Checklist' in '\n'.join(pages)
    assert 'Broader impacts' in '\n'.join(pages)
    print(f'Validated {len(records):,} model-loss records, {len(ps):,} panels, and final PDF ({ref} body pages, {len(pages)} total).')

if __name__=='__main__':
    main()
