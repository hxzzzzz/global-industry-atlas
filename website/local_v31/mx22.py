"""D12. Keep the original observation. Expose a separate derived mix only on the matching record."""
from pathlib import Path
import hashlib,csv,functools
from decimal import Decimal,ROUND_HALF_UP
ROOT=Path(__file__).resolve().parent
P0=ROOT.parents[1]/'data/p0_v2'
PIN='33583070bcab669e895668b59c936ad180684819174063631bd05e286396f3c0'
COMPONENTS=('M010A','M020A','M030A','M050A','M700A','M090A')
# Reviewed business activities. No residual buckets, no inference from code length.
SPECIFIC=set("""115111 115112 112513 112514 112515 212210 212221 213111 221111 221113
331111 325120 333111 333112 326212 336110 336120 336310 336340 336360 811114 811116
336610 334110 334220 311212 311921 311922 311923 312210 236111 236112 481111 481112
484111 484121 493120 493130 431121 517311 517312 513210 518210 621111 621113 325411
325412 339112 611121 512111 512112 512120 512130 512190 512230 611621 487110 487210
721111 721113 722310 722320 722515 532121 532210 434311 434312 624211""".split())
def ratio(x,n):return float((Decimal(str(x))/Decimal(str(n))).quantize(Decimal('.000001'),rounding=ROUND_HALF_UP))
def compute(ue,total,parts):
 if not isinstance(ue,int)or ue<=0:return dict(status='invalid')
 if total is None or any(n is None for n in parts):return dict(status='suppressed')
 if len(parts)!=6 or any(x<0 for x in parts)or sum(map(lambda x:Decimal(str(x)),parts))!=Decimal(str(total)):return dict(status='invalid')
 if ue<=2:return dict(status='small_group_hold')
 if total==0:return dict(status='reported_zero_hold')
 return dict(status='verified',UE=ue,M000A=total,mean=ratio(total,ue),entries=[dict(measure=k,value=v,pct=ratio(Decimal(str(v))*100,total))for k,v in zip(COMPONENTS,parts)])
@functools.lru_cache(maxsize=1)
def national():
 f=P0/'mx_mix_national_v1.csv'
 assert hashlib.sha256(f.read_bytes()).hexdigest()==PIN
 out={}
 with f.open(encoding='utf-8-sig')as h:
  for r in csv.DictReader(h):
   if r['code']not in SPECIFIC or r['status']!='verified':continue
   total=float(r['M000A']);ue=int(r['UE']);parts=[float(r[k])for k in COMPONENTS]
   a=compute(ue,total,parts)
   assert a['status']=='verified' and a['mean']==float(r['million_mxn_per_unit'])
   assert all(x['pct']==float(r[x['measure']+'_pct'])for x in a['entries'])
   if sum(x>0 for x in parts)<2:continue
   out[r['code'],r['year']]=(r,a)
 assert {k for k,t in out}==SPECIFIC,SPECIFIC-{k for k,t in out}
 return out
def score(d,c,k,t,i,v,x):
 if c!='MEX'or v!='production'or i!=k+'_M000A':return
 key=k[4:],t
 if key not in national():return
 r,a=national()[key];ref=d['mexico']['sources'][t+'/00']
 if not all(d['meta'][j]['policy']=='open'and not d['flags'].get(j+':MEX:'+t)for j in (i,k+'_UE')):return
 assert r['sha256']==ref['sha256']and r['source']==ref['url']==d['meta'][i]['byYear'][t]
 assert r['industry']==d['branches'][k]['domain']and r['geo']=='00'
 assert a['UE']==d['values'][k+'_UE'][c][t]and a['M000A']==x
 return 5,'mx_mix',10,a['UE'],a['mean'],int(r['line']),*[item['pct']for item in a['entries']]
def augment(result):
 if len(result['industry'])!=6 or result['query'].get('measure'):return result
 lines={}
 for r in result['rows']:lines.setdefault(r['period'],{})[r['measure']]=r
 extra=[]
 for y,cols in lines.items():
  ue=cols['UE'];line=ue['source_row']
  assert all(v['source_row']==line and v['source']==ue['source']for v in cols.values())
  rec=compute(ue['value'],cols['M000A']['value'],[cols[k]['value']for k in COMPONENTS]) if line else {'status':'not_reported'}
  extra.append(dict(period=y,source=ue['source'],line=line,**rec))
 return dict(result,revenue_mix=extra,method='M000A / UE in million MXN per census economic unit. Each share is 100 × component / M000A, rounded to six decimals. Census units vary by activity. No residuals or interpolation.')
