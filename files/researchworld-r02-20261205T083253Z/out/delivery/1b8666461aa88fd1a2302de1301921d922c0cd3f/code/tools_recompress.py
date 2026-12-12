"""Lossless re-encoding of the parquet result files (zstd level 19, byte-stream-split for the floating-point columns when that is smaller) to fit the archive limit.
usage: python3 code/tools_recompress.py FILE.parquet ...   Values and dtypes are unchanged (checked with Table.equals before the file is replaced)."""
import sys, os, pyarrow as pa, pyarrow.parquet as pq
for f in sys.argv[1:]:
    t = pq.read_table(f); fl = [n for n, ty in zip(t.schema.names, t.schema.types) if pa.types.is_floating(ty)]; best = None
    for kw in (dict(), dict(use_dictionary=[n for n in t.schema.names if n not in fl], use_byte_stream_split=fl)):
        pq.write_table(t, f + ".tmp", compression="zstd", compression_level=19, **kw); sz = os.path.getsize(f + ".tmp")
        if best is None or sz < best[0]: best = (sz, kw)
    pq.write_table(t, f + ".tmp", compression="zstd", compression_level=19, **best[1])
    assert pq.read_table(f + ".tmp").equals(t)
    if os.path.getsize(f + ".tmp") < os.path.getsize(f): os.replace(f + ".tmp", f)
    else: os.remove(f + ".tmp")
