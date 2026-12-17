"""Scope registry for the basic explorer. Original observations and their IDs stay intact."""
import re,math,collections
# CN subnational identifiers retain the authority's pXX codes. Map only at presentation time.
# Other levels have their own namespace. No artificial GDP rows and no geographic join by name.
CN='11 12 13 14 15 21 22 23 31 32 33 34 35 36 37 41 42 43 44 45 46 50 51 52 53 54 61 62 63 64 65'.split()
CN_CODES={'p'+code:'CN%02d'%i for i,code in enumerate(CN,1)}
def real(x):return type(x) in (float,int) and math.isfinite(x)
def branch_scope(k,b,arts):
 if k.startswith(('culture_iq_','culture_tm_','culture_ks_')):return 'company'
 if k=='services_idlaundry':return 'register'
 if b['src']!='arts':return ''
 a,member=b['table'],b['member']
 if a in ('alpha','ksq','ksyear','chains'):return 'company'
 if a in ('selected','themeparks','venueincome','shanghai'):return 'sample'
 if a=='hnvenues':return 'CN18'
 if a=='njvenues':return 'municipality'
 if a=='shortcity' and member=='bj':return 'CN01'
 if a in ('phy_c','phy_l'):return 'administration'
 if a in ('air','dailyair') and member not in ('t','r'):return 'administration'
 if a=='operations' and member in ('c1','c2','c3'):return 'settlement'
 if 'p11' in arts[a]['order'] and member!='cn':
  if re.fullmatch('p[0-9]{2}',member):
   return CN_CODES[member]
  assert member in {'cmg','state','other','central','local','xpcc'},(a,member)
  return 'administration'
 return ''
def metric_scope(k,b,m):
 if k.startswith('services_idfood') and '_prov' in m:return 'ID-BPS-'+m[-2:]
 if k=='services_idcity':return 'ID-BI-'+re.search(r'(\d+)$',m)[1]
 if b['src']=='asuse' and not m.endswith('_CA'):return 'settlement' if m[-2]!='C' else 'enterprise_group'
 if b['src']=='incpi' and not m.endswith('C'):return 'settlement'
 if k.startswith('services_idsport') and not m.endswith('_share0'):return 'settlement'if m.endswith(('_share1','_share2'))else'demographic'
 return ''
def build(d):
 branches={};metrics={};years={};areas={};regional=collections.defaultdict(set)
 counts=collections.Counter()
 arts=d['arts']['index']
 def area(key,names,level,source):
  rec={'name':names,'country':'IDN','level':level,'provider':source}
  if key in areas:assert areas[key]==rec
  areas[key]=rec
 for k,b in d['branches'].items():
  kind=branch_scope(k,b,arts)
  if kind:branches[k]=kind
  if k.startswith('services_idfood'):
   assert len(b['regions'])==34
   for i,(z,e,m) in enumerate(b['regions'],1):
    code='ID-BPS-%02d'%i
    area(code,[z,e],'province','BPS · 2024')
    if m:assert m in b['metrics'] and metric_scope(k,b,m)==code
  for m,label in b['metrics'].items():
   scope=metric_scope(k,b,m)
   if scope:
    assert not kind
    metrics[m]=scope
   grain=scope or kind
   if k=='services_idcity':
    area(grain,[label.split(' · ')[0],d['meta'][m]['scope'].split(' · ')[1]],'city_group'if grain.endswith('-13')else'city','Bank Indonesia')
   counts[('province' if grain in CN_CODES.values() else areas[grain]['level'] if grain in areas else grain or 'national')]+=1
   if not grain and k not in ('services_idcity',) and b['src'] not in ('asuse','incpi') and not k.startswith(('services_idfood','services_idsport')):continue
   if kind and kind not in CN_CODES.values():continue
   if not grain or grain in areas or grain in CN_CODES.values():
    for c,vs in d['values'][m].items():
     if grain:assert c==('IDN' if grain in areas else 'CHN')
     for p,v in vs.items():
      if not real(v):continue
      y=str(p)[:4]
      years.setdefault(k,{}).setdefault(c+':'+grain,set()).add(y)
      if grain:regional[grain].add(y)
 assert len(areas)==43 and len([k for k in metrics if k.startswith('services_idcity')])==27
 return {'branches':branches,'metrics':metrics,'areas':areas,'counts':dict(counts),
         'years':{k:{g:sorted(yy)for g,yy in by.items()}for k,by in years.items()},
         'regional':{g:sorted(yy)for g,yy in regional.items()}}
def classify(grain,bid,m):
 return grain['branches'].get(bid) or grain['metrics'].get(m,'')
def check(d):
 g=d['grain']
 for key,b in d['branches'].items():
  for mid in b['metrics']:
   origin=classify(g,key,mid)
   for c,obs in d['values'][mid].items():
    if origin and not (origin in g['areas'] or origin in CN_CODES.values()):continue
    pool=g['years'][key].get(c+':'+origin,[]) if key in g['years'] else d['availability']['native'].get(key,{}).get(c,[])
    for p,v in obs.items():
     if real(v):assert str(p)[:4] in pool,(key,mid,c,p)
 return g['counts']

