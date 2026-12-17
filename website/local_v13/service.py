"""Local REST and MCP use the same verified tables, metadata, scopes and publication rules."""
from pathlib import Path
import importlib.util,functools,hashlib,json,gzip,base64,re,zlib
from special import unpack,proper_period
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('atlas12',ROOT.parent/'local_v12/service.py')
prev=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prev)
Error,part_id,trade_part,io_part,account_part=prev.Error,prev.part_id,prev.trade_part,prev.io_part,prev.account_part
NEW={
 'industry_catalog':('专业指标表、统计口径、来源与授权。Industry table catalog, definitions and terms.',[],['q','topic','industry','country','page','limit']),
 'industry_dimensions':('指标表的全部维度与单位。Codes, periods and unit dictionary for one publication table.',['table'],[]),
 'industry_series':('按地区及多维条件定位一组完整时间序列。Find stable series IDs by area or dimension codes.',['table'],['filters','q','page','limit','edition']),
 'industry_observations':('单个时间序列，保留原注、缺报与整版选择。Full period axis, flags, original releases and gaps.',['table','series'],['period','edition'])}
OPS={**prev.OPS,**NEW}
FIELDS=dict(q='Chinese or English label, table ID or code. Space-separated words must all match.',topic='Industry group such as cars, cloud, chips, housing, health or dining.',industry='Two-digit industry code, e.g. 09.',country='ISO alpha-3 in the main coverage study. This is an index of related records, not a complete domestic aggregate.',page='Page starting at 1.',limit='Rows per page, 1-100, default 25.',table='Table code, e.g. nbs_dining, us_nrs_housing or eu_road_eqs_carpda.',filters='JSON object with exact dimension codes, such as {"geo":"US","measure":"supply","freq":"M","adjustment":"SA"}.',series='Stable 16-character series ID from industry_series.',edition='latest uses the latest reported value for each period. A single yearbook edition never fills gaps from other editions.',period='Exact period on this series calendar. YYYY, YYYY-Qn, YYYY-Hn or YYYY-MM.')
def schema(op):
 if op not in NEW:return prev.schema(op)
 _,req,opt=NEW[op]
 return dict(type='object',additionalProperties=False,required=req,properties={k:dict(type='string',minLength=1,maxLength=1200 if k=='filters'else 160,description=FIELDS[k])for k in req+opt})
def openapi():
 out=prev.openapi();out['info']['version']='1.8.0'
 out['info']['description']+=' Industry details: /api/v1/industry_catalog?industry=15 → /api/v1/industry_series?table=us_nrs_housing → /api/v1/industry_observations?table=us_nrs_housing&series=8e9030c4fd3bdcc1. Citation-only material returns provenance, not observations.'
 for op,(title,req,_)in NEW.items():
  params=[dict(name=k,required=k in req,schema=p,**{'in':'query'})for k,p in schema(op)['properties'].items()]
  out['paths']['/api/v1/'+op]={'get':dict(operationId=op,summary=title,parameters=params,responses={**out['paths']['/api/v1/series']['get']['responses'],'503':dict(description='Unavailable or failed checksum')})}
 return out
def allow(m,public):return m['rights']=='open'or(not public and m['rights']=='research')
def card(m,public=False):
 basic={key:m[key]for key in ('id','industry','topic','title','provider','landing','terms','credit','view','rights','frequency')}
 basic.update(family=m['metadata'].get('family',m['id']),partition=m['metadata'].get('subtitle',None),accessible=allow(m,public))
 if basic['accessible']:
  basic.update(start=m['start'],end=m['end'],defaultId=m['defaultId'],stats=m['stats'],scope=m['scope'],checked=max(v['checked']for v in m['docs'].values()))
 return basic
@functools.lru_cache(maxsize=3)
def checked(path,key,size,raw,body,stamp):
 try:
  return unpack(Path(path),dict(id=key,bytes=size,sha256=raw,bodyHash=body))
 except (AssertionError,ValueError,zlib.error,EOFError,OSError,TypeError):raise Error(503,'数据分区未通过校验')
def load(d,m):
 path=Path(d.get('_folder',ROOT/'site'))/m['file']
 try:q=path.stat()
 except OSError:raise Error(503,'数据分区未就绪')
 if path.name!='pro-'+m['id']+'.js'or q.st_size!=m['bytes']:raise Error(503,'分区校验错误')
 return checked(str(path),m['id'],m['bytes'],m['sha256'],m['bodyHash'],(q.st_mtime_ns,q.st_ctime_ns,q.st_ino))
def unique(pairs):
 if len(dict(pairs))!=len(pairs):raise ValueError('duplicate')
 return dict(pairs)
def search(a,s):return all(k in s.casefold()for k in a.get('q','').casefold().split())
def paginate(rows,args):
 def size(n,default,maxn):
  s=args.get(n,str(default))
  if not re.fullmatch(r'[1-9]\d{0,5}',s)or int(s)>maxn:raise Error(400,'分页参数越界')
  return int(s)
 p=size('page',1,100000);limit=size('limit',25,100)
 if p>1 and (p-1)*limit>=len(rows):raise Error(400,'超出页数')
 return dict(page=p,limit=limit,total=len(rows),rows=rows[(p-1)*limit:p*limit])
def context(m,rows,edition):
 return rows[2]if edition=='latest'else rows[3].get(edition,[])
def query(d,op,args):
 if not isinstance(op,str)or not isinstance(args,dict)or any(not isinstance(k,str)or not isinstance(v,str)for k,v in args.items()):raise Error(400,'参数类型有误')
 data=d.get('professional',{});tables=data.get('tables',{});public=d.get('_public',False)
 if op not in NEW:
  out=prev.query(d,op,args)
  if op=='updates' and tables:
   out['professional']=[dict(table=m['id'],frequency=m['frequency'],last_period=m['end'],checked=max(s['checked']for s in m['docs'].values()),released=max((s.get('release')or''for s in m['docs'].values()),default='')or None)for m in tables.values()if allow(m,public)]
  if op=='revisions'and args.get('country','CHN')=='CHN':
   out['yearbook_alerts']=[dict(table=m['id'],series=i,period=y,spread_pct=g,direction_change=rev,editions=[a,b])for m in tables.values()if allow(m,public)for i,y,g,rev,a,b in m['editionAlerts']if args.get('year',y)==y]
  return out
 if not tables:raise Error(503,'当前快照没有专业指标目录')
 rule=schema(op);fields=rule['properties']
 if not set(rule['required'])<=set(args)or any(k not in fields or not v.strip()or len(v)>fields[k]['maxLength']for k,v in args.items()):raise Error(400,'参数缺失、过长或不在查询范围')
 result=dict(version=d['version'],query=args)
 if op=='industry_catalog':
  if args.get('topic')and args['topic'] not in data['topics']or args.get('industry')and args['industry']not in d['directory']or args.get('country')and args['country']not in d['countries']:raise Error(400,'无此领域或经济体')
  rows=[]
  for m in tables.values():
   if args.get('topic',m['topic'])!=m['topic']or args.get('industry',m['industry'])!=m['industry']:continue
   a=card(m,public)
   if 'country'in args and (not a['accessible'] or args['country']not in m['coverage']):continue
   if search(args,json.dumps(a,ensure_ascii=False)+(' '+m['search']if a['accessible']else'')):rows.append(a)
  return dict(**result,topics=data['topics'],access=data['access'],**paginate(rows,args))
 m=tables.get(args['table'])
 if not m:raise Error(404,'指标表不存在')
 if not allow(m,public):
  if op=='industry_dimensions':
   references=[{k:q.get(k)for k in ('key','url','caption','release','checked')}for q in m['docs'].values()]
   return dict(**result,table=card(m,public),references=references)
  raise Error(403,'此来源仅允许查阅出处')
 result.update(table=card(m,public),description=m['description'],access=data['access'][m['rights']],view=data['views'][m['view']])
 if op=='industry_dimensions':
  return dict(**result,dimensions={k:m[k] for k in ('fields','vocab','axes','flags','periods','docs','defaultId','defaultPeriod','metadata','definition','download')})
 edition=args.get('edition','latest')
 if edition!='latest' and edition not in m['metadata'].get('publishedEditions',{}):raise Error(400,'没有该版年鉴')
 result.update(edition=edition)
 records=load(d,m)
 if op=='industry_series':
  try:filters=json.loads(args.get('filters','{}'),object_pairs_hook=unique)
  except (ValueError,RecursionError):raise Error(400,'维度筛选格式有误')
  if not isinstance(filters,dict)or not all(isinstance(v,str)and k in m['axes']and v in m['vocab'][k]for k,v in filters.items()):raise Error(400,'没有此维度或代码')
  rows=[]
  for r in records:
   codes=dict(zip(m['axes'],r[1]))
   if any(codes[k]!=v for k,v in filters.items()):continue
   a={k:m['vocab'][k][v]for k,v in codes.items()}
   if args.get('q')and not search(args,r[0]+' '+' '.join(r[1])+' '+' '.join(' '.join(names)for names in a.values())):continue
   obs=context(m,r,edition)
   if edition!='latest' and not obs:continue
   years=[m['periods'][p[0]]for p in obs if p[1]!=None]
   rows.append(dict(series=r[0],codes=codes,labels=a,count=len(years),first=years[0]if years else None,last=years[-1]if years else None))
  return dict(**result,**paginate(rows,args))
 serie=args['series']
 row=next((r for r in records if r[0]==serie),None)
 if not row:raise Error(404,'没有此序列')
 codes=dict(zip(m['axes'],row[1]));labels={k:m['vocab'][k][v]for k,v in codes.items()}
 points={z[0]:z for z in context(m,row,edition)}
 if edition!='latest'and not points:raise Error(404,'该版本没有此序列')
 rows=[];refs={}
 for i,t in enumerate(m['periods']):
  if not proper_period(t,codes['freq']) or args.get('period',t)!=t:continue
  if i in points:
   _,v,flag,k,*more=points[i];refs[k]=m['docs'][k]
  else:v=None;flag=':';k=None;more=[]
  rows.append(dict(period=t,value=v,flag=flag,status=m['flags'][flag],explicit=i in points,source_key=k,locator=more[0]if more else'',note=more[1]if len(more)>1 else None))
 if not rows:raise Error(400,'期间与该序列不匹配')
 alerts=[alert[1:]for alert in m['editionAlerts']if alert[0]==serie and args.get('period',alert[1])==alert[1]]
 return dict(**result,series=serie,codes=codes,labels=labels,rows=rows,docs=refs,available_editions=list(row[3])if len(row)>3 else[],edition_alerts=alerts)
