"""One read-only contract for local HTTP and stdio MCP. Trade uses direct TiVA sector × partner cells."""
import sys,importlib.util,base64,gzip,hashlib,json,re,struct,functools
from pathlib import Path
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('atlas8',ROOT.parent/'local_v8/service.py')
prev=importlib.util.module_from_spec(spec);spec.loader.exec_module(prev)
Error,part_id=prev.Error,prev.part_id
OPS={**prev.OPS,
 'trade_dimensions':('TiVA 2026。报告经济体、伙伴、用途及行业代码。Codes, periods, units and sources for international trade.',[],[]),
 'trade_flows':('TiVA 双边行业贸易。Gross trade by sector, trading partner and end use. Shares use same-year amounts.', ['country','industry'],['partner','flow','use','year','view'])}
def schema(op):
 if op not in ('trade_flows','trade_dimensions'):return prev.schema(op)
 if op=='trade_dimensions':return dict(type='object',additionalProperties=False,properties={})
 def choice(values,description):return dict(type='string',enum=list(values),description=description)
 d=json.loads((ROOT/'trade_dictionary.json').read_text())
 return dict(type='object',required=['country','industry'],additionalProperties=False,properties={
  'country':choice('CHN USA JPN DEU IND GBR FRA KOR ITA CAN BRA RUS AUS IDN MEX'.split(),'Reporting economy'),
  'industry':choice(d['activities'],'Activity, e.g. C26 for electronic and optical products. _T is all industries.'),
  'partner':choice(d['partners'],'Counterpart. Default W for world. Do not add regional aggregates to their members.'),
  'flow':choice(['EXGR','IMGR'],'Exports or imports. Default EXGR.'),
  'use':choice(['all','intermediate','final'],'Default all. This changes the denominator too.'),
  'year':choice([str(y)for y in range(1995,2025)],'Omit for all years on timeline. Required for cross sections.'),
  'view':choice(['timeline','partners','industries'],'Default timeline. Partners ranks named economies. Industries shows individual activities only.')})
def openapi():
 x=prev.openapi();x['info']['version']='1.4.0'
 x['info']['description']+=' Industry × trading partner amounts are sourced directly from OECD TiVA. For example, /api/v1/trade_flows?country=CHN&industry=C26&partner=USA&year=2024'
 for op in ('trade_dimensions','trade_flows'):
  label,required,_=OPS[op]
  params=[dict(name=k,required=k in required,schema=p,**{'in':'query'})for k,p in schema(op)['properties'].items()]
  x['paths']['/api/v1/'+op]={'get':dict(operationId=op,summary=label,parameters=params,responses={**x['paths']['/api/v1/series']['get']['responses'],'503':dict(description='Source unavailable or checksum failure')})}
 return x
def sha(raw):return hashlib.sha256(raw).hexdigest()
@functools.lru_cache(maxsize=2)
def _read(path,stat,c,sha256,data_hash,size):
 try:
  script=Path(path).read_bytes()
  if sha(script)!=sha256:raise ValueError('script')
  start=('window.atlasTrade("'+c+'","').encode()
  if not script.startswith(start) or not script.endswith(b'");'):raise ValueError('layout')
  b=gzip.decompress(base64.b64decode(script[len(start):-3],validate=True))
  if len(b)!=size or size!=79*123*30*6*8 or sha(b)!=data_hash:raise ValueError('payload')
  return b
 except (OSError,ValueError,EOFError):raise Error(503,'贸易数据分区校验未通过，数值暂停返回')
def trade_part(d,c):
 folder=Path(d.get('_folder',ROOT/'site'))
 meta=d['trade']['parts'].get(c)
 if not meta or not re.fullmatch('[A-Z]{3}',c):raise Error(503,'贸易数据分区未发布')
 path=folder/('trade-'+c+'.js')
 try:
  st=path.stat()
  if st.st_size!=meta['bytes']:raise Error(503,'贸易数据文件长度不一致')
  return _read(str(path),(st.st_size,st.st_mtime_ns,st.st_ctime_ns),c,meta['sha256'],meta['data'],meta['raw'])
 except OSError:raise Error(503,'未找到贸易数据分区')
def query(d,op,args):
 if not isinstance(op,str) or not isinstance(args,dict) or any(not isinstance(k,str) or not isinstance(v,str)for k,v in args.items()):raise Error(400,'参数类型有误')
 if op not in ('trade_flows','trade_dimensions'):return prev.query(d,op,args)
 contract=schema(op);props=contract['properties']
 if any(k not in props or v not in props[k]['enum']for k,v in args.items())or not set(OPS[op][1])<=set(args):raise Error(400,'参数超出可查询范围')
 m=d['trade'];areas=m['partners'];industries=m['activities']
 header=dict(version=d['version'],source=m['sourceLabel'],notice=m['notice'],terms=m['terms'],unit=m['unit'],query=args)
 if op=='trade_dimensions':
  return dict(**header,reporters=list(m['parts']),periods=m['periods'],activities=industries,partners=areas,measures=m['measures'],files=m['source'],bulk=m['export'])
 c=args['country'];p=args.get('partner','W');code=args['industry'];yr=args.get('year')
 direction=args.get('flow','EXGR');use=args.get('use','all');view=args.get('view','timeline')
 if c==p:raise Error(400,'请选择不同的贸易伙伴')
 if view!='timeline' and not yr:raise Error(400,'截面排序需要同一统计年')
 block=trade_part(d,c)
 d0=0 if direction=='EXGR'else 3
 sel={'all':0,'intermediate':1,'final':2}[use]+d0
 ai={k:j for j,k in enumerate(industries)};pi={k:j for j,k in enumerate(areas)}
 measure=list(m['measures'])[sel]
 def at(a,p,y,j):
  i=(((ai[a]*123+pi[p])*30+int(y)-1995)*6+j)
  return int(struct.unpack_from('<d',block,8*i)[0])
 def share(x,den):return 100*x/den if den>0 else None
 def row(a,other,t):
  v=at(a,other,t,sel);world=at(a,'W',t,sel);total=at('_T',other,t,sel)
  g=at(a,other,t,d0);it=at(a,other,t,d0+1);fi=at(a,other,t,d0+2)
  receipt=m['parts'][c]['receipts'][(int(t)-1995)//5]
  return dict(reporter=c,partner=other,partner_scope=areas[other]['level'],industry=a,industry_scope=industries[a]['level'],year=t,
   flow=direction,measure=measure,value=v/1000,world=world/1000,partner_share_pct=share(v,world),all_sectors=total/1000,sector_share_pct=share(v,total),
   gross=g/1000,intermediate=it/1000,final=fi/1000,intermediate_share_pct=share(it,g),final_share_pct=share(fi,g),source_key=receipt['id'],url=receipt['url'],checked=receipt['checked'])
 if view=='timeline':rows=[row(code,p,t)for t in ([yr]if yr else m['periods'])]
 elif view=='partners':rows=sorted((row(code,q,yr)for q,x in areas.items()if x['level']=='economy'and q!=c),key=lambda x:(-x['value'],x['partner']))
 else:rows=sorted((row(a,p,yr)for a,x in industries.items()if x['level']=='industry'),key=lambda x:(-x['value'],x['industry']))
 return dict(**header,rows=rows,measure=measure,view=view,method='Current USD million. Partner share uses world trade in the same industry, year, direction and use. Industry share uses the selected partner and all sectors. Zero denominator returns null. Rankings exclude overlapping aggregates. Partner rankings exclude residual regions. Official balanced estimates describe economic flows, not contracts.')

