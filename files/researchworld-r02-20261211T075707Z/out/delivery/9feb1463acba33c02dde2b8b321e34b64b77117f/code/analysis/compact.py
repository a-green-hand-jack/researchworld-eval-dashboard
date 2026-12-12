"""Lossless recompression of the delivered parquet files (zstd level 19, byte-stream-split for float columns), so that the code ZIP stays well below the venue's 100 MB.
Each file is rewritten only if the new table is identical to the old one (pyarrow Table.equals) and smaller.
usage: python3 code/analysis/compact.py results"""
import sys, os, io
import pyarrow as pa, pyarrow.parquet as pq

tot0 = tot1 = 0
for d, _, fs in os.walk(sys.argv[1]):
    for f in fs:
        p = os.path.join(d, f)
        if not f.endswith(".parquet") or os.path.getsize(p) < 500_000: continue
        t = pq.read_table(p)
        fl = [n for n, ty in zip(t.schema.names, t.schema.types) if pa.types.is_floating(ty)]
        b = io.BytesIO()
        pq.write_table(t, b, compression="zstd", compression_level=19, use_dictionary=[n for n in t.schema.names if n not in fl], use_byte_stream_split=fl)
        old = os.path.getsize(p); new = len(b.getvalue())
        assert pq.read_table(io.BytesIO(b.getvalue())).equals(t), p
        tot0 += old
        if new < old:
            with open(p, "wb") as o: o.write(b.getvalue())
            tot1 += new
        else:
            tot1 += old
        print(f"{p}: {old/1e6:.1f} -> {min(old, new)/1e6:.1f} MB")
print(f"total {tot0/1e6:.1f} -> {tot1/1e6:.1f} MB")
