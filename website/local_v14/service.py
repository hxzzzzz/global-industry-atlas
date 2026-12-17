"""Expose the WDI area panel through the existing OpenAPI and MCP boundary."""
from pathlib import Path
import re,importlib.util,sys
from world_data import share,growth
ROOT=Path(__file__).resolve().parent
PRE=ROOT.parent/'local_v13'
sys.path.append(str(PRE))
spec=importlib.util.spec_from_file_location('atlas13',PRE/'service.py')
prev=importlib.util.module_from_spec(spec);spec.loader.exec_module(prev)
Error,part_id,trade_part,io_part,account_part=prev.Error,prev.part_id,prev.trade_part,prev.io_part,prev.account_part
NEW={
 'world_catalog':('GDP 地图经济体、指标、年份、缺报与出处。Economies, indicators, periods and attribution.',[],['q']),
 'world_year':('同年全部经济体和世界行，按 WLD 复算份额。Same-year figures and world shares.',['year'],[]),
 'world_series':('一个经济体的完整序列，含空值和质量提示。Annual history, blanks and quality flags.',['country'],['metric','year'])}
import regional_service as regional
NEW.update(regional.OPS)
OPS={**prev.OPS,**NEW}
DESC=dict(country='Three-letter economy code from world_catalog or WLD.',metric='Indicator key from world_catalog. Omit for all metrics.',year='Calendar year, four digits. Blank observations remain null.',q='Search the area list by name, ISO code or pinyin.')
DESC.update(regional.HELP)
def schema(op):
 if op not in NEW:return prev.schema(op)
 _,req,opt=NEW[op]
 return dict(type='object',required=req,additionalProperties=False,properties={k:dict(type='string',minLength=1,maxLength=128,description=('Regional metric code from regional_catalog. Never substitute another scope.'if op in regional.OPS and k=='metric'else DESC[k]))for k in req+opt})
def openapi():
 d=prev.openapi();d['info']['version']='1.10.0'
 d['info']['description']+=' Regional data: /api/v1/regional_catalog?country=CHN → /api/v1/regional_series?country=CHN&source=nbs&metric=gdp&region=CN19. Use edition=all to compare versions.'
 d['info']['description']+=' World map: /api/v1/world_catalog → /api/v1/world_year?year=2024 → /api/v1/world_series?country=CHN&metric=gdp. WLD is a distinct reported series.'
 for op,(title,req,opt)in NEW.items():
  pars=[dict(name=k,required=k in req,schema=p,**{'in':'query'})for k,p in schema(op)['properties'].items()]
  d['paths']['/api/v1/'+op]={'get':dict(operationId=op,summary=title,parameters=pars,responses={**d['paths']['/api/v1/series']['get']['responses'],'503':dict(description='Unavailable')})}
 return d
def observation(w,code,i,metric=None):
 r=w['series'][code];y=w['years'][i]
 a={'country':code,'year':y,'flags':w['flags'].get(code,{}).get(str(y),[])}
 if not metric or metric=='gdp':
  a['world_share_pct']=share(r['gdp'][i],w['series']['WLD']['gdp'][i])
  a['nominal_change_pct']=growth(r['gdp'],i)
 for k in [metric]if metric else r:
  a[k]=r[k][i]
 return a
def query(d,op,args):
 if not isinstance(op,str)or not isinstance(args,dict)or any(not isinstance(k,str)or not isinstance(v,str)for k,v in args.items()):raise Error(400,'参数格式错误')
 w=d.get('macro')
 if op not in NEW:
  r=prev.query(d,op,args)
  if w and op=='updates':r['world']={'released':w['updated'],'checked':max(x['checked']for x in w['metrics'].values()),'last_period':w['years'][-1]}
  return r
 if not w:raise Error(503,'未提供全球基础数据')
 form=schema(op)
 if set(args)-set(form['properties'])or set(form['required'])-set(args)or any(not v.strip() or len(v)>128 for v in args.values()):raise Error(400,'参数不完整或超出允许范围')
 if op in regional.OPS:return regional.series_request(d,op,args,Error)
 meta={k:w[k]for k in ('source','license','licenseUrl','updated')}
 obj=dict(version=d['version'],query=args,**meta)
 if op=='world_catalog':
  q=args.get('q','').strip().casefold()
  regions=[dict(id=k,**m)for k,m in w['areas'].items()if q in ' '.join([k,*m['names'],m['local'],m.get('py',''),m.get('iso2','')]).casefold()]
  return dict(**obj,areas=regions,world='WLD',years=w['years'],metrics=w['metrics'],coverage=w['coverage'],citations=w['citations'])
 years=w['years']
 if 'year'in args and args['year']not in map(str,years):raise Error(400,'年份超出有效范围')
 ii=[years.index(int(args['year']))]if'year'in args else range(len(years))
 c=args.get('country','WLD')
 k=args.get('metric')
 if c not in w['series']or k and k not in w['metrics']:raise Error(400,'经济体或指标无效')
 sources=w['metrics']if not k else{k:w['metrics'][k]}
 defs={'world_share_pct':'GDP(current USD) / WLD GDP(current USD) × 100, same reporting year.','nominal_change_pct':'Change from previous calendar year in current USD.','growth':'Reported real GDP growth rate, constant 2015 USD.','balance':'Three components differ from reported GVA by more than 0.1%. Structure ratios disabled.','tax':'GVA plus net taxes differs from GDP by more than 0.1%.','rate':'Real growth and recomputed rate differ by more than 0.05 percentage points.'}
 if op=='world_year':
  return dict(**obj,metrics=sources,definitions=defs,world=observation(w,'WLD',ii[0]),observations=[observation(w,a,ii[0]) for a in w['areas']])
 return dict(**obj,metrics=sources,definitions=defs,observations=[observation(w,c,i,k)for i in ii])


# Export the preceding suite's diagnostic helpers against this module and this site.
import json,hashlib
allow,card,checked,unpack,proper_period=prev.allow,prev.card,prev.checked,prev.unpack,prev.proper_period

