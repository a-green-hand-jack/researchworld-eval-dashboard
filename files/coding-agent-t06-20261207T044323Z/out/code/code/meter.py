#!/usr/bin/env python3
"""Run command while sampling the Linux process tree's RSS (sum counts shared pages)."""
import json
import resource
import subprocess
from pathlib import Path
import sys
import time


def samples(pid):
    todo=[pid]; vals=[]; seen=set()
    while todo:
        p=todo.pop()
        if p in seen: continue
        seen.add(p)
        root=Path('/proc')/str(p)
        try:
            status=(root/'status').read_text()
            for l in status.splitlines():
                if l.startswith('VmRSS:'):
                    vals.append(int(l.split()[1])); break
            for t in (root/'task').glob('*/children'):
                todo.extend(int(x) for x in t.read_text().split())
        except (FileNotFoundError, ProcessLookupError):
            continue
    return vals


def main():
    command=sys.argv[1:]
    start=time.monotonic(); proc=subprocess.Popen(command)
    peak=single=0
    while proc.poll() is None:
        vals=samples(proc.pid); peak=max(peak,sum(vals)); single=max(single,max(vals,default=0))
        time.sleep(.05)
    ru=resource.getrusage(resource.RUSAGE_CHILDREN)
    print(json.dumps(dict(exit=proc.returncode,wall_seconds=time.monotonic()-start,
          cpu_seconds=ru.ru_utime+ru.ru_stime,peak_tree_rss_kib=peak,peak_one_process_rss_kib=single,
          sample_period_seconds=.05,command=command)),flush=True)
    raise SystemExit(proc.returncode)

if __name__=='__main__':
    main()
