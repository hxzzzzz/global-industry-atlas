"""Re-count fields and periods from the actual input cells. No extrapolation across sibling rows.
This report is local. Public eligibility and statistical granularity are separate dimensions.
"""
import csv,collections,hashlib,json,re,sys,math
from pathlib import Path
from collections import Counter,defaultdict
from scope_data import classify,real,check
ROOT=Path(__file__).resolve().parent
SITE=ROOT/'site';E=ROOT/'evidence'
sys.path.insert(1,str(ROOT.parent/'local_v15'))
from availability import decode_codes,decode_positions,unpack,digest,enc
VIEWS={'消费市场':'market','本地生产':'production','本国企业':'company','国际贸易':'trade','宏观背景':'context'}
class Summary:
 def __init__(self):
  self.sources=set();self.periods=Counter();self.years=Counter();self.views=Counter();self.cases=Counter();self.open=Counter();self.rights=Counter();self.native=Counter();self.prof=Counter()
  self.annual=Counter();self.details=Counter();self.codes=Counter();self.first_example={};self.groups=set();self.types=set()
 def add(self,key,view,periods,role,rights,venue,source,frequency,level,example):
  self.cases[role]+=1
  if role in ('parent','local_geo','sample','reference','other_population'):return
  self.sources.add(source)
  self.types.add(str(frequency))
  self.groups.add(key)
  self.views[view]+=1
  self.rights[rights]+=1
  self.periods.update(periods)
  dates={p[:4] for p in periods}
  self.years.update(dates)
  if len(periods)>1:self.codes['multiple']+=1
  if len(dates)>1:self.codes['multiple_years']+=1
  if int(max(dates))-int(min(dates))+1>len(dates):self.codes['has_gaps']+=1
  (self.prof if venue=='table'else self.native).update(dates)
  if role in ('subindustry','product','business','trade_detail','adoption','service','consumption_detail'):
   self.details[view]+=1;self.annual.update(dates)
   if rights=='open':self.open.update(dates)
   self.first_example.setdefault(view,example)
 def status(self):
  if self.details['production']:return '生产细分'
  if self.details['market']:return '消费细分'
  if self.details['company']:return '企业细分'
  if self.details['trade']:return '贸易细分'
  if self.groups:return '仅相关指标'
  if self.cases['reference']:return '仅受限出处'
  if self.cases['parent']:return '仅上级'
  if self.cases['sample'] or self.cases['local_geo']:return '仅地区或样本'
  return '缺失'
def write(file,rows,header):
 with (E/file).open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.writer(f);w.writerow(header.split())
  for row in rows:
   assert len(row)==len(header.split()),(len(row),header)
   w.writerow(row)
def detail(k,b,m,d,view):
 # Explicit matches only. A short code can be a valid component in one theme and the whole in another.
 src=b['src'];code=str(b['code'])
 if view=='context':return 'context'
 if src in ('fpd','mxc','asi'):return 'subindustry'
 if src in ('sbs','struct','oecd','a64','goods'):
  if src in ('sbs','struct') and re.fullmatch(r'[A-Z]\d{3,4}',code):return 'subindustry'
  if code in {'C29','C26','J61','J62_63','C21','I56','P85','A01','O','K','M','N','D','J58T60','C13T15','C10T12','B07_08','B05_06','Q86','R','T','U','U99','F','L','O84'}:return 'sector'
  if re.fullmatch(r'(?:[A-Z]\d{2,4}|C24[12]_243[12])',code):return 'trade_detail'if view=='trade'else'subindustry'
  return 'related'
 if src=='chip':return 'related'if code.endswith('8542')else'trade_detail'
 if src=='batis':
  return 'trade_detail' if code in ('SC1','SC2','SC3','SC4','SD1','SD2','SI2','SI3','SJ1','SJ2','SJ3','SK1','SK2','SPX') else 'related'
 if src=='farm':return 'product'
 if src=='products':return 'product'if not any(t in b['name']for t in ['总额','总量','销售面积'])else'sector'
 if src in ('cloud','ai','adopt','adoption'):
  return 'adoption'if src in ('cloud','ai')and code not in ('E_CC','E_AI')or src=='adopt'and not code.startswith('_T')else'related'
 if src=='genai':return 'business'
 if src=='services':
  return 'sector' if k in {'services_idfoodall','services_idretail8','services_ruactive','services_ruall','services_ruretail','services_cnsalons'}else 'service'
 if src=='culture':return 'business'
 if src=='arts':return 'related' if b['table'] in ('counts','fullcount','make','services','wholesale','reg','reg2')else'business'
 if src in ('ausplay','incpi','jps'):return 'service'
 if src=='domestic':
  return 'sector' if k in ('domestic_foodservice','domestic_foodservicerate','domestic_retail','domestic_retailrate','domestic_venues','domestic_space','domestic_person','domestic_cell')else'business'
 if src=='housing':return 'sector' if code=='TOTAL' else 'consumption_detail'
 if src=='retail':return 'related'
 if src=='energy':return 'related' if code in ('TOTAL','FE','ELEC','ALL') else 'product'
 if src=='spend':return 'consumption_detail'if code in ('CP022','CP011','CP012','CP041','CP042','CP043','CP062','CP063','CP071','CP072','CP073','CP074','CP095','CP098','CP101','CP102','CP103','CP104','CP105','CP112','CP133')else'related'
 if src=='macro':return 'service'if k.startswith('macro_SE_')else'related'
 if src in ('bea','asuse','uk','br','cn'):
  if d in {'09','12','20','21','22','24','25','27','29'}:return 'sector'
  if d=='19' and not any(z in b['name'] for z in ['证券','保险','银行','信托','信贷','基金','养老金']):return 'sector'
  if d=='05' and b['name'] in ('公用事业','Utilities'):return 'sector'
  if d in ('01','02','10','13') and src=='bea':return 'related'
  if d=='31' and 'S96' in code:return 'sector'
  return 'subindustry'
 raise ValueError((k,src))
def when(dates):
 if not dates:return '','',''
 ys=sorted({t[:4]for t in dates})
 return min(dates),max(dates),' '.join(str(y) for y in range(int(ys[0]),int(ys[-1])+1) if str(y)not in ys)
def group(k):
 if k in ('company','sample','register'):return 'sample'
 if k.startswith('CN')or k.startswith('ID-')or k=='municipality':return 'local_geo'
 return 'other_population'
def digestrows(rows):
 return hashlib.sha256(enc(sorted(rows))).hexdigest()
def audit():
 d=json.loads((SITE/'data.json').read_bytes())
 print('Reference',d['presentation'],d['version'],flush=True)
 assert check(d)
 areas=list(d['countries']);domains=sorted(d['directory'])
 assert len(areas)==15 and len(domains)==33
 cells={(c,z):Summary()for c in areas for z in domains}
 branches=d['branches'];v=d['values'];meta=d['meta'];g=d['grain'];native=defaultdict(list)
 links={};records=[];tested=Counter();failures=[]
 for z in domains:
  keys=list(dict.fromkeys(d['paths'][z]))
  if z=='26':assert set(k for k,b in branches.items()if b['src']=='arts')<=set(keys)
  for c in areas:
   parent=d['coverage'][z][c]['parent']
   row=cells[c,z]
   for k in dict.fromkeys(keys+([parent]if parent in branches else[])):
    b=branches[k];at=defaultdict(list)
    for m in b['metrics']:
     vs=v[m].get(c,{})
     dates=sorted(t for t,x in vs.items()if real(x))
     if not dates:continue
     r=meta[m];grain=classify(g,k,m)
     view=VIEWS[r['perspective']];permit=r['policy'];url=r['url']
     assert r['sector']==k and permit in ('open','local') and url
     role='parent' if k==parent else group(grain)if grain else detail(k,b,m,z,view)
     if role=='parent' and k in keys:tested['discarded_parent']+=1
     row.add(k,view,dates,role,permit,'native',r['provider'],r['frequency'],grain or 'country',m)
     at[role,view,permit,grain].append((m,dates))
     if not grain and k!=parent:
      if '2024'in {ts[:4]for ts in dates}:native[c,z].append(m)
    for (role,view,permit,grain),grouped in at.items():
     m=grouped[0][0];r=meta[m];dates=[p for _,ds in grouped for p in ds]
     records.append([c,z,k,b['name'],role,grain or 'country',view,permit,str(r['frequency']),len(grouped),len(dates),*when(dates),sum(t[:4]=='2024'for t in dates),m,r['provider'],r['version'],r['url']])
 print('Classified branches',len(records),tested,flush=True)

 book=d['professional']['tables']
 index=d['availability']['tables'];totals=Counter();cases=defaultdict(list)
 layers=d['layers']['partitions']
 checks={};digests=[];pro_year=Counter()
 for k,m in book.items():
  z=m['industry'];gidx=m['axes'].index('geo')
  ids={};axes=[{v:i for i,v in enumerate(sorted(m['vocab'][a]))}for a in m['axes']]
  active=index[k];unpack_key=SITE/('pro-'+k+'.json');assert digest(unpack_key)==m['sha']==active['input']
  source=json.loads(unpack_key.read_bytes());raw=unpack(SITE/m['file'],source)
  for c,b64 in d['coordinates'][k].items():
   for pos,yidx in zip(decode_positions(b64),decode_codes(active['positions'][c]),strict=True):
    assert pos not in ids
    ids[pos]=(c,active['years'][yidx])
  national={c:('cn'if k.startswith('nbs_')else ('UK'if c=='GBR' and k.startswith('eu_')else 'EL'if c=='GRC' and k.startswith('eu_')else d['macro']['areas'][c]['iso2']))for c in layers[k]['coverage']}
  q=defaultdict(list);examples={}
  counts=Counter();geoyears=defaultdict(set)
  periods=m['periods']
  for rid,coords,values,*suffix in raw:
   dates=[periods[o[0]]for o in values if real(o[1])]
   if not dates:continue
   years=sorted({v[:4]for v in dates})
   geo=coords[gidx];geoyears[geo].update(years)
   counts['coordinates']+=1;counts['numbers']+=len(dates);counts['coordinateYears']+=len(years)
   if int(years[-1])-int(years[0])+1>len(years):counts['gaps']+=1
   pos=0
   for a,value in zip(axes,coords,strict=True):pos=pos*len(a)+a[value]
   hit=ids.pop(pos,None)
   if not hit:
    assert geo.startswith(('EU','EA')),(k,geo)
    counts['aggregateRows']+=1
    continue
   c,mask=hit
   assert years==mask and geo in layers[k]['coverage'][c][5],(k,c,rid)
   level=layers[k]['coverage'][c][6]
   if level in ('mixed','country') and geo==national[c]:level='country'
   elif level=='mixed':level='regional'
   role='reference'if m['rights']=='link'else 'sample'if level=='enterprise'else 'local_geo'if level!='country'else 'business'
   counts[level]+=1
   if role=='business':
    for year in years:pro_year[c,year]+=1
   if c not in areas:continue
   q[c,role,level].append((rid,dates))
   if role=='business' and '2024' in years:cases[c,z].append(rid)
   cells[c,z].add(k,m['view'],dates,role,m['rights'],'table',m['provider'],m['frequency'],level,k+':'+rid)
  assert not ids and counts['coordinates']==m['stats']['series'] and counts['numbers']==m['stats']['numbers'],k
  assert {place:sorted(vals)for place,vals in geoyears.items()}==active['place']
  totals.update(counts)
  for (c,role,level),items in q.items():
   dates=[p for rid,vs in items for p in vs]
   records.append([c,z,k,m['title'][0],role,level,m['view'],m['rights'],m['frequency'],len(items),len(dates),*when(dates),sum(t[:4]=='2024'for t in dates),items[0][0],m['provider'],m['sha'],m['landing']])
  digests.append(dict(id=k,manifest=m['sha'],input=m['sha256'],counts=counts))
 print('Physical coordinate audit',totals,flush=True)
 assert sum(v['stats']['numbers'] for v in book.values())==totals['numbers']
 assert totals['coordinates']==sum(v['stats']['series']for v in book.values())
 write('field-sources.csv',records,'economy domain table label role level perspective policy frequency series numbers first last no_data_years figures_2024 example_key institution edition_or_manifest url')
 summary=[];annual=[];status=Counter();access=Counter();sample=Counter();positions=[]
 for (c,z),a in cells.items():
  coverage=a.status();status[coverage]+=1
  pub='有开放细项'if a.open else '仅本机明细'if a.details else '仅开放相关' if a.rights['open'] else '仅受限来源' if a.rights or a.cases['reference']else '无可用明细'
  access[pub]+=1
  label=d['directory'][z][0]
  summary.append([c,z,label,coverage,pub,d['coverage'][z][c]['parent'],a.cases['parent'],a.cases['reference'],a.cases['sample'],a.cases['other_population'],a.cases['local_geo'],len(a.groups),sum(a.views.values()),sum(a.details.values()),a.codes['multiple'],a.codes['multiple_years'],sum(a.periods.values()),*when(a.periods),*when(a.annual),a.codes['has_gaps'],'|'.join(sorted(a.types)),*(a.views[k]for k in VIEWS.values()),*(a.details[k]for k in ('market','production','company','trade')),'|'.join(sorted(a.sources)),'|'.join(a.first_example.values())])
  for year in sorted(a.years):
   annual.append([c,z,year,a.native[year],a.prof[year],a.annual[year],a.open[year]])
  n=native[c,z];p=cases[c,z]
  assert len(set(n))==len(n)==a.native['2024']
  assert len(set(p))==len(p)==a.prof['2024']
  if n or p:sample['has_rows']+=1
  if a.annual['2024']:sample['detail']+=1
  if a.open['2024']:sample['open_detail']+=1
  if not n and not p:sample['empty']+=1
  positions.append({'c':c,'z':z,'native':len(n),'tables':len(p),'hash':digestrows(n),'rowHash':digestrows(p),'examples':n[:2]+p[:2]})
 assert len(summary)==len(cells)==495
 write('field-matrix.csv',summary,'economy domain name granularity visibility excluded_parent parent_rows references_only samples_only other_population nonnational series_groups national_series national_detail_series multiple_periods multiple_years observations first last missing_years detail_first detail_last detail_missing_years isolated_gaps frequency demand production company trade context demand_detail production_detail company_detail trade_detail providers examples')
 write('field-years.csv',annual,'economy domain year native_series table_series detailed_series publicly_eligible_detail')
 write('field-pro-country.csv',([c,y,n]for(c,y),n in sorted(pro_year.items())),'economy year series')
 proof=dict(site=d['presentation'],data=d['version'],digest=digest(SITE/'data.json'),status=status,rights=access,snapshot2024=sample,checks=tested,tables=digests,totals=totals,scopes=g['counts'],comparison=positions)
 (E/'field-proof.json').write_bytes(enc(proof))
 print('Matrix',len(summary),'annual',len(annual),'source groups',len(records),flush=True)
 print('By depth',status,'\nBy policy',access,'\n2024 actual',sample)
if __name__=='__main__':audit()
