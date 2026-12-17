"""Source and publication metadata for restricted series, identical for local HTTP and MCP."""
from pathlib import Path
import runpy
previous=Path(__file__).resolve().parent.parent/'local_v9'/'service.py'
v9=runpy.run_path(str(previous),run_name=__name__)
globals().update({k:v for k,v in v9.items() if not k.startswith('__')})
def openapi():
 out=v9['openapi']()
 out['info']['version']='1.5.0'
 out['info']['description']+=' For the local China culture catalogue use sources with indicator for per-period publications, coverage for observed periods, or quality by country and year for flags. Restricted figures are withheld.'
 return out
def query(d,op,args):
 out=v9['query'](d,op,args)
 if 'arts'not in d:return out
 a=d['arts']
 m=args.get('indicator')
 if op=='indicators' and args.get('q'):
  q=args['q'].casefold()
  out['indicators'].update({k:d['meta'][k]['label']for k in a['tables']if q in d['meta'][k]['scope'].casefold()})
 if op=='quality' and args.get('country','CHN')=='CHN':
  flagged=[]
  for key,years in a['attention'].items():
   for t,r in years.items():
    if args.get('year',t)!=t:continue
    flagged.append(dict(country='CHN',period=t,indicator=key,sector=d['meta'][key]['sector'],kind='source_review',action=r['action'],documents=[a['receipts'][doc]['url']for doc in r['sources'] if doc in a['receipts']]))
  out['issues']=list(out['issues'])+flagged
 if op not in ('sources','coverage')or m not in a['tables']:return out
 cfg=d['meta'][m]
 b=d['branches'][cfg['sector']]
 meta=a['index'][b['table']]
 sample=dict(restricted=True,period_unit=cfg['frequency'],perspective=cfg['perspective'],region='CHN',dataset=b['table'],label_en=cfg['scope'],estimate=bool(meta.get('estimate')),edition_count=len({x[1]for y,row in a['tables'][m].items()for x in a['editions'].get(m,{}).get(y,[row])}))
 if op=='coverage':
  if meta.get('frequency')=='月':
   for r in out['rows']:
    r['unobserved_months']=r['missing'];r['missing']=[]
   sample['schedule']='irregular_survey_or_dated_disclosure'
  return {**out,**sample}
 docs={}
 periods={}
 for t,cell in a['tables'][m].items():
  ids=[]
  for point in a['editions'].get(m,{}).get(t,[cell]):
   i=point[1]
   ids.append(i)
   receipt=a['receipts'][i]
   docs[i]={k:receipt[k]for k in ['url','edition','terms','checked','format','provider','landing'] if k in receipt}
  note=a['attention'].get(m,{}).get(t,{})
  periods[t]=dict(documents=ids,selected=cell[1],review=note.get('action'))
 return {**out,**sample,'publications':docs,'references':periods}

