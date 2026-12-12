"""Continue an interrupted decode using contiguous, identified, flushed prediction parts."""
import argparse
import csv
from pathlib import Path
import re
from struct import pack, unpack_from


def records(path):
    b=path.read_bytes(); magic,n=unpack_from('<4sI',b)
    assert magic==b'MPQ1'
    p=8; parts=[]; ids=set()
    for _ in range(n):
        i,_k,l=unpack_from('<III',b,p)
        assert i not in ids; ids.add(i); end=p+12+l
        parts.append((i,b[p:end])); p=end
    assert p==len(b)
    return parts


def assemble(parts,raw):
    expected=[i for i,_ in raw]; rows=[]; cols=None
    for p in parts:
        with p.open(newline='') as f:
            rd=csv.DictReader(f)
            if cols is None: cols=rd.fieldnames
            assert rd.fieldnames==cols and cols==['id','choices','trie_tokens','logical_tokens']+[f'p{i}' for i in range(16)]
            for row in rd:
                assert int(row['id'])==expected[len(rows)]
                rows.append(row)
    return cols,rows


def combine_times(dest,logs):
    text=[]
    for field in ['real','user','sys']:
        s=0.
        for f in logs:
            mm=re.findall(rf'^{field}\s+(\d+)m([\d.]+)s$',f.read_text(),re.M)
            assert len(mm)==1, f
            s+=60*int(mm[0][0])+float(mm[0][1])
        text.append(f'{field}\t{int(s//60)}m{s%60:.3f}s')
    dest.write_text('Combined timed inference invocations, including the terminated attempt. See: '+
                    ', '.join(str(x) for x in logs)+'\n'+'\n'.join(text)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='mode',required=True)
    for mode in ['suffix','merge']:
        q=sub.add_parser(mode); q.add_argument('original',type=Path); q.add_argument('out',type=Path)
        q.add_argument('predictions',nargs='+',type=Path)
    q=sub.add_parser('timing'); q.add_argument('out',type=Path); q.add_argument('logs',nargs='+',type=Path)
    a=p.parse_args()
    if a.mode=='timing': combine_times(a.out,a.logs)
    else:
        raw=records(a.original); cols,rows=assemble(a.predictions,raw)
        if a.mode=='suffix':
            left=raw[len(rows):]; assert left
            a.out.write_bytes(pack('<4sI',b'MPQ1',len(left))+b''.join(b for _,b in left))
            print(f'{len(rows)} persisted rows, {len(left)} rows to evaluate')
        else:
            assert len(rows)==len(raw)
            with a.out.open('w',newline='') as f:
                w=csv.DictWriter(f,cols,lineterminator='\n'); w.writeheader(); w.writerows(rows)
            print(f'{len(rows)} rows in locked order')
