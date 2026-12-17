"""All transports share the same validated metadata, region, reference-period and disclosure rules."""
from pathlib import Path
from functools import lru_cache
import importlib.util,hashlib,gzip,base64,re,json,unicodedata
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('v6',ROOT.parent/'local_v6/service.py')
v6=importlib.util.module_from_spec(spec);spec.loader.exec_module(v6)
Error=v6.Error
OPS={**v6.OPS,'census':('墨西哥经济普查，SCIAN 2023，全部规模，国家、州或市镇',['industry'],['area','year','measure'])}
def schema(op):
 if op!='census':return v6.schema(op)
 return dict(type='object',required=['industry'],additionalProperties=False,properties={
  'industry':dict(type='string',pattern=r'^(TOTAL|31-33|48-49|[0-9]{2,6})$',description='SCIAN 2023 代码，例如 722514 塔可和墨式三明治店。TOTAL 为普查合计'),
  'area':dict(type='string',pattern=r'^[0-9]{2}([0-9]{3})?$',description='00 全国，09 墨西哥城，09015 Cuauhtémoc。保留前导零'),
  'year':dict(type='string',enum=['2003','2008','2013','2018','2023'],description='统计年，早于普查年一年'),
  'measure':dict(type='string',pattern=r'^(UE|[AKMOPQ][0-9]{3}[A-D])$',description='UE 经济单位数，M000A 供应收入，A131A 普查增加值。省略返回全部 53 项')})
def openapi():
 x=v6.openapi();x['info']['version']='1.2.0'
 for op in set(OPS)-set(v6.OPS):
  label,required,_=OPS[op]
  params=[dict(name=k,required=k in required,schema=p,**{'in':'query'})for k,p in schema(op)['properties'].items()]
  x['paths']['/api/v1/'+op]={'get':dict(operationId=op,summary=label,parameters=params,responses=x['paths']['/api/v1/series']['get']['responses'])}
 return x
def part_id(mx,industry,area):
 zone='00'if len(area)==2 else area[:2]
 return next((p for start,p in reversed(mx['bounds'][zone])if industry>=start),None)
def decode_mx(path,part,sha):
 try:
  if not re.fullmatch('[0-9]{5}',part):raise ValueError()
  s=(Path(path)/('mx-'+part+'.js')).read_bytes()
  begin=b'mxAccept("'+part.encode()+b'","'
  if not s.startswith(begin) or not s.endswith(b'");'):raise ValueError()
  b=base64.b64decode(s[len(begin):-3],validate=True)
  if hashlib.sha256(b).hexdigest()!=sha:raise ValueError()
  return json.loads(gzip.decompress(b))
 except (OSError,ValueError,EOFError) as e:raise Error(503,'地区表不可用或与快照不符')from e
@lru_cache(maxsize=4)
def decoded(path,part,sha,mtime,size):
 return decode_mx(path,part,sha)
def load_mx(d,code,area):
 mx=d['mexico']
 part=part_id(mx,code,area)
 if not part:return {}
 folder=Path(d.get('_folder',ROOT/'site'))
 try:st=(folder/('mx-'+part+'.js')).stat()
 except OSError:raise Error(503,'地区表不可用')
 data=decoded(str(folder),part,mx['parts'][part]['sha256'],st.st_mtime_ns,st.st_size)
 return data.get(code,{}).get(area,{})
def profile(d,args):
 mx=d['mexico']
 if 'industry'not in args or set(args)-{'industry','area','year','measure'}or any(not isinstance(v,str)or not 0<len(v)<=8 for v in args.values()):raise Error(400,'参数缺失或类型有误')
 code=args['industry'];area=args.get('area','00');year=args.get('year');field=args.get('measure')
 info=mx['codes'].get(code)
 if not info:raise Error(404,'无该分类代码')
 if area not in mx['states'] and area not in mx['towns']:raise Error(404,'地区代码不存在')
 if year and year not in mx['years']or field and field not in mx['fields']:raise Error(400,'统计年或指标不可用')
 series=load_mx(d,code,area)
 rows=[];src={}
 for t in [year]if year else mx['years']:
  key=t+'/'+area[:2]
  src[key]=mx['sources'][key]
  raw=series.get(t)
  for col in [field]if field else mx['fieldOrder']:
   ix=mx['fieldOrder'].index(col)+1
   v=raw[ix]if raw and ix<len(raw)else None
   flags=[]if v is not None else ['suppressed']if raw else['not_reported']
   label,en=mx['fields'][col]
   rows.append(dict(period=t,measure=col,label=label,en=en,value=v,unit='economic units'if col=='UE'else'MXN million',flags=flags,source=key,source_row=raw[0]if raw else None))
 return dict(version=d['version'],query=args,industry=code,name=info['name'],original=info['es'],classification='SCIAN México 2023',area=area,region=mx['states'][area][1]if area in mx['states']else mx['towns'][area],parent=info['parent'],children=info['children'],scope=mx['scope'],provider=mx['credit'],license=mx['terms'],guide=mx['guide'],sources=src,rows=rows)
def norm(s):
 return ''.join(c for c in unicodedata.normalize('NFD',s.casefold())if not unicodedata.combining(c))
def query(d,op,args):
 if not isinstance(op,str)or not isinstance(args,dict):raise Error(400,'参数类型有误')
 if op=='census':return profile(d,args)
 out=v6.query(d,op,args)
 mx=d['mexico'];q=norm(args.get('q',''))
 if op=='regions':
  out['mexicoStates']={k:v for k,v in mx['states'].items()if q in norm('MEX Mexico 墨西哥 '+k+' '+' '.join(v))}
  out['mexicoMunicipalities']={k:{'name':v,'state':k[:2],'years':mx['geoPeriods'].get(k,[])}for k,v in mx['towns'].items()if q in norm('MEX Mexico 墨西哥 '+k+' '+v)}
 if op=='industries' and q:
  for k,v in mx['codes'].items():
   if q in norm('SCIAN INEGI 墨西哥 Mexico '+v['es']+' '+v['en']+' '+k):out['industries']['mxc_'+k]=d['branches']['mxc_'+k]
 key=args.get('indicator','');r=d['meta'].get(key)
 if r and key.startswith('mxc_')and op in ('compare','series','coverage','sources'):
  code=d['branches'][r['sector']]['code']
  full=load_mx(d,code,'00')
  out.update(classification='SCIAN México 2023',scope=mx['scope'],census_query={'industry':code,'measure':r['mxField']},guide=mx['guide'],license=mx['credit']+' '+mx['terms'])
  out['frequency']='quinquennial';out['reference_years']=mx['years']
  if op in ('series','compare'):
   chosen=args.get('year')
   if chosen and chosen not in mx['years']:raise Error(400,'该年度不是经济普查统计年')
   out['rows']=[]
   for c in args['country'].split(','):
    for year in ([chosen]if chosen else mx['years']):
     v=d['values'][key].get(c,{}).get(year)
     flag=d['flags'].get(key+':'+c+':'+year,'')
     if v is None and not flag:flag='not_reported'
     out['rows'].append(dict(period=year,indicator=key,country=c,value=v,unit=r['unit'],flag=flag,warnings=[]if v is not None else['保密'if flag=='suppressed'else'无对应记录'],notes=[]))
  for row in out.get('rows',[]):
   t=row.get('period')
   if op=='coverage' and row.get('country')=='MEX':row['missing']=[a for a in mx['years']if a not in row['periods']]
   if t and t in full and row.get('country')=='MEX':row['source_row']=full[t][0]
 return out

