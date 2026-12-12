"""Atomic Parquet writes, including known row-ID and source-version metadata."""
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq


def put_rows(path,rows,schema=None):
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    if schema is None:
        # Arrow otherwise infers fields from the first row; failed rows may lack diagnostic fields.
        names = list(dict.fromkeys(k for r in rows for k in r))
        table = pa.table({k:[row.get(k) for row in rows] for k in names})
    else:
        table = pa.Table.from_pylist(rows,schema=schema)
    tmp = path.with_suffix('.tmp')
    pq.write_table(table,tmp,compression='zstd',write_statistics=True)
    tmp.replace(path)


def read_frame(path):
    return pq.read_table(path).to_pandas()
