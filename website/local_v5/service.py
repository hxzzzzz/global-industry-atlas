"""Source discovery only for local NRTA statistics. No bulk redistribution of observations."""
from pathlib import Path
import importlib.util
spec=importlib.util.spec_from_file_location('earlier_service',Path(__file__).resolve().parent.parent/'local_v4/service.py')
source=importlib.util.module_from_spec(spec)
spec.loader.exec_module(source)
OPS,Error,openapi,schema=source.OPS,source.Error,source.openapi,source.schema
def query(d,op,args):
 out=source.query(d,op,args)
 if 'permits' not in d:return out
 if op in ('regions','sources','catalog','quality','revisions','updates') and not args.get('indicator') and args.get('country','CHN')=='CHN':
  yy=args.get('year','').replace('-Q','Q')
  keyword=args.get('q','').casefold()
  data=d['permits']
  entries={}
  for r in data['records']:
   if yy and not r['period'].startswith(yy):continue
   src=data['sources'][r['ref']]
   if op=='quality' and not any(w in r['warnings'] for w in ['annual','note','split','discrepancy','classes']):continue
   if op=='revisions':continue
   subject=' '.join(str(a[0]) for name in ['topics','regions'] for a in r[name])
   search='中国 CHN 影视娱乐 广电总局 发行许可 NRTA drama licensing '+r['period']+' '+r['label']+' '+r['id']+' '+subject
   if keyword not in search.casefold():continue
   entries[r['id']+'_'+r['period']]=dict(period=r['period'],format=r['label'],source=src['url'],published=src['published'],
     attachment=src.get('annualTable' if len(r['period'])==4 else 'attachment',{}).get('url'),checked=src['checked'],secondary=src['secondary'],flags=r['warnings'],
     has_issuer=bool(r['regions']),has_genre=bool(r['topics']))
  if entries:out.update(permit_metadata=entries,permit_access='Local research only. Metadata and references only. Issuing or reviewing body, not market location.')
 return out
