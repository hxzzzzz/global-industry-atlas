"""WDI open data. Build all published annual observations by economic area and keep WLD separate."""
from pathlib import Path
import csv,datetime,hashlib,io,json,math,os,re,sys,zipfile,collections,statistics
ROOT=Path(__file__).resolve().parent
CACHE=Path(os.environ.get('IA_CACHE',ROOT/'cache'))
SOURCES={"gdp":"NY.GDP.MKTP.CD","growth":"NY.GDP.MKTP.KD.ZG","agri":"NV.AGR.TOTL.CD","ind":"NV.IND.TOTL.CD","serv":"NV.SRV.TOTL.CD","mfg":"NV.IND.MANF.CD","per":"NY.GDP.PCAP.CD","const":"NY.GDP.MKTP.KD","net":"NY.TAX.NIND.CD","gva":"NY.GDP.FCST.CD","agrg":"NV.AGR.TOTL.KD.ZG","indg":"NV.IND.TOTL.KD.ZG","servg":"NV.SRV.TOTL.KD.ZG","mfgg":"NV.IND.MANF.KD.ZG"}
NAMES={'gdp':'国内生产总值','growth':'实际 GDP 增速','agri':'农林渔业增加值','ind':'工业增加值（含建筑）','serv':'服务业增加值','mfg':'制造业增加值','per':'人均 GDP','const':'不变价 GDP','net':'产品税减产品补贴','gva':'按基本价格计算的总增加值','agrg':'农林渔业实际增加值增速','indg':'工业实际增加值增速（含建筑）','servg':'服务业实际增加值增速','mfgg':'制造业实际增加值增速'}
WDI='https://data.worldbank.org/indicator/'
API='https://api.worldbank.org/v2/'
LINKS={'wb14cntry':API+'country?format=json&per_page=400','wb14cn':API+'zh/country?format=json&per_page=400',**{'wb14'+k:API+'en/indicator/'+v+'?downloadformat=csv'for k,v in SOURCES.items()},'map14a':'https://cdn.jsdelivr.net/npm/world-atlas@2/countries-50m.json','map14license':'https://cdn.jsdelivr.net/npm/world-atlas@2/LICENSE'}
def enc(v):
 return json.dumps(v,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def digest(b):return hashlib.sha256(b).hexdigest()
def load(key):
 r=json.loads((CACHE/(key+'.log.json')).read_bytes())
 b=(CACHE/key).read_bytes()
 assert r['url']==LINKS[key] and r['status']=='200' and digest(b)==r['sha256']and len(b)==r['size'],key
 return b,{i:r[i]for i in ('url','sha256','checked','size')}
def read_iso(k):
 b,rec=load(k);info,records=json.loads(b)
 assert int(info['pages'])==1 and len(records)==int(info['total'])
 result={r['id']:r for r in records if r['region']['id']!='NA'}
 assert len(result)>200 and 'WLD'not in result
 return result,rec
def sheets(k):
 b,meta=load('wb14'+k)
 with zipfile.ZipFile(io.BytesIO(b))as z:
  assert len(z.namelist())==3 and sum(t.file_size for t in z.infolist())<10000000
  def records(prefix):return list(csv.reader(io.StringIO(z.read(next(s for s in z.namelist()if s.startswith(prefix))).decode('utf-8-sig'))))
  rows=records('API_');ind=records('Metadata_Indicator')[1]
 assert rows[0][1]=='World Development Indicators' and rows[2][0]=='Last Updated Date'
 assert ind[0]==SOURCES[k] and rows[4][:4]==['Country Name','Country Code','Indicator Name','Indicator Code']
 years=[int(y)for y in rows[4][4:] if y]
 assert years==list(range(1960,years[-1]+1))
 unit='percent'if SOURCES[k].endswith('.ZG')else'usd2015'if k=='const'else'usd'
 meta.update(id=ind[0],label=[NAMES[k],ind[1]],release=rows[2][1],urlPage=WDI+ind[0],unit=unit,description=ind[2],source=ind[3])
 values={}
 for r in rows[5:]:
  if not r:continue
  assert r[3]==ind[0]and r[1]not in values and not any(r[4+len(years):])
  series=[float(v)if v else None for v in r[4:4+len(years)]]
  assert len(series)==len(years)and all(v==None or math.isfinite(v)for v in series)
  if k in ('gdp','const','per'):assert all(v is None or v>0 for v in series)
  values[r[1]]=series
 return years,values,meta
def growth(g,i):
 if i<=0 or g[i-1]in (0,None)or g[i]is None:return
 return (g[i]/g[i-1]-1)*100
def share(v,d):
 return v/d*100 if v!=None and d!=None and d>0 else None
def get_world(base):
 roster,log=read_iso('wb14cntry');chinese,cnlog=read_iso('wb14cn')
 assert roster.keys()==chinese.keys()
 areas={}
 for cid,info in roster.items():
  assert re.fullmatch('[A-Z]{3}',cid)
  names=[chinese[cid]['name'],info['name']]
  assert all(names)
  areas[cid]={'names':[base['countries'].get(cid,names[0]),names[1]],'local':names[0],'iso2':info['iso2Code'],'region':info['region']['id']}
 series={k:{}for k in [*roster,'WLD']}
 sources={};dates=set();calendar=None
 coverage={};excluded=set();cross=collections.Counter()
 for key,iso in SOURCES.items():
  years,data,meta=sheets(key)
  assert not calendar or calendar==years
  calendar=years;dates.add(meta['release']);sources[key]=meta
  assert not set(series)-data.keys()
  excluded.update(data.keys()-set(series))
  for cid in series:
   values=data[cid];series[cid][key]=values
   prev={'agri':'wb_agr','serv':'wb_srv','ind':'wb_ind','mfg':'wb_man','agrg':'growth_agr','indg':'growth_ind','servg':'growth_srv','mfgg':'growth_man'}.get(key)
   if cid in base['countries'] and prev:
    for y,v in zip(years,values):
     before=base['values'][prev].get(cid,{}).get(str(y))
     assert before==v or before!=None and v!=None and math.isclose(before,v,abs_tol=1e-10,rel_tol=1e-10),(cid,prev,y,before,v)
     cross['primary_numeric'if v!=None else'primary_blank']+=1
  coverage[key]=[sum(1 for cid in roster if data[cid][i]is not None)for i,y in enumerate(years)]
 assert len(dates)==1 and all(v and v>0 for v in series['WLD']['gdp'])
 assert 2024 in calendar and all(series[c]['gdp'][calendar.index(2024)] for c in base['countries'])
 # Check, never infer, reported real growth and basic-price GVA.
 alerts={};mismatch=[];residual=[];outliers=[]
 for cid,rows in series.items():
  flags={}
  for i,y in enumerate(calendar):
   vals={k:s[i]for k,s in rows.items()}
   if cid!='WLD'and vals['gdp'] is not None:
    pct=share(vals['gdp'],series['WLD']['gdp'][i]);assert pct is not None and 0<=pct<=100
    cross['share']+=1
   rate=growth(rows['const'],i)
   if rate is not None and vals['growth']is not None:
    cross['growth_check']+=1
    if abs(rate-vals['growth'])>.05:
     flags.setdefault(y,[]).append('rate')
     mismatch.append([cid,y,rate,vals['growth']])
   parts=[vals[k]for k in ('agri','ind','serv')]
   if None not in parts and vals['gva']and vals['gva']>0:
    cross['components']+=1
    gap=sum(parts)-vals['gva'];rel=abs(gap)/vals['gva']
    if rel>.001:
     residual.append([cid,y,gap,rel]);flags.setdefault(y,[]).append('balance')
   if None not in [vals[k]for k in ('net','gva','gdp')]:
    cross['gdp_check']+=1
    gap=vals['net']+vals['gva']-vals['gdp']
    if abs(gap)/vals['gdp']>.001:
     flags.setdefault(y,[]).append('tax')
     outliers.append([cid,y,gap,gap/vals['gdp']])
  if flags:alerts[cid]=flags
 release=next(iter(dates))
 extra=dict(source='World Bank · World Development Indicators',terms='https://datacatalog.worldbank.org/public-licenses/cc-by',license='CC BY 4.0',licenseUrl='https://creativecommons.org/licenses/by/4.0/',citations=dict(economies=log,zh=cnlog),updated=release,metrics=sources,coverage=coverage,flags=alerts)
 g=dict(years=calendar,areas=areas,series=series,**extra)
 no_data=[k for k in roster if not any(series[k]['gdp'])]
 audit=dict(updated=release,economies=len(roster),without_gdp=no_data,distinct_annual_numbers=sum(sum(v)for v in coverage.values()),world_numbers=sum(x!=None for r in series['WLD'].values()for x in r),checks=cross,aggregates_excluded=sorted(excluded),coverage=coverage,growth_check=mismatch,gva_check=residual,tax_check=outliers,years=calendar,thresholds=dict(growth_pp=.05,gva_relative=.001,account_relative=.001),sources=sources)
 print('WDI',release,len(roster),len(coverage),'annual',calendar[0],calendar[-1],coverage['gdp'][-3:],audit['distinct_annual_numbers'],audit['world_numbers'])
 print('QA',cross,'flags',len(mismatch),len(residual),len(outliers))
 (ROOT/'evidence'/'world-qa.json').write_text(enc(audit))
 return g
def collect(path):
 sys.path.insert(0,str(ROOT.parent/'local_v6'))
 import acquire
 result=acquire.batch(path,LINKS,workers=2,cap=16000000)
 if any(r.get('error')for r in result):raise RuntimeError('Incomplete world data')
if __name__=='__main__':
 if '--collect'in sys.argv:collect(CACHE)
 if '--build'in sys.argv:
  obj=get_world(json.loads((ROOT.parent/'local_v13/site/data.json').read_bytes()))
  (CACHE/'base-world14.json').write_text(enc(obj))
