"""Write a result file so that a full disk / exceeded quota on the cluster does not lose a finished job: write to a temporary file, retry for up to ~1 h, then rename."""
import os, time

def safe_write(path, writer, tries=120, wait=30):
    """writer(fileobj) writes the content; the file appears at `path` only when complete."""
    tmp = path + ".tmp"
    for k in range(tries):
        try:
            with open(tmp, "wb") as f: writer(f)
            os.replace(tmp, path); return
        except OSError as e:
            print(f"HEARTBEAT write of {path} failed ({e}); retry {k + 1}/{tries}", flush=True)
            try: os.remove(tmp)
            except OSError: pass
            time.sleep(wait)
    raise OSError(f"could not write {path}")
