"""Read-only API and MCP share validation and scope rules, including local-only published estimates."""
from pathlib import Path
import importlib.util,base64,gzip,hashlib,json,re
from functools import lru_cache
HOME=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('v5',HOME.parent/'local_v5/service.py')
source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source)
Error=source.Error
OPS={**source.OPS,'profiles':('加拿大行业税务资料，分地区、收入档、法律形态与财务指标',['industry'],['area','group','year','measure'])}
descriptions={'industry':'加拿大 NAICS 代码，如 722511','area':'FPD 地区，默认 00 全国，35 安大略','group':'收入 3 万至 500 万加元选 1 非公司制、2 公司制、3 全部（默认）。500 万至 2000 万仅 4 全国公司制','year':'数据年度，如 2024','measure':'指标，如 r1 户均收入、m0 净利率、p0 盈利占比、f9 毛利率、b0 资产。省略返回全部适用项'}
def schema(op):
 if op!='profiles':
  s=source.schema(op)
  if op in ('series','compare'):s['properties']['year']['description']='完整统计期代码，如 2024、2026-01、2025-H2、2026-Q2。日本财年以开始年表示。'
  return s
 return dict(type='object',properties={k:dict(type='string',description=t,maxLength=12) for k,t in descriptions.items()},required=['industry'],additionalProperties=False)
def openapi():
 out=source.openapi();out['info']['version']='1.1.0'
 for op,(label,req,opts)in OPS.items():
  path='/api/v1/'+op
  params=[dict(name=k,required=k in req,schema=v,**{'in':'query'})for k,v in schema(op)['properties'].items()]
  if op=='profiles':out['paths'][path]={'get':dict(operationId=op,summary=label,responses=out['paths']['/api/v1/series']['get']['responses'])}
  out['paths'][path]['get']['parameters']=params
 return out
@lru_cache(maxsize=3)
def profiledata(folder,part,digest):
 if not re.fullmatch(r'(?:mix|\d\d)',part):raise Error(400,'分组有误')
 if folder:
  code=(Path(folder)/('fpd-'+part+'.js')).read_text()
  payload=base64.b64decode(code.split('"')[3],validate=True)
 else:payload=(HOME/'profiles'/(part+'.json.gz')).read_bytes()
 if hashlib.sha256(payload).hexdigest()!=digest:raise Error(503,'行业数据与快照版本不匹配')
 return json.loads(gzip.decompress(payload))
def profile(d,args):
 ca=d['fpd']
 if not isinstance(args,dict) or 'industry'not in args or set(args)-set(descriptions) or any(not isinstance(v,str)or not 0<len(v)<=12 for v in args.values()):raise Error(400,'参数缺失或错误')
 code=args['industry'];g=ca['codes'].get(code)
 if not g:raise Error(404,'未找到可发布记录的 NAICS 代码')
 group=args.get('group','3');z=args.get('area','00');y=args.get('year');key=args.get('measure')
 if group not in ('1','2','3','4')or z not in ca['geo'] or group=='4'and z!='00' or y and not re.fullmatch(r'\d{4}',y):raise Error(400,'年、地区或企业组不适用')
 allowed={k+str(i):field for k,a in ca['fields'].items()if k in ('rm'+('bf'if group in ('2','4')else'p'if group=='3'else''))for i,field in enumerate(a)}
 if key and key not in allowed:raise Error(400,'该企业范围不适用此指标')
 record=g['canonical'];part=ca['codes'][record]['part']
 values=profiledata(d.get('_folder'),part,ca['parts'][part]['sha256'])[record]
 docs={};rows=[]
 for t in [y]if y else sorted(values):
  row=values.get(t,{}).get(z+group,{})
  for k in [key]if key else allowed:
   col,name,label,u,_=allowed[k];i=int(k[1:]);family=k[0]
   src=family.upper() if group=='4' else family
   rid=t+'/'+src
   docs[rid]=ca['sources'].get(t,{}).get(src)
   raw=row.get(family);v=raw[i]if raw else None
   q=raw[-1][i]if raw and isinstance(raw[-1],str)else '-'
   flags=[]
   if v is None:flags.append('withheld_or_unreliable' if raw!=None else 'unavailable')
   if q=='E':flags.append('caution')
   if t=='2017'and group=='2'and family=='f'and i>2:flags.append('source_header_error')
   if t=='2023'and group=='3'and z=='13'and code=='561110'and family=='m':flags.append('source_row_error')
   if k=='m0'and v!=None and abs(v)>100:flags.append('outlier')
   rows.append(dict(period=t,measure=k,label=name,en=label,value=v,unit={'x':'ratio','n':'businesses','%':'%','k':'CAD thousand','d':'days'}[u],quality=q,flags=flags,source=rid,column=col+1))
 return dict(version=d['version'],query=args,industry=code,record=record,history=g['history'],area=z,areaNames=ca['geo'][z],group=group,revenue_range_cad=[5000000,20000000]if group=='4'else[30000,5000000],incorporation={'1':'unincorporated','2':'incorporated','3':'all','4':'incorporated'}[group],provider='Statistics Canada · ISED Financial Performance Data',license='Contains information licensed under the Open Government Licence – Canada. '+ca['license'],guide=ca['guide'],sources=docs,rows=rows,basis='Tax filings. Annual methods can differ. Do not add geographic or industrial aggregates to their components.')
def query(d,op,args):
 if not isinstance(op,str)or not isinstance(args,dict):raise Error(400,'参数类型有误')
 if op=='profiles':return profile(d,args)
 k=args.get('indicator','');yr=args.get('year')
 if not isinstance(k,str) or 'year'in args and not isinstance(yr,str):raise Error(400,'参数类型有误')
 r=d['meta'].get(k,{})
 family=k.split('_')[0]
 special=op in ('compare','series') and r.get('frequency')in ('调查期','报告期','财政年')
 basic=args
 if special and yr:
  if not re.fullmatch({'调查期':r'(?:19|20)\d{2}-(?:0[1-9]|1[0-2])','报告期':r'(?:19|20)\d{2}-(?:Q[1-4]|H[1-2])','财政年':r'(?:19|20)\d{2}'}[r['frequency']],yr):raise Error(400,'统计期与频率不符')
  basic={k:v for k,v in args.items()if k!='year'}
 out=source.query(d,op,basic)
 if op=='regions':
  q=args.get('q','').lower()
  out['fpdAreas']={k:v for k,v in d['fpd']['geo'].items()if q in ('CAN 加拿大 '+k+' '+' '.join(v)).lower()}
  out['sportAreaSources']={k:{'label':v,'url':d['ausplay']['source'],'policy':'local'}for k,v in d['ausplay']['geo'].items()if q in ('AUS 澳大利亚 '+k+' '+v).lower()}
 if op in ('industries','indicators','catalog')and args.get('q'):
  phrase=args['q'].casefold()
  if op=='industries':
   for key,b in d['branches'].items():
    if b['src']=='fpd'and phrase in ' '.join(b['aliases']+[h[2]for h in d['fpd']['codes'][b['code']]['history']]).casefold():out['industries'][key]=b
  else:
   for key,v in d['meta'].items():
    if phrase in v['scope'].casefold():out['indicators'][key]=v['label']
 if family not in ('jps','fpd','ausplay','adoption')or not r:return out
 if special and yr:
  out['query']=args;out['rows']=[]
  for c in args['country'].split(','):
   v=d['values'][k].get(c,{}).get(yr)
   out['rows'].append(dict(country=c,period=yr,indicator=k,value=v,unit=r['unit'],flag=d['flags'].get(k+':'+c+':'+yr,''),warnings=['缺报或未覆盖']if v==None else[],notes=[]))
 if family=='ausplay':
  out.update(windows=d['ausplay']['periods'],scope='Rolling 12 months. Local research only. High-error estimates suppressed.')
 elif family=='adoption':
  out.update(license=d['aiUsage']['license'],editions=d['aiUsage']['editions'],scope='Adjusted telemetry · working-age population. Half years and quarters have different durations.')
 elif family=='jps':
  g=d['jps'][r['sector']];sheet=g['sheets'][r['mode']]
  out.update(source_sheet=sheet['name'],column=r['column'],survey_change_months=sorted(g['breaks']),scope='Japanese fiscal years use the start year. Published YoY rates use separate series. The survey ends in 2024.')
  for row in out.get('rows',[]):
   if op=='coverage'and row['country']=='JPN':row['missing']=[t for t in sheet['periods']if t not in row['periods']]
   if 'period'in row:row['source_row']=sheet['rows'].get(row['period'])
 elif family=='fpd':
  naics=d['branches'][r['sector']]['code']
  out.update(history=d['fpd']['codes'][naics]['history'],profile_query=dict(industry=naics,measure=r['caField']),scope='National only, all legal forms, annual revenue CAD 30k–5m. Methods can differ across years.')
 return out
