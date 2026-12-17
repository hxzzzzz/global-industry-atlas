"""Verified Ember calendar-year bridge. No imputation or annual replacement."""
import csv,hashlib,json,functools
from pathlib import Path
from decimal import Decimal
P0=Path(__file__).resolve().parents[2]/'data/p0_v2'
PIN='7dc8f9db9f16b47756f64cabe498dfd730976f9b06f2d912b40d919b800d8a2a'
@functools.lru_cache(maxsize=1)
def book():
 p=P0/'ember_scope_v1.csv'
 assert hashlib.sha256(p.read_bytes()).hexdigest()==PIN
 notes={};rows=[];lookup={}
 with p.open(encoding='utf-8-sig')as f:
  for r in csv.DictReader(f):
   c,y=r['country'],r['year']
   a,b=r['yearly_series'],r['monthly_series']
   note=[r['note_zh'],r['note_en'],r['method']]
   assert notes.setdefault(c,note)==note and note[2].startswith('https://files.ember-energy.org/')
   n=int(r['months'])
   annual,total,delta=[Decimal(r[k])if r[k]else None for k in ('annual_twh','monthly_sum_twh','delta_twh')]
   assert bool(a)==(annual is not None)and bool(b)==(n>0)and 0<=n<=12
   assert (n==12)==(total is not None)
   spread=None
   if annual is not None and total is not None:
    assert total-annual==delta
    norm=abs(total)+abs(annual)
    if norm:spread=float(200*abs(delta)/norm)
   else:assert delta is None
   for sid in (a,b):
    if not sid:continue
    ref=lookup.setdefault(sid,{})
    assert y not in ref
    ref[y]=len(rows)
   rows.append([c,a,b,n,*[float(v)if v is not None else None for v in (annual,total,delta)],spread,r['status']])
 assert len(rows)==8316 and len(notes)==15
 return dict(notes=notes,rows=rows,lookup=lookup)
def compare(sid,year):
 d=book()
 i=d['lookup'].get(sid,{}).get(year)
 if i is None:return None
 c,a,b,n,av,bv,diff,pct,status=d['rows'][i]
 zh,en,url=d['notes'][c]
 return dict(country=c,year=year,annual_series=a or None,monthly_series=b or None,months=n,annual_twh=av,monthly_sum_twh=bv,monthly_minus_annual_twh=diff,symmetric_pct=pct,material=pct is not None and pct>=5,status=status,method=url,note=[zh,en])
if __name__=='__main__':
 print(compare('8e5582f94690b0c1','2024'))

