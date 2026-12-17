"""A single read-only query contract for source editions, national accounts and trading-partner exposure."""
from pathlib import Path
import json,functools,base64,hashlib,gzip,struct,importlib.util,os,sys,re,zlib
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('atlas11',ROOT.parent/'local_v11/service.py')
prev=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prev)
Error,part_id,trade_part,io_part=prev.Error,prev.part_id,prev.trade_part,prev.io_part
NEW={
 'account_codes':('国家投入产出与贸易伙伴敞口分类、地区、许可与覆盖。Dimensions and edition coverage.', ['table'],[]),
 'national_accounts':('按发布方查询产品或行业的投入产出、分项与质量标记。National tables with original flags and accounting checks.', ['table','geo','origin','use'],['unit','edition','year','view']),
 'partner_exposure':('经第三方的贸易增加值敞口。Domestic value added from direct and indirect exports to a partner.', ['geo','partner','activity'],['year','view'])}
OPS={**prev.OPS,**NEW}
def schema(op):
 if op not in NEW:return prev.schema(op)
 def text(desc):return dict(type='string',description=desc)
 def choice(vals,desc):return dict(type='string',description=desc,enum=vals.split(' '))
 fields=dict(table=choice('product industry exposure'if op=='account_codes'else'product industry','National product or industry, or cross-border value added.'),geo=text('Eurostat code such as ES, FI, EU27_2020. See account_codes.'),origin=text('Input code, such as CPA_C10-12 or C29.'),use=text('Use code, such as CPA_C29 or C29.'),unit=choice('MIO_EUR MIO_NAC','Current million euros (default) or million national currency. The latter is only available for Eurostat.'),edition=choice('estat ine fi2023 fi2021 fi2015 fi2011 fi2007','Use one whole publication, default estat. Alternate sources retain their own scopes, flags and years.'),partner=text('Published partner for this economy. Unreported pairs are not inferred.'),activity=text('NACE code. GDP and gross export shares are only published for TOTAL.'),year=text('One published annual column. Required for cross sections.'),view=choice('timeline partners activities' if op=='partner_exposure' else 'timeline inputs uses','Timeline by default. Alternative views require a year.'))
 _,req,opt=NEW[op]
 return dict(type='object',additionalProperties=False,required=req,properties={k:fields[k]for k in req+opt})
def openapi():
 out=prev.openapi();out['info']['version']='1.7.0'
 out['info']['description']+=' National IO: /api/v1/national_accounts?table=product&geo=ES&origin=CPA_C10-12&use=CPA_C10-12&year=2020. FIGARO exposure: /api/v1/partner_exposure?geo=DE&partner=CN&activity=C29&year=2024.'
 for op,(title,req,_)in NEW.items():
  params=[dict(name=k,required=k in req,schema=p,**{'in':'query'})for k,p in schema(op)['properties'].items()]
  out['paths']['/api/v1/'+op]={'get':dict(operationId=op,summary=title,parameters=params,responses={**out['paths']['/api/v1/series']['get']['responses'],'503':dict(description='Source partition unavailable or checksum failure')})}
 return out
def index(m,axis):
 pos=0
 for key,v in zip(m['axes'],axis):
  items=list(m[key])
  if v not in items:raise Error(400,'分类代码无效')
  pos=pos*len(items)+items.index(v)
 return pos
def sha(b):return hashlib.sha256(b).hexdigest()
@functools.lru_cache(maxsize=5)
def read(path,stamp,part,expected,rawhash,n,t):
 try:
  b=Path(path).read_bytes()
  pre=('natLoad("'+part+'","').encode()
  if sha(b)!=expected or not b.startswith(pre)or not b.endswith(b'")'):raise ValueError()
  data=gzip.decompress(base64.b64decode(b[len(pre):-2],validate=True))
  if len(data)!=n*(2+t)*8 or sha(data)!=rawhash:raise ValueError()
  return data
 except (OSError,ValueError,EOFError,zlib.error):raise Error(503,'统计原表分区未通过校验')
def account_part(d,m,g):
 if not re.fullmatch('[A-Z]{2}|EU27_2020|EA21|WRL_REST',g)or g not in m['parts']:raise Error(400,'未提供此地区')
 key=m['key']+'-'+g
 fp=Path(d.get('_folder',ROOT/'site'))/('accounts-'+key+'.js')
 try:stat=fp.stat()
 except OSError:raise Error(503,'本期统计文件尚未就绪')
 desc=m['parts'][g]
 if stat.st_size!=desc['bytes']:raise Error(503,'统计文件大小有误')
 raw=read(str(fp),(stat.st_mtime_ns,stat.st_size,stat.st_ctime_ns),key,desc['sha256'],desc['contentHash'],desc['rows'],len(m['periods']))
 stride=(len(m['periods'])+2)*8
 def value(pos,t):
  lo=0;hi=desc['rows']
  while lo<hi:
   mid=(lo+hi)//2;i=mid*stride
   code=struct.unpack_from('<q',raw,i)[0]
   if code<pos:lo=mid+1
   elif code>pos:hi=mid
   else:return struct.unpack_from('<q',raw,i+16+8*t)[0],struct.unpack_from('<q',raw,i+8)[0]
  return None,None
 return value
def excel_col(j):
 z=''
 while j:
  j,r=divmod(j-1,26)
  z=chr(r+65)+z
 return z
def measure_fields(m,edition):
 if not edition:return list(m['origins']),list(m['uses'])
 return edition['activities'],edition['activities']
def check(amounts,step):
 total,dom,imp=amounts
 diff=None;ratio=None
 if None not in amounts:
  diff=total-dom-imp
  flag='mismatch'if abs(diff)>step else 'rounding'if diff else 'balanced'
 else:flag='components_unavailable'
 if total is not None and total>0 and imp is not None and flag!='mismatch':
  ratio=round(100*imp/total,8)
 return dict(status=flag,residual=None if diff is None else diff/1000,import_pct=ratio)
def national(d,m,args,out):
 g=args['geo'];a=args['origin'];u=args['use'];unit=args.get('unit','MIO_EUR')
 key=args.get('edition','estat');year=args.get('year');view=args.get('view','timeline')
 ed=None if key=='estat'else d['editions']['editions'].get(key)
 if key!='estat'and(not ed or ed['geo']!=g or ed['model']!=m['key']or unit!='MIO_EUR'):raise Error(400,'选定版次不提供该表、地区或单位')
 if g not in m['parts']:raise Error(400,'该地区没有该表')
 sources,uses=measure_fields(m,ed)
 years=ed['periods']if ed else m['periods']
 if a not in sources or u not in uses or (year is not None and year not in years):raise Error(400,'来源、用途或年份不属于指定版本')
 if not ed:read_cell=account_part(d,m,g)
 def row(yr,s,b):
  t=years.index(yr)
  amounts=[];fields={}
  for kind in ('TOTAL','DOM','IMP'):
   if not ed:
    n,where=read_cell(index(m,[unit,kind,s,b]),t)
    code=0 if n is None else n%16
    flag=m['flags'][code]
    amt=None if code<7 else (n//16)*10
   else:
    matrix=ed['values'][yr].get(kind);i=sources.index(s);j=uses.index(b)
    amt=matrix[i*len(uses)+j]if matrix is not None else None
    flag='absent'if matrix is None else '.'if amt is None else ''
    where=None if matrix is None else ed['documents'][yr]['tableMap'][kind]+'!'+excel_col(j+3)+str(10+i)if key=='ine'else ed['locations'][i]+'>'+ed['locations'][j]
   fields[kind]=dict(value=None if amt is None else amt/1000,flag=flag,location=where)
   amounts.append(amt)
  return dict(year=yr,origin=s,use=b,flows=fields,**check(amounts,100 if key=='ine'else 10))
 if view=='inputs':rows=[row(year,i,u)for i in sources]
 elif view=='uses':rows=[row(year,a,i)for i in uses]
 else:rows=[row(i,a,u)for i in ([year]if year else years)]
 doc=ed or m
 return dict(**out,unit=unit,price='current basic',edition=key,provider=doc['provider'],attribution=doc['attribution'],source=ed['documents']if ed else m['source'],terms=doc['terms'],rows=rows,definitions=dict(zip(m['flags'],m['definitions']))if not ed else {'':['已公布','Published'],'.':['原表未给金额','No amount in source'],'absent':['不提供该分项','Not published in this edition']},note='Domestic and import values are source values. Discrepancy = reported total minus domestic and imports. Import share is withheld for nonpositive totals and for discrepancies over one unit of publication precision. Subtotals can overlap. No reconstructed confidential entries.')
def exposure(d,m,args,out):
 g=args['geo'];p=args['partner'];code=args['activity'];year=args.get('year');view=args.get('view','timeline')
 if g not in m['areas']or p not in m['parts'][g]['partners']or code not in m['activities']or year is not None and year not in m['periods']:raise Error(400,'未发布此经济体、伙伴、行业或年份组合')
 read_cell=account_part(d,m,g)
 def row(yr,ac,partner):
  def point(kind):
   n,where=read_cell(index(m,[kind,ac,partner]),m['periods'].index(yr))
   return (n/1000,where)if n is not None else(None,None)
  eur,loc=point('THS_EUR')
  gdp,gpos=point('PC_GDP');sales,spos=point('PC_GRSEXP')
  return dict(year=yr,activity=ac,partner=partner,thousand_eur=eur,gdp_pct=gdp,gross_exports_pct=sales,source_rows=[loc,gpos,spos])
 if view=='partners':rows=[row(year,code,t)for t in m['parts'][g]['partners']]
 elif view=='activities':rows=[row(year,t,p)for t in m['activities']]
 else:rows=[row(t,code,p)for t in ([year]if year else m['periods'])]
 if view!='timeline':rows.sort(key=lambda r:-r['thousand_eur'])
 return dict(**out,provider=m['provider'],source=m['source'],terms=m['terms'],attribution=m['attribution'],rows=rows,method=m['method'],note='Value added from direct and indirect exports, including paths through third countries. EUR thousand. GDP and gross-export shares are reported only for TOTAL. Groups overlap. Do not add to trade or direct inputs.')
def query(d,op,args):
 if not isinstance(op,str)or not isinstance(args,dict)or any(not isinstance(k,str)or not isinstance(v,str)for k,v in args.items()):raise Error(400,'参数类型有误')
 if op in ('revisions','updates') and 'editions'in d and not d.get('_public'):
  if op=='revisions'and args.get('country')=='FIN':
   result=prev.query(d,op,{k:v for k,v in args.items()if k!='country'})
   result['revisions']=[]
   if 'query'in result:result['query']=args
  else:result=prev.query(d,op,args)
  editions=d['editions']['editions']
  if op=='updates':
   result['national_editions']=[dict(edition=k,provider=r['provider'],released=r['release'],checked=max(z['checked']for z in r['documents'].values()),periods=r['periods'],terms=r['terms'])for k,r in editions.items()]
   result['accounts_tables']=[dict(table=k,provider=v['provider'],checked=v['source']['checked'],periods=v['periods'],download=v['export']['name'],source=v['source']['url'])for k,v in d['accounts'].items()]
  elif args.get('country','FIN')=='FIN':
   result['national_comparisons']=[dict(year=y,country='FIN',unit='THS_EUR',source_type='matching annual editions',metadata=[editions[v[n]]['documents']['source']['landing']for n in ['older','newer']],**v)for y,v in d['editions']['checks']['revisions'].items()if args.get('year',y)==y]
  return result
 if op not in NEW:return prev.query(d,op,args)
 if 'accounts'not in d or d.get('_public'):raise Error(403,'当前仅开放本机非商业查询')
 spec=schema(op);known=spec['properties']
 if not set(spec['required'])<=set(args)or any(k not in known or v not in known[k].get('enum',[v])for k,v in args.items()):raise Error(400,'参数不在查询范围内')
 if args.get('view','timeline')!='timeline'and not args.get('year'):raise Error(400,'截面查询需要同一年')
 table=args.get('table','exposure')
 m=d['accounts'][table]
 out=dict(version=d['version'],query=args,table=table)
 if op=='account_codes':
  options={k:{n:x for n,x in r.items()if n!='values'}for k,r in d['editions']['editions'].items()if r['model']==table}
  return dict(**out,dimensions=m,national=options,overlap=d['editions']['checks']['revisions']if table=='industry'else{})
 if op=='partner_exposure':return exposure(d,m,args,out)
 return national(d,m,args,out)
