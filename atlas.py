"""Run the full preview locally with Python 3.11."""
from pathlib import Path
import sys,json,hashlib,os
ROOT=Path(__file__).resolve().parent
def verify():
    manifest=json.loads((ROOT/'runtime.json').read_text())
    for name,(size,digest) in manifest.items():
        p=ROOT/name
        if ROOT not in p.resolve().parents or not p.is_file() or p.stat().st_size!=size:
            raise SystemExit('Missing or incomplete file: '+name+' — restore the matching local runtime package.')
        h=hashlib.sha256()
        with p.open('rb') as f:
            for block in iter(lambda:f.read(1048576),b''):h.update(block)
        if h.hexdigest()!=digest:raise SystemExit('SHA-256 mismatch: '+name)
    print('Verified',len(manifest),'runtime files',file=sys.stderr)
if __name__=='__main__':
    if sys.argv[1:]==['--verify']:verify()
    else:
        if '--site' in sys.argv or any(s.startswith('--site=') for s in sys.argv):raise SystemExit('Use the bundled site.')
        verify()
        os.execv(sys.executable,[sys.executable,'-B',str(ROOT/'website/local_v31/server.py'),*sys.argv[1:]])
