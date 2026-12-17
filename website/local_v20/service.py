"""Pin the v19 source review contract before any older data modules are loaded."""
from pathlib import Path
import sys,importlib.util
ROOT=Path(__file__).resolve().parent
PREV=ROOT.parent/'local_v19'
sys.path.insert(1,str(PREV))
spec=importlib.util.spec_from_file_location('atlas19service',PREV/'service.py')
core19=importlib.util.module_from_spec(spec);spec.loader.exec_module(core19)
globals().update({k:v for k,v in vars(core19).items()if not k.startswith('_') and k not in ('ROOT','openapi','spec')})
def openapi():
 doc=core19.openapi()
 doc['info']['version']='1.14.0'
 doc['info']['description']+=' WDI indicators include country-specific source footnotes. A series_break review suppresses change across a change in scope. A subscription count is not a unique subscriber count.'
 return doc
assert len(OPS)==36 and core19.ROOT==PREV and 'industry_reviews'in OPS
# Pin the local default for in-process consumers just as server.py pins its chosen snapshot.
_local_part_loader=part.load
def query(d,op,args):
 if '_folder' not in d and part.load is _local_part_loader:d={**d,'_folder':ROOT/'site'}
 return core19.query(d,op,args)
