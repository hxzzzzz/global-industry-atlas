"""Listen on loopback only and reuse the established REST and MCP adapters."""
import runpy,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent/'local_v14'
import service
sys.path.insert(1,str(BASE))
assert service.ROOT==ROOT
if __name__=='__main__':
 if not any(a=='--site'or a.startswith('--site=')for a in sys.argv):sys.argv.extend(['--site',str(ROOT/'site')])
 runpy.run_path(str(BASE/'server.py'),run_name='__main__')
else:
 globals().update({k:v for k,v in runpy.run_path(str(BASE/'server.py')).items()if not k.startswith('__')and k!='ROOT'})
