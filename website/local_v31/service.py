"""D12 national evidence extension for local v28. No external network."""
from pathlib import Path
import sys,importlib.util,re
ROOT=Path(__file__).resolve().parent
V20=ROOT.parent/'local_v20'
sys.path.insert(1,str(V20))
spec=importlib.util.spec_from_file_location('atlas20service',V20/'service.py')
core20=importlib.util.module_from_spec(spec);spec.loader.exec_module(core20)
globals().update({k:v for k,v in vars(core20).items()if not k.startswith('_')and k not in ('ROOT','openapi','query','schema','spec','OPS')})
from annual import choose,lv,VIEWS
from rules import resolve
DEPTH='industry_depth'
OPS={**core20.OPS,DEPTH:('行业深度候选与原始观测。Industry depth by reporting year. National scope only. A maximum describes one item, not the sector.',['year'],['country','industry','view','branch','access','sample','page','limit'])}
def schema(op):
 if op!=DEPTH:
  obj=core20.schema(op)
  if op=='report_links':obj['properties']['edition']['pattern']='^(latest|overview|detail|a10s|a10sw|wdi|wipi|[0-9]{4}(-[0-9]{2})?)$'
  return obj
 patterns=dict(year='^[0-9]{4}$',country='^[A-Z]{3}$',industry='^(0[1-9]|[12][0-9]|3[0-3])$',view='^(all|production|market|company|trade)$',branch='^[a-zA-Z0-9_.-]{1,140}$',access='^(open|local)$',sample='^(all|only_fpd|exclude_fpd)$',page='^[1-9][0-9]{0,5}$',limit='^([1-9]|[1-9][0-9]|100)$')
 return dict(type='object',required=['year'],additionalProperties=False,properties={k:dict(type='string',pattern=p)for k,p in patterns.items()})
def openapi():
 doc=core20.openapi();doc['info']['version']='1.23.0'
 doc['paths']['/api/v1/report_links']['get']['description']='Selected INEGI branches include figures for the exact year and geography. Region 09014 is Benito Juárez. A manufacturing benchmark is returned separately with no default.'
 doc['paths']['/api/v1/census']['get']['description']='Six-digit activities with no measure filter include a revenue_mix per reference year. Check status before use. Never substitute a different area, year or parent.'
 for op in ['report_links','industry_observations','industry_series','industry_reviews']:
  for p in doc['paths']['/api/v1/'+op]['get']['parameters']:
   if p['name']=='edition':
    p['schema']=schema(op)['properties']['edition']
    p['description']='India HCES state table only: latest and a10s select A10S. Use a10sw to select the imputation table over the full series. IP applications: wdi is the default and wipi provides the 2024 office table. Other tables retain their own edition labels.'
 doc['info']['description']+=' National business depth uses candidate classifications. Choose a country and industry to inspect paged evidence from that year. A peak is separately dated and does not fill a missing observation.'
 doc['paths']['/api/v1/'+DEPTH]={'get':dict(operationId=DEPTH,summary=OPS[DEPTH][0],parameters=[dict(name=k,required=k=='year',schema=v,**{'in':'query'})for k,v in schema(DEPTH)['properties'].items()],responses={str(k):dict(description=v)for k,v in [(200,'Annual cells and selected evidence'),(400,'Invalid filter'),(403,'Unavailable profile'),(404,'Unknown scope'),(503,'Evidence unavailable')]})}
 return doc
def query(d,op,args):
 if op!=DEPTH:
  if '_folder'not in d:d={**d,'_folder':ROOT/'site'}
  mx=op=='report_links' and isinstance(args,dict)and args.get('country')=='MEX'and 'mxReports'in d
  reg=args.get('region','')if mx else ''
  if mx and reg=='09014' and args.get('industry')=='29':
   book=d['reportBook'];items=book['items'];k='ia23_restaurants';a=items[k]
   area=dict(a,region=reg,level='regional',scope=['墨西哥城 Benito Juárez 区 · 2018 年九类餐饮成本收益率','Benito Juárez, Mexico City · 2018 cost mark-up across nine activities'],url=a['url'].split('#')[0]+'#page=38')
   d=dict(d,reportBook=dict(book,items={**items,k:area}))
  if op=='report_links'and isinstance(args,dict)and args.get('country')=='CHN'and args.get('table','').startswith('bj_')and not d.get('_public'):
   reg=args.get('region','');key=args['table'];book=d['reportBook']
   items={}
   for ident,a in book['items'].items():
    if not ident.startswith('ia29_bj'):items[ident]=a;continue
    if not (reg in a['regionCodes']if key=='bj_districts'else reg=='CN01'):continue
    items[ident]=dict(a,region=reg,readings={key:a['readings'][key]})
   d=dict(d,reportBook=dict(book,items=items))
  india=op=='report_links'and isinstance(args,dict)and args.get('country')=='IND'and args.get('table')=='hces_in_meals_a10s'
  if india and args.get('region') and not d.get('_public'):
   zone=args['region']
   if zone not in d['professional']['tables']['hces_in_meals_a10s']['areas']or zone=='IN':raise Error(404,'无相应地区')
   book=d['reportBook']
   items={k:(dict(a,region=zone,level='regional')if zone in a.get('regionCodes',[])else a)for k,a in book['items'].items()}
   d=dict(d,reportBook=dict(book,items=items))
  if op=='report_links' and args.get('table','').startswith('tapera_flpp_') and not d.get('_public'):
   zone=args.get('region','');regional=args['table']=='tapera_flpp_province'
   if regional!=bool(zone) or zone and zone not in d['professional']['tables']['tapera_flpp_province']['areas']:
    raise Error(404,'须匹配项目分表与省份')
   if zone:
    book=d['reportBook'];k='ia27_tapera';item=book['items'][k]
    a=item['readings'][args['table']]
    subset=dict(a,rows=[x for x in a['rows']if x[0][0]==zone])
    area=dict(item,region=zone,level='regional',readings={args['table']:subset})
    d=dict(d,reportBook=dict(book,items={**book['items'],k:area}))
  office=op=='report_links'and isinstance(args,dict)and args.get('table')in ('ip_applications','ip_activity','ip_processing')
  if office and args.get('country')in d['countries']:
   k=args['table'];book=d['reportBook'];a=book['items']['ia26_wipi']
   geo=d['macro']['areas'][args['country']]['iso2']
   ref=a['readings'][k];ref=dict(ref,rows=[r for r in ref['rows']if r[0][0]==geo])
   doc=dict(a,readings={k:ref})
   d=dict(d,reportBook=dict(book,items={**book['items'],'ia26_wipi':doc}))
  explicit=(india and args.get('edition')in ('a10s','a10sw'))or(office and args['table']=='ip_applications'and args.get('edition')in ('wdi','wipi'))
  answer=core20.query(d,op,dict(args,edition='latest')if explicit else args)
  if explicit:answer['query']=args
  if op=='industry_observations' and args.get('table')=='ipar_wellness':
   for r in answer['rows']:
    r.pop('year_change_pct',None)
    r['change_withheld']=True
    r['population']='I-PAR tourism project register'
    r['classification_note']='KBLI 2020 and 2025 codes are separate. Do not combine projects and distinct NIBs.'
  if op=='industry_observations'and args['table'].startswith(('eto_','cbr_','tapera_')):
   table=args['table'];m=d['professional']['tables'][table]
   raw={m['periods'][p[0]]:p for row in part.load(d,m)if row[0]==args['series']for p in row[2]}
   for x in answer['rows']:
    t=x['period'];prior=raw.get(str(int(t)-1))
    x['change_withheld']=bool(x['value'] is None or table.startswith('cbr_')or table.startswith('eto_')and table!='eto_disclosed_investment'or x['flag']or not prior or prior[2]or prior[1]<=0)
    if not x['change_withheld']:x['year_change_pct']=round((x['value']/prior[1]-1)*100,6)
    x['coverage']=m['scope']
  if op=='industry_observations'and args['table'].startswith(('mct_operators','bj_')):
   table=args['table']
   for x in answer['rows']:
    x['change_withheld']=True;x.pop('year_change_pct',None)
    x['coverage']=d['professional']['tables'][table]['scope']
    if x.get('value')is not None:
     x['calculation']=d['cultureCoordinates'][args['series']+'-'+x['period']]
     x['origin']=x['calculation']['origin']
  if op=='industry_observations'and args['table'].startswith(('ember_generation_','us_aies_')):
   from supply import compare
   table=args['table']
   for x in answer['rows']:
    x['coverage']=d['professional']['tables'][table]['scope']
    if table.startswith('us_aies_'):
     x['change_withheld']=True
     x.pop('year_change_pct',None)
    else:
     match=compare(args['series'],x['period'][:4])
     if match and x['value'] is not None:x['frequency_comparison']=match
  if mx and args.get('branch','').startswith('mxc_') and reg!='00':
   code=args['branch'][4:];geo=reg or '00'
   values=d['mxReports']['rows'].get('-'.join((code,geo,args['year'])),[])
   for row in answer['rows']:
    if row['group']=='current'and values and values[0]['id']==row['id']:
     row['figures']=values
     if args['year']=='2013'and not reg:
      cmp=d['mxReports']['comparison']
      answer['reference_comparison']=dict(cmp,sources=[dict(id='ia23_'+key,page=p,domestic=float(dom),imported=float(imp),url=d['reportBook']['items']['ia23_'+key]['url'].split('#')[0]+'#page='+str(p))for key,p,dom,imp in cmp['sources']])
  if op=='revisions'and 'professional'in d:
   # Assign each alert to the office of its own series. A table may contain several countries.
   target=args.get('country')
   key='ip_applications'
   m=d['professional']['tables'].get(key)
   if m and m['rights']=='open':
    report=[a for a in answer.get('report_alerts',[])if a['table']!=key]
    if not target or target in m['coverage']:
     offices={d['macro']['areas'][c]['iso2']:c for c in m['coverage']}
     geo=m['axes'].index('geo')
     owners={r[0]:offices[r[1][geo]]for r in part.load(d,m)}
     for sid,year,gap,change,first,last in m['editionAlerts']:
      if args.get('year',year)!=year or target and owners[sid]!=target:continue
      report.append(dict(table=key,series=sid,country=owners[sid],period=year,spread_pct=gap,direction_change=change,editions=[first,last]))
    if report or 'report_alerts'in answer:answer['report_alerts']=report
  if op=='profiles':
   answer['profit_definition']={'profitable':'net profit >= 0','source':'https://ised-isde.canada.ca/site/ised/en/financial-performance-data-frequently-asked-questions'}
  if op=='census':
   from mx22 import augment
   return augment(answer)
  return answer
 patterns=schema(DEPTH)['properties']
 if not isinstance(args,dict)or 'year'not in args or any(k not in patterns or not isinstance(v,str)or not re.fullmatch(patterns[k]['pattern'],v)for k,v in args.items()):raise Error(400,'年期或条件有误')
 if 'business'not in d:raise Error(503,'本版深度证据未就绪')
 if d.get('_public')and args.get('access')=='local':raise Error(403,'无权读取本机研究数据')
 public=d.get('_public')or args.get('access')=='open'
 area=args.get('country');industry=args.get('industry');view=args.get('view','all');y=args['year'];b=args.get('branch')
 if (area and area not in d['countries'])or (industry and industry not in d['directory'])or y not in d['fieldIndex']['periods']:raise Error(404,'超出研究范围')
 if not (area and industry)and set(args)&{'branch','page','limit'}:raise Error(400,'请指定经济体和行业')
 sample=args.get('sample','all')
 cells=[];evidence=[]
 for c in [area]if area else d['countries']:
  for z in [industry]if industry else sorted(d['directory']):
   hist=d['business']['rows'].get(c,{}).get(z,{})
   def matches(r):return (sample=='all'or (sample=='only_fpd')==r[1].startswith('fpd_'))and (not public or r[2]=='open')and(view=='all'or r[0]==view)and(not b or r[1]==b)
   rs=choose([r for r in hist.get(y,[])if matches(r)])
   peak,when=max(((q[3],t)for t,rr in hist.items()for q in rr if matches(q)),default=(0,None))
   if b and not peak:raise Error(404,'没有相符的业务')
   views={v:lv([r for r in rs if r[0]==v])or None for v in VIEWS}
   cells.append(dict(country=c,industry=z,year=y,level=lv(rs)or None,peak=peak or None,peak_year=when,views=views,branches=len(rs),trade_only=view=='all'and {r[0]for r in rs if r[3]>=3}=={'trade'}))
   if area and industry:evidence=rs
 limit=int(args.get('limit',25));start=(int(args.get('page',1))-1)*limit
 return dict(version=d['version'],access='open'if public else 'local',review='rule_candidate',scope='national',sample=sample,query=args,rows=cells,total=len(evidence),evidence=[resolve(d,r)for r in evidence[start:start+limit]])
assert len(OPS)==37
