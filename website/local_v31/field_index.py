"""National industry-year coverage. Counts describe observed series, never economic levels.
Membership is reconstructed independently of the v16 source-cell replay. No row is filled.
"""
from pathlib import Path
import csv,collections,hashlib,json,math,sys
from collections import defaultdict,Counter
ROOT=Path(__file__).resolve().parent
PRE=ROOT.parent/'local_v16'
sys.path.append(str(PRE))
from fieldwork import VIEWS,detail,group,real,classify,decode_positions,decode_codes

ORDER=('production','market','trade','company','related')
SPECIFIC={'subindustry','product','business','trade_detail','adoption','service','consumption_detail'}
NAMES=('production','market','trade','company','related','reference','parent','other')
def dims(d,m,c):
 a=m['axes'].index('geo')
 geo=sorted(m['vocab']['geo'])
 loc='cn' if m['id'].startswith('nbs_') else ('UK' if c=='GBR' and m['id'].startswith('eu_')else 'EL'if c=='GRC' and m['id'].startswith('eu_')else d['macro']['areas'][c]['iso2'])
 stride=math.prod(len(m['vocab'][k]) for k in m['axes'][a+1:])
 return loc,geo,stride

def branch_view(k,b,mid,z,meta):
 v=VIEWS[meta['perspective']]
 # A survey of firms using AI measures adoption, not the output of domestic AI producers.
 if b['src']=='adopt':v='market'
 r=detail(k,b,mid,z,v)
 if b['src']=='adopt'and b['code'] in ('_T_S10T49','_T_S50T249','_T_S_GE250'):r='adoption'
 if b['src']=='adoption':r='related'
 if b['src']=='genai':r='business'
 # A category total or non-specific trade aggregate cannot establish a detailed activity.
 if b['src']=='goods'and b['code']in ('EPA','MED','XMEDIC'):r='related'
 if b['src']=='chip':
  assert v=='trade'
  r='trade_detail' if b['code'].split('_')[-1]!='8542'else'related'
 if b['src']=='asuse'and z=='29' and b['code']=='S2':r='sector'
 if b['src']=='incpi'and z=='29':r='related'
 if b['src']=='fpd'and len(str(b['code']))<4:r='sector'
 if b['src']=='asi'and len(str(b['code']).split('_')[-1])<3:r='sector'
 if b['src']=='sbs'and z=='27'and b['code']=='R931':r='sector'
 if b['src']=='spend'and z=='33':r='related'
 return v,r

def build(d):
 areas=list(d['countries']);zids=sorted(d['directory'])
 assert len(areas)==15 and len(zids)==33
 # totals, open-only and one witnessed source key per view. Only cite sources in the selected year.
 matrix={c:{z:{}for z in zids}for c in areas}
 opened={c:{z:{}for z in zids}for c in areas}
 proof=Counter()
 by_group=defaultdict(Counter);gloss={};checked=set()
 def record(c,z,years,view,scope,k,role,channel,n=1):
  if role in {'parent','reference','other'}:i=NAMES.index(role)
  elif role in SPECIFIC and view in ORDER[:4]:i=ORDER.index(view)
  else:i=4
  if i<5:
   if k in gloss:assert gloss[k]==channel
   else:gloss[k]=channel
  key=c,z,k,view,role,scope,NAMES[i],channel
  by_group[key].update({y:n for y in years})
  for y in years:
   proof[channel+'.'+NAMES[i]]+=n
   for full in [True,False]if scope=='open'and i<5 else[True]:
    dest=(matrix if full else opened)[c][z]
    rec=dest.setdefault(y,[0]*8+['']*5)
    rec[i]+=n
    if i<5 and not rec[8+i]:rec[8+i]=k
 for z in zids:
  for c in areas:
   p=d['coverage'][z][c]['parent']
   for k in dict.fromkeys(d['paths'][z]+([p]if p in d['branches']else[])):
    b=d['branches'][k]
    for mid in b['metrics']:
     vals=d['values'][mid].get(c,{})
     years={t[:4]for t,v in vals.items()if real(v)}
     if not years:continue
     meta=d['meta'][mid]
     grain=classify(d['grain'],k,mid)
     if p==k or grain:
      role='parent' if p==k else 'other'
      view=VIEWS[meta['perspective']]
     else:view,role=branch_view(k,b,mid,z,meta)
     record(c,z,years,view,meta['policy'],k,role,'native')
 for k,m in d['professional']['tables'].items():
  z=m['industry'];idx=d['availability']['tables'][k]
  assert d['layers']['partitions'][k]['input']==idx['input']==m['sha']
  for c,encoded in d['coordinates'][k].items():
   if c not in areas:continue
   reach=d['layers']['partitions'][k]['coverage'][c]
   level=reach[6]
   loc,geo,stride=dims(d,m,c)
   counts=Counter();n=0
   for p,mask in zip(decode_positions(encoded),decode_codes(idx['positions'][c]),strict=True):
    code=geo[(p//stride)%len(geo)]
    assert code in reach[5]
    exact=level in ('country','mixed') and code==loc
    role='other'if not exact else 'reference'if m['rights']=='link'else'business'
    if role=='business'and k=='mct_operators':
     labels=sorted(m['vocab']['activity']);metrics=sorted(m['vocab']['measure'])
     step=len(m['vocab']['unit'])
     if labels[(p//step//len(metrics))%len(labels)]=='venue'and metrics[(p//step)%len(metrics)]in ('entities','revenue'):
      for y in idx['years'][mask]:
       if y not in ('2021','2023','2024','2025'):record(c,z,[y],m['view'],m['rights'],k,'business','table')
      n+=1
      continue
    if role=='business' and k.startswith('ember_'):
     label=sorted(m['vocab']['measure'])[(p//len(m['vocab']['unit']))%len(m['vocab']['measure'])]
     if k not in ('ember_generation_yearly','ember_generation_monthly') or label not in ('solar','wind','coal','gas','bioenergy','nuclear','hydro'):
      role='other'
    if role=='business'and k in ('oica_production','oica_market','ip_activity'):
     index=m['axes'].index('measure')
     step=math.prod(len(m['vocab'][a])for a in m['axes'][index+1:])
     names=sorted(m['vocab']['measure'])
     metric=names[(p//step)%len(names)]
     if metric=='all'or metric.endswith('_in_force'):role='sector'
    if role=='business' and (k.startswith('eto_')or k=='tapera_flpp_bank'):
     if k=='eto_disclosed_investment':
      labels=sorted(m['vocab']['measure'])
      assert m['axes']==['geo','freq','measure','unit'] and len(m['vocab']['unit'])==1
      if labels[p%len(labels)]not in ('other','all','general_purpose'):
       ready=m['eligible'][code][labels[p%len(labels)]]
       for yr in idx['years'][mask]:
        record(c,z,[yr],m['view'],m['rights'],k,'business'if yr in ready else'other','table')
       n+=1
       continue
     role='other'
    counts[role,mask]+=1;n+=1
   assert n==reach[0]
   for (role,mask),n in counts.items():
    record(c,z,idx['years'][mask],m['view'],m['rights'],k,role,'table',n)
   checked.add(k)
 # Compact, deterministic keybook avoids storing any values or personal identifiers.
 keys=sorted(gloss)
 lookup={k:i for i,k in enumerate(keys)}
 for src in [matrix,opened]:
  for c,fields in src.items():
   for z,rows in fields.items():
    for y,values in rows.items():
     assert y.isdigit() and len(y)==4
     values[8:]=[lookup.get(v,-1)for v in values[8:]]
    fields[z]=dict(sorted(rows.items()))
 result=dict(columns=list(NAMES),examples=list(ORDER),keys=keys,channels=[gloss[k]for k in keys],
             cells=matrix,open=opened,periods=sorted({y for a in matrix.values()for b in a.values()for y in b}))
 return result,by_group,proof


def verify(d,r,source,proof,baseline=True):
 e=ROOT/'evidence';e.mkdir(exist_ok=True)
 prev={}
 if baseline:
  with (PRE/'evidence/field-years.csv').open(encoding='utf-8-sig')as f:
   for z in csv.DictReader(f):
    prev[z['economy'],z['domain'],z['year']]=int(z['native_series'])+int(z['table_series'])
 stats=defaultdict(Counter)
 with (e/'annual.csv').open('w',newline='',encoding='utf-8-sig')as f:
  w=csv.writer(f)
  w.writerow(['country','industry','year',*NAMES,'open_national'])
  for c,zs in r['cells'].items():
   for z,rows in zs.items():
    for y,v in rows.items():
     k=stats[y];seen=sum(v[:5]);direct=sum(v[:4])
     if baseline:assert prev.pop((c,z,y),0)==seen,(c,z,y,seen)
     ov=r['open'][c][z].get(y,[0]*8)
     assert all(a>=b for a,b in zip(v[:8],ov[:8]))
     k['observed']+=int(seen>0);k['detail']+=int(direct>0)
     k['related_only']+=int(seen>0 and direct==0)
     k['series']+=seen;k['open_series']+=sum(ov[:5]);k['open_detail']+=int(sum(ov[:4])>0)
     for i,col in enumerate(NAMES[:5]):k[col]+=int(v[i]>0)
     w.writerow([c,z,y,*v[:8],sum(ov[:5])])
     for i in range(5):
      assert bool(v[i])==(v[8+i]>=0)
      if not v[i]:continue
      k0=r['keys'][v[8+i]]
      if r['channels'][v[8+i]]=='native':
       assert k0 in d['paths'][z] and k0!=d['coverage'][z][c]['parent']
       if k0.startswith('chip_'):assert i in (2,4)
       if k0.startswith('adopt_'):assert i in (1,4)
      else:
       assert d['professional']['tables'][k0]['rights']!='link' and d['professional']['tables'][k0]['industry']==z
 assert not prev
 if baseline:assert stats['2024']['series']==25407+30881 and stats['2024']['observed']==471
 with (e/'field-usage.csv').open('w',newline='',encoding='utf-8-sig')as f:
  w=csv.writer(f);w.writerow(['country','industry','id','perspective','role','access','category','type','from','to','absent','series_years','provider','url'])
  for key,ys in sorted(source.items()):
   c,z,k,v,role,access,col,t=key
   if t=='native':
    m=d['meta'][next(iter(d['branches'][k]['metrics']))]
    url=m['url']
   else:
    m=d['professional']['tables'][k]
    url=m['landing']
   w.writerow([*key,min(ys),max(ys),' '.join(str(i)for i in range(int(min(ys)),1+int(max(ys)))if str(i)not in ys),sum(ys.values()),m['provider'],url])
 out=dict(data=d['version'],rules=1,cells=495,years=r['periods'],reference=baseline,
          independent_groups=len(source),byYear=dict(sorted(stats.items())),checks=proof)
 (e/'annual-checks.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
 print('Annual coverage',len(r['periods']),'years',stats['2024'],flush=True)
def make(d,baseline=True):
 r,source,proof=build(d)
 verify(d,r,source,proof,baseline)
 return r
if __name__=='__main__':
 d=json.loads((PRE/'site/data.json').read_bytes())
 r=make(d)
 (ROOT/'evidence/fields.json').write_text(json.dumps(r,separators=(',',':'),ensure_ascii=False))

