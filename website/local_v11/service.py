"""Read-only FIGARO transactions. Identical validation and outputs on HTTP and MCP."""
import sys,runpy,importlib.util,functools,json,hashlib,gzip,base64,struct,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('atlas10',ROOT.parent/'local_v10/service.py')
prev=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prev)
Error,part_id,trade_part=prev.Error,prev.part_id,prev.trade_part
OPS={**prev.OPS,
 'io_dimensions':('跨国投入产出行业、地区、价格、来源和权限。FIGARO codes, sources, price basis and rights.',[],[]),
 'io_transactions':('产业上下游直接金额，含境内和跨境。FIGARO direct flows, by industry and use. Non-commercial use with attribution.', ['country','industry'],['side','partner','counter','scope','year','view'])}
def schema(op):
 if op not in ('io_dimensions','io_transactions'):return prev.schema(op)
 if op=='io_dimensions':return dict(type='object',additionalProperties=False,properties={})
 dim=json.loads((ROOT/'io_dictionary.json').read_bytes())
 geo=[x['iso']for x in dim['countries'].values()]
 def choice(values,msg):return dict(type='string',enum=list(values),description=msg)
 return dict(type='object',additionalProperties=False,required=['country','industry'],properties={
  'country':choice(geo,'Economy of the selected industry, ISO3 or ROW residual.'),
  'industry':choice(dim['industries'],'Local activity. C29 = motor vehicles and trailers.'),
  'side':choice(['in','out'],'in: inputs purchased by local industry (default). out: sales of local industry.'),
  'partner':choice(['ALL',*geo],'Other end, including the same economy. ALL by default.'),
  'counter':choice(['ALL',*dim['users']],'Industry at the other end, or a final use for sales only. Default ALL.'),
  'scope':choice(['all','intermediate','final'],'Scope of outgoing sales and denominator. Incoming flows are intermediate inputs and use all by default.'),
  'year':choice(dim['years'],'Annual. Omit for whole time series. Required for partner and activity tables.'),
  'view':choice(['timeline','partners','activities'],'Default timeline. Cross sections replace partner or counter with each code in turn.')})
def openapi():
 out=prev.openapi()
 out['info']['version']='1.6.0'
 out['info']['description']+=' FIGARO international input-output tables for non-commercial use with attribution. /api/v1/io_transactions?country=DEU&industry=C29&partner=CHN&counter=C26&year=2024'
 for op in ('io_dimensions','io_transactions'):
  label,required,_=OPS[op]
  params=[dict(name=k,required=k in required,schema=p,**{'in':'query'})for k,p in schema(op)['properties'].items()]
  out['paths']['/api/v1/'+op]={'get':dict(operationId=op,summary=label,parameters=params,responses={**out['paths']['/api/v1/series']['get']['responses'],'503':dict(description='Source absent or integrity check failed')})}
 return out
def sha(raw):return hashlib.sha256(raw).hexdigest()
@functools.lru_cache(maxsize=2)
def unpack(path,stamp,name,bytes_,sha256,content_hash):
 try:
  b=Path(path).read_bytes()
  p=('ioRegister("'+name+'","').encode()
  if len(b)!=bytes_ or sha(b)!=sha256 or not b.startswith(p) or not b.endswith(b'")'):raise ValueError()
  z=gzip.decompress(base64.b64decode(b[len(p):-2],validate=True))
  if len(z)!=15*50*64*69*8 or sha(z)!=content_hash:raise ValueError()
  return z
 except (OSError,EOFError,ValueError):raise Error(503,'投入产出文件校验失败，金额已暂停展示')
def io_part(d,key):
 if not re.fullmatch(r'(in|out)-([A-Z]{2}|WRL_REST)',key):raise Error(400,'地区或方向无效')
 m=d['io']['parts'].get(key)
 if not m or m['count']!=3312000:raise Error(503,'该分区暂不可用')
 path=Path(d.get('_folder',ROOT/'site'))/('io-'+key+'.js')
 try:st=path.stat()
 except OSError:raise Error(503,'该分区尚未就绪')
 return unpack(str(path),(st.st_size,st.st_mtime_ns,st.st_ctime_ns),key,m['bytes'],m['sha256'],m['contentHash'])
def query(d,op,args):
 if not isinstance(op,str) or not isinstance(args,dict) or any(not isinstance(k,str) or not isinstance(v,str)for k,v in args.items()):raise Error(400,'参数类型有误')
 if op not in ('io_dimensions','io_transactions'):return prev.query(d,op,args)
 allowed=schema(op)['properties']
 if any(k not in allowed or v not in allowed[k]['enum'] for k,v in args.items())or not set(OPS[op][1])<=set(args):raise Error(400,'参数不在投入产出代码表内')
 m=d.get('io')
 if not m or m.get('policy')!='noncommercial' or d.get('_public'):raise Error(403,'此数据只在非商业研究版提供')
 header={k:m[k]for k in ('unit','precision','price','source','metadata','terms','attribution','rights','policy')}
 header.update(version=d['version'],query=args)
 places=m['places']
 iso=[m['countries'][c]['iso']for c in places]
 if op=='io_dimensions':
  return dict(**header,years=m['years'],areas={m['countries'][c]['iso']:dict(m['countries'][c],original=c)for c in places},activities=m['activities'],industries=m['industries'],uses=m['users'],files=m['sources'],bulk=m['export'],unitNote='Page and API: current basic price EUR million. Bulk download: EUR thousand with original Eurostat area codes.')
 side=args.get('side','in')
 sell=side=='out'
 partner=args.get('partner','ALL')
 counter=args.get('counter','ALL')
 scope=args.get('scope','all')
 view=args.get('view','timeline')
 yr=args.get('year')
 local=iso.index(args['country']);activity=m['industries'].index(args['industry'])
 if not sell and scope=='final':raise Error(400,'购入端只适用于行业中间投入')
 if view!='timeline'and not yr:raise Error(400,'横截面需要指定年份')
 ids=range(64)if not sell or scope=='intermediate'else range(64,69)if scope=='final'else range(69)
 if counter!='ALL'and m['users'].index(counter)not in ids:raise Error(400,'交易另一端的用途与方向不一致')
 den=0 if not sell else {'all':5,'intermediate':2,'final':3}[scope]
 block=io_part(d,side+'-'+places[local])
 amounts=m['summary'][local][activity]
 def row(t,p,u):
  v=0
  for pi in range(50)if p=='ALL'else [iso.index(p)]:
   offset=(t*50+pi)*64*69
   for ui in ids if u=='ALL'else [m['users'].index(u)]:
    pos=offset+(activity*69+ui if sell else ui*69+activity)
    v+=struct.unpack_from('<q',block,pos*8)[0]
  a=amounts[t][den]
  return dict(year=m['years'][t],origin=args['country']if sell else p,supplier=args['industry']if sell else u,destination=p if sell else args['country'],demand=u if sell else args['industry'],value=v/1000,denominator=a/1000,share_pct=round(v*100/a,8)if a>0 else None)
 ix=[m['years'].index(yr)]if yr else list(range(15))
 if view=='timeline':rows=[row(t,partner,counter)for t in ix]
 elif view=='partners':rows=[row(ix[0],p,counter)for p in iso]
 else:rows=[row(ix[0],partner,m['users'][i])for i in ids]
 if view!='timeline':rows.sort(key=lambda r:-r['value'])
 accounts={m['years'][t]:dict(zip(m['summaryFields'],[v/1000 for v in amounts[t]]))for t in ix}
 return dict(**header,side=side,scope=scope if sell else 'intermediate',view=view,denominator=m['summaryFields'][den],rows=rows,accounts=accounts,files=[q for q in m['sources']if not yr or yr in q['years']],interpretation='Direct uses at current basic prices. Account totals cover all partners. Share divides by total local purchases, output or sales in scope across all partners and activities. Non-positive denominator gives null. Negative values, domestic flows and rest of world retained. Official estimates, not invoices. Gross operating surplus with mixed income is not company profit.')
