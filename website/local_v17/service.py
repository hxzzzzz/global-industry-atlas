"""The annual national coverage resource shares one contract with the app, HTTP and stdio MCP."""
import importlib.util,sys,math,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent
V14=ROOT.parent/'local_v14'
sys.path.insert(1,str(V14))
spec=importlib.util.spec_from_file_location('atlas14service',V14/'service.py')
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
PRE,Error,part_id,trade_part,io_part,account_part=[getattr(base,k)for k in ('PRE','Error','part_id','trade_part','io_part','account_part')]
NAME='industry_coverage'
OPS={**base.OPS,NAME:('逐年全国行业覆盖与细分依据，排除上级、地区和企业样本。Annual national industry coverage, excluding parent sectors, regional observations and firm samples.',['year'],['country','industry'])}
def schema(op):
 if op!=NAME:return base.schema(op)
 def key(pattern,label):
  return dict(type='string',pattern=pattern,description=label)
 return dict(type='object',required=['year'],additionalProperties=False,properties={
  'year':key('^[0-9]{4}$','One observation year. No automatic switch to another year.'),
  'country':key('^[A-Z]{3}$','One of the 15 focus economies. Omit for all 15.'),
  'industry':key('^(0[1-9]|[12][0-9]|3[0-3])$','Two-digit field 01–33. Omit for all 33.')})
def openapi():
 doc=base.openapi()
 doc['info']['version']='1.11.0'
 doc['info']['description']+=' Annual field coverage: /api/v1/industry_coverage?country=CHN&industry=29&year=2024. Series counts refer to availability, never amounts. Some fields overlap. Access depends on the profile.'
 pars=[dict(name=k,required=k=='year',schema=p,**{'in':'query'})for k,p in schema(NAME)['properties'].items()]
 responses={**doc['paths']['/api/v1/series']['get']['responses'],'503':dict(description='Index unavailable')}
 responses['200']=dict(description='Observed national series for each cell, including empty cells. Examples identify a contributing source, not its full history.',
  content={'application/json':dict(schema={'type':'object','required':['year','scope','rows','version'],'properties':{
   'year':{'type':'string'},'version':{'type':'string'},'scope':{'type':'string'},'rows':{'type':'array','items':{'type':'object',
    'required':['country','industry','status','counts','examples'],
    'properties':{'country':{'type':'string'},'industry':{'type':'string'},'status':{'type':'string','enum':['detail','related','empty','reference','parent','other']},
    'counts':{'type':'object','additionalProperties':{'type':'integer','minimum':0}},'examples':{'type':'array','items':{'type':'object'}}}}}}})})
 doc['paths']['/api/v1/'+NAME]={'get':dict(operationId=NAME,summary=OPS[NAME][0],parameters=pars,responses=responses)}
 return doc

def example(d,book,n,view,c,z,year,public):
 k=book['keys'][n];channel=book['channels'][n]
 fail=Error(503,'年度索引与站点不一致')
 if channel=='table':
  m=d['professional']['tables'].get(k)
  if not m or m['industry']!=z or m['rights']=='link'or (public and m['rights']!='open'):raise fail
  name=m['title'][0];inst=m['provider'];url=m['landing'];role='table'
 else:
  b=d['branches'].get(k)
  if not b or k not in d['paths'][z] or k==d['coverage'][z][c]['parent']:raise fail
  valid=False
  for mid in b['metrics']:
   m=d['meta'][mid]
   if public and m['policy']!='open':continue
   if d['grain']['branches'].get(k) or d['grain']['metrics'].get(mid):continue
   if any(t[:4]==year and type(a)in(int,float) and math.isfinite(a)for t,a in d['values'][mid].get(c,{}).items()):
    valid=True;break
  if not valid:raise fail
  t=max(t for t,a in d['values'][mid][c].items()if t[:4]==year and type(a)in(int,float)and math.isfinite(a))
  name=d['layers']['zh'].get(k,b['name']);inst=m['provider'];role='branch'
  links=m.get('byYear',{})
  url=links.get(t)or links.get(year)or m['url']
  if b['src']=='arts':
   entry=d['arts']['tables'][mid][t]
   doc=d['arts']['receipts'][entry[1]]
   url=doc['url'];inst=doc['provider']
   name=' · '.join([d['arts']['index'][b['table']]['title'][0],b['name'],b['metrics'][mid]])
 ex=dict(view=view,resource=role,key=k,label=name,institution=inst,url=url)
 if k.startswith('chip_'):ex.update(reporter=k.split('_')[1],partner=c)
 if k.startswith('adopt_'):ex.update(basis='enterprise_adoption')
 return ex

def query(d,op,args):
 if op!=NAME:return base.query(d,op,args)
 form=schema(NAME)
 if type(args)!=dict or set(args)-set(form['properties']) or 'year'not in args:raise Error(400,'仅允许 year、country、industry 参数，必须指定年份')
 if any(not isinstance(v,str)or not re.fullmatch(form['properties'][k]['pattern'],v)for k,v in args.items()):raise Error(400,'参数格式不正确')
 book=d.get('fieldIndex')
 if not book:raise Error(503,'年度索引不可用')
 public=bool(d.get('_public'))
 grid=book['open'if public else 'cells'];year=args['year']
 if year not in book['periods']:raise Error(400,'年份超出已核验的日历范围')
 cs=[args['country']]if 'country'in args else list(d['countries'])
 zs=[args['industry']]if 'industry'in args else sorted(d['directory'])
 if any(c not in grid for c in cs)or any(z not in d['directory']for z in zs):raise Error(404,'经济体或行业不在本矩阵内')
 out=[]
 for c in cs:
  for z in zs:
   row=grid[c][z].get(year,[0]*8+[-1]*5)
   status='detail' if sum(row[:4])else 'related'if row[4]else 'reference'if row[5]else 'parent'if row[6]else 'other'if row[7]else 'empty'
   item=dict(country=c,industry=z,label=d['directory'][z][0],status=status,counts=dict(zip(book['examples'],row[:5])),
             total=sum(row[:5]),detail=sum(row[:4]),examples=[])
   if len(cs)*len(zs)<=33:
    for i,v in enumerate(book['examples']):
     n=row[8+i]
     if n>=0:item['examples'].append(example(d,book,n,v,c,z,year,public))
   else:item['examples_available']=bool(item['total'])
   out.append(item)
 return dict(version=d['version'],presentation=d['presentation'],year=year,scope='national',access='open'if public else'local',
   notes='Counts of reported series. Related and aggregate series are excluded from detail. Request one country or one industry to include examples. No rows are summed across overlapping fields.',
   rows=out)

# Required by the unchanged professional partition round-trip suite.
import json,hashlib
allow,card,checked,unpack,proper_period=[getattr(base,n)for n in ('allow','card','checked','unpack','proper_period')]
