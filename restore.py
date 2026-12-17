"""Restore only missing, hash-matched v31 files from an authorized local folder."""
from pathlib import Path
import hashlib,json,sys,shutil
root=Path(__file__).resolve().parent
if len(sys.argv)!=2:raise SystemExit('python3 -B restore.py /path/to/authorized/full-preview')
source=Path(sys.argv[1]).resolve(strict=True)
todo=[]
for key,(size,sha) in json.loads((root/'runtime.json').read_text()).items():
    dst=root/key
    if root not in dst.resolve().parents or dst.is_symlink():raise SystemExit('Unsafe target')
    file=dst if dst.exists() else source/key
    if file!=dst and source not in file.resolve().parents:raise SystemExit('Unsafe source')
    if not file.is_file() or file.stat().st_size!=size or hashlib.sha256(file.read_bytes()).hexdigest()!=sha:
        raise SystemExit('Missing or mismatched: '+key)
    if file!=dst:todo.append((file,dst))
for file,dst in todo:
    dst.parent.mkdir(parents=True,exist_ok=True)
    with file.open('rb') as f,dst.open('xb') as g:shutil.copyfileobj(f,g)
print('Restored',len(todo),'local files. Run python3 -B atlas.py --verify')
