from pathlib import Path
import importlib.util
spec=importlib.util.spec_from_file_location('regional_service',Path(__file__).resolve().parent.parent/'local_v3/service.py')
source=importlib.util.module_from_spec(spec)
spec.loader.exec_module(source)
OPS,Error,openapi,schema=source.OPS,source.Error,source.openapi,source.schema
def query(d,op,args):
 out=source.query(d,op,args)
 if op=='coverage' and args.get('indicator','').startswith('asuse_'):
  out['surveyWindows']=d['asuse']['waves']
  out['scope']='MoSPI ASUSE · Unincorporated non-agricultural establishments. Period keys are survey end months.'
 return out
