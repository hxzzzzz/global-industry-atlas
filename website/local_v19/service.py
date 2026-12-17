"""Read-only v19 service. A source discrepancy is scoped to a single row, release and period."""
from pathlib import Path
import importlib.util,sys,math,re,hashlib,json
ROOT=Path(__file__).resolve().parent
V17=ROOT.parent/'local_v17'
spec=importlib.util.spec_from_file_location('atlas17service',V17/'service.py')
prev=importlib.util.module_from_spec(spec);spec.loader.exec_module(prev)
base=prev.base
part=base.prev
PRE,Error,part_id,trade_part,io_part,account_part,allow,card,checked,unpack,proper_period=[getattr(prev,k)for k in
 ('PRE','Error','part_id','trade_part','io_part','account_part','allow','card','checked','unpack','proper_period')]
import reports_api
NAME='industry_reviews'
OPS={**prev.OPS,reports_api.NAME:reports_api.OPS,NAME:('原报与复算差异及出处。Source discrepancies and withheld calculations for one table and exact geographic scope.',
 ['table','geo'],['series','period','edition','page','limit'])}
EDITION='An edition code in metadata.publishedEditions, such as 2024, 2018-03, overview or detail. One edition never fills gaps from another. The default latest uses the newest reported value at each period.'
def schema(op):
 if op==reports_api.NAME:return reports_api.schema()
 if op!=NAME:
  rule=prev.schema(op)
  if op in ('industry_observations','industry_series'):
   rule['properties']['edition']['description']=EDITION
  return rule
 f=prev.schema('industry_series')['properties']
 g=prev.schema('industry_observations')['properties']
 return dict(type='object',additionalProperties=False,required=OPS[NAME][1],properties={
  **{k:f[k]for k in ('table','page','limit')},
  'geo':dict(type='string',minLength=1,maxLength=128,description='Exact geo code in industry_dimensions. CN and p44, for example, are separate scopes.'),
  'series':{**g['series'],'pattern':'^[a-f0-9]{16}$'},'period':g['period'],'edition':{**g['edition'],'description':EDITION}})
def openapi():
 doc=prev.openapi()
 doc['info']['version']='1.13.0'
 doc['info']['description']+=' Review reported changes and source discrepancies at /api/v1/industry_reviews?table=nea_hours&geo=p44&period=2015. Local research tables require research access. When change_withheld is true, do not calculate changes. For cnnic_content_mix, select edition=overview (PDF p.15) or edition=detail (p.46) for two passages in one report.'
 for n in ('industry_series','industry_observations'):
  for param in doc['paths']['/api/v1/'+n]['get']['parameters']:
   if param['name']=='edition':param['schema']['description']=EDITION
 fields=schema(NAME)
 pars=[dict(name=k,required=k in fields['required'],schema=p,**{'in':'query'})for k,p in fields['properties'].items()]
 res={**doc['paths']['/api/v1/industry_observations']['get']['responses']}
 res['200']=dict(description='Only observations with review notes for the given geo code, period and edition. A cross-edition spread cites both versions without changing the selected values.',
  content={'application/json':dict(schema={'type':'object','required':['version','table','geo','total','rows'],'properties':{
  'version':{'type':'string'},'table':{'type':'object'},'geo':{'type':'string'},'total':{'type':'integer'},
  'rows':{'type':'array','items':{'type':'object','required':['series','period','codes','reviews','source','value'],
   'properties':{'series':{'type':'string'},'period':{'type':'string'},'value':{'type':'number'},'codes':{'type':'object'},'source':{'type':'object'},'reviews':{'type':'array','items':{'type':'object'}}}}}}})})
 doc['paths']['/api/v1/'+NAME]={'get':dict(operationId=NAME,summary=OPS[NAME][0],parameters=pars,responses=res)}
 return reports_api.document(doc)

def matches(rule,codes,period,source):
 return (rule['period']==period and rule.get('source') in (None,source)
  and all(codes.get(k)in(v if isinstance(v,list)else[v])for k,v in rule['match'].items()))

def details(m,record,ed):
 """One result for each affected observation, even when several rules apply."""
 series,codes=record[:2];keys=dict(zip(m['axes'],codes))
 md=m['metadata'];docs=m['docs']
 checks={q[1]:q for q in md.get('checks',[])if q[0]==series}
 editions={q[1]:q for q in m.get('editionAlerts',[])if q[0]==series}
 rows={m['periods'][p[0]]:p for p in part.context(m,record,ed)if p[1]!=None}
 for t,p in rows.items():
  reviews=[{k:v for k,v in q.items()if k not in ('match','period')}for q in md.get('reviews',[])if matches(q,keys,t,p[3])]
  if t in checks:
   _,_,orig,calc,unit,other,kind=checks[t]
   reviews.append(dict(issue='direction'if orig*calc<0 else'check_change',reason=p[5],holdChange=True,reported=orig,computed=calc,unit=unit,
    reported_series=other,method=kind,unit_label=m['vocab']['unit'][unit]))
  if t in editions:
   _,_,pct,reverse,a,b=editions[t]
   pair=[]
   for e in (a,b):
    ep=next(q for q in record[3][e]if q[0]==p[0])
    pair.append(dict(edition=e,value=ep[1],url=docs[ep[3]]['url'],locator=ep[4]if len(ep)>4 else''))
   reviews.append(dict(issue='edition_spread',spread_pct=pct,direction_change=reverse,editions=pair,holdChange=True))
  if not reviews:continue
  previous=str(int(t[:4])-1)+t[4:]
  raw_change=keys.get('measure')in md.get('noChangeMeasures',[])
  out=dict(series=series,period=t,codes=keys,value=p[1],source=docs[p[3]],locator=p[4]if len(p)>4 else'',reviews=reviews,
     change_withheld=raw_change or previous in editions or any(a.get('holdChange')for a in reviews),shares_withheld=any(a.get('holdShares')for a in reviews))
  if not raw_change and previous in rows and any(v['issue']in('direction','check_change','different_base','reported_growth') for v in reviews):
   old=rows[previous]
   if m['id']!='caict_cloud'or p[3]==old[3]:
    out['prior']=dict(period=previous,value=old[1],source=docs[old[3]],locator=old[4]if len(old)>4 else'')
  yield out

def query(d,op,args):
 if not isinstance(op,str)or not isinstance(args,dict)or any(type(k)!=str or type(v)!=str for k,v in args.items()):raise Error(400,'参数类型有误')
 tables=d.get('professional',{}).get('tables',{});public=d.get('_public',False)
 if op==reports_api.NAME:return reports_api.query(d,args,Error,part.paginate)
 if op==NAME:
  rule=schema(op);props=rule['properties']
  if (set(args)-set(props)or set(rule['required'])-set(args)or
      any(not x.strip() or len(x)>props[k]['maxLength'] or 'pattern'in props[k]and not re.fullmatch(props[k]['pattern'],x) for k,x in args.items())):
   raise Error(400,'参数缺失或格式错误')
  m=tables.get(args['table'])
  if not m:raise Error(404,'指标表不存在')
  if not allow(m,public):raise Error(403,'此来源仅允许查阅出处')
  geo=args['geo'];ed=args.get('edition','latest')
  if geo not in m['vocab']['geo']:raise Error(400,'地区代码不属于该表')
  if ed!='latest'and ed not in m['metadata'].get('publishedEditions',{}):raise Error(400,'没有该版资料')
  if 'period'in args and args['period']not in m['periods']:raise Error(400,'统计期不在该表时间轴内')
  i=m['axes'].index('geo');rows=[];found=False
  for r in part.load(d,m):
   if r[1][i]!=geo or 'series'in args and r[0]!=args['series']:continue
   if ed!='latest'and not part.context(m,r,ed):continue
   found=True
   for obs in details(m,r,ed):
    if args.get('period',obs['period'])==obs['period']:rows.append(obs)
  if 'series'in args and not found:raise Error(404,'该地区或版本下无此序列')
  rows.sort(key=lambda a:(a['period'],a['series']),reverse=True)
  return dict(version=d['version'],query=args,table=card(m,public),geo=geo,edition=ed,**part.paginate(rows,args))
 out=prev.query(d,op,args)
 if op=='revisions'and'yearbook_alerts'in out:
  data=out['yearbook_alerts']
  out['report_alerts']=[a for a in data if not a['table'].startswith('nbs_')]
  out['yearbook_alerts']=[a for a in data if a['table'].startswith('nbs_')]
 if op=='industry_observations':
  m=tables[args['table']];ed=out['edition'];md=m['metadata']
  if md.get('checks')or md.get('reviews')or m.get('editionAlerts')or md.get('noChangeMeasures'):
   rec=next(r for r in part.load(d,m)if r[0]==out['series'])
   found={a['period']:a for a in details(m,rec,ed)}
   spreads={v[1]for v in m.get('editionAlerts',[])if v[0]==rec[0]}
   for point in out['rows']:
    q=found.get(point['period'])
    if q:
     for k in ('reviews','prior','change_withheld','shares_withheld'):
      if k in q:point[k]=q[k]
    t=point['period'];prior=str(int(t[:4])-1)+t[4:]
    if t in spreads or prior in spreads:
     point['change_withheld']=True
     point['affected_editions_at']=[k for k in (prior,t)if k in spreads]
    if out['codes'].get('measure')in md.get('noChangeMeasures',[]):point['change_withheld']=True
 return out
