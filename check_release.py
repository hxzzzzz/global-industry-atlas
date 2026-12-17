"""Verify the exact tracked tree against the reviewed snapshot before each push."""
import hashlib, json, subprocess, sys
from pathlib import Path
base=Path(__file__).resolve().parent
def check(ok,msg):
    if not ok:raise SystemExit(msg)
allow=json.loads((base/'release.json').read_text())
rights=json.loads((base/'rights.json').read_text())
site='website/local_v31/site/'
expected=set()
for key,t in rights.items():
    check(t['rights'] in ('open','research','link'),key)
    if t['rights']=='open':
        check(t['terms'].startswith('https://') and t['credit'] and len(t['files'])==3,key)
        for name,h in t['files'].items():
            check(name in ['pro-'+key+ext for ext in ['.js','.parquet','.json']] and allow.get(site+name)==h,name)
            expected.add(site+name)
    else:check(not t['files'],key)
check(expected=={k for k in allow if k.startswith(site+'pro-')},'Table list mismatch')
for k,v in allow.items():
    f=base/k
    check(base in f.resolve().parents and not f.is_symlink() and hashlib.sha256(f.read_bytes()).hexdigest()==v,k)
if '--index' in sys.argv:
    def git(*args):return subprocess.check_output(['git',*args],cwd=base)
    staged=set(git('ls-files','-z').decode().strip('\0').split('\0'))
    check(staged==set(allow)|{'release.json'},'Unexpected tracked files')
    check(not git('diff','--name-only'),'Working files differ from index')
print(len(allow)+1,'files;',len(expected)//3,'open tables verified')
