"""Reconcile the independent candidate to the anchored V20 source and issue new evidence."""
from depth import *
from rules import *
import io
PIN='39ba1dd225895a71c6b965144a2bf0e59fbcb350a011dc0acafb67640af2267c'
def book(d):
 data=json.loads(gzip.decompress((E/'depth-v3.json.gz').read_bytes()))
 targets=defaultdict(set)
 for cs in data.values():
  for zs in cs.values():
   for rows in zs.values():
    for r in rows:
     if r[1]in d['professional']['tables']:targets[r[1]].add(r[5])
 codes={}
 for k,ids in targets.items():
  m=d['professional']['tables'][k];f=market.file(SITE,m['file']);assert digest(f)==m['sha256']
  records=json.loads(gzip.decompress(base64.b64decode(f.read_text().split('"')[3])))
  codes[k]={i:dict(zip(m['axes'],code))for i,code,*_ in records if i in ids}
  assert set(codes[k])==ids
 return dict(input=SOURCE,market=market.PINS,review='rule_candidate',label={k:list(v)for k,v in LABEL.items()},rows=data,codes=codes)
def csvout(name,head,rows):
 f=io.StringIO();w=csv.writer(f);w.writerow(head);w.writerows(rows);save(E/(name+'.csv'),f.getvalue().encode('utf-8-sig'))
def order(r):return (-r[3],r[0]=='trade',r[1],r[5])
def choose(rs,view='all',public=False):
 return sorted((r for r in rs if (not public or r[2]=='open')and(view=='all'or view==r[0])),key=order)
def lv(rows):return rows[0][3] if rows else 0
def review(d):
 assert digest(SURVEY/'cells.csv')==PIN
 ref={(r[0],r[2],r[4]):r for r in list(csv.reader((SURVEY/'annual.csv').open(encoding='utf-8-sig')))[1:]}
 assert len(ref)==37125
 this=d['business']['rows']
 allrows=[];changes=[];cells=[];used=Counter();sample=Counter();cnt=Counter()
 for c,name in d['countries'].items():
  for z,(sector,_) in sorted(d['directory'].items()):
   hist=[];past=[]
   for y in d['fieldIndex']['periods']:
    key=c,z,y
    rs=choose(this.get(c,{}).get(z,{}).get(y,[]))
    for row in rs:
     w=resolve(d,row);assert isinstance(w['url'],str)and w['url'].startswith(('http://','https://')),(row,w['url'])
     assert w['period'][:4]==y and fi.real(w['value'])
     if row[3]>=4:used[row[4]]+=1
    cur=lv(rs);old=int(ref[key][5][-1])if ref[key][5].startswith('L')else 0
    direct={r[0]for r in rs if r[3]>=3};trade=direct=={'trade'}
    x=resolve(d,rs[0])if rs else {}
    stats=[lv(choose(rs,v))or ''for v in VIEWS];op=lv(choose(rs,public=True))
    head=[c,name,z,sector,y,cur or '',op or '',*stats,int(trade)]
    evidence=[x.get(k,'')for k in ('view','branch','indicator','period','value','unit','source','url','access','rule','check')]
    full=head+evidence
    allrows.append(full)
    if cur!=old:changes.append([*key,old,cur,ref[key][8],ref[key][11],x.get('branch'),x.get('rule'),x.get('indicator')])
    if y=='2024':
     now=full;cnt['trade_only']+=trade
     if trade:assert stats[2]>=3
    hist.append((cur,y,full));past.append((op,y))
   high,year,h=max(hist)
   cells.append(now+[high or '',year if high else '',h[13],h[14],max(past)[0]or ''])
   sample[now[5]]+=1
 header=['country','economy','industry','sector','year','level','open_level',*VIEWS,'trade_only','view','branch','indicator','period','value','unit','source','url','access','rule','check']
 assert len(allrows)==37125 and len(cells)==495
 csvout('annual',header,allrows)
 csvout('cells',header+['peak','peak_year','peak_branch','peak_indicator','open_peak'],cells)
 csvout('delta',['country','industry','year','preliminary','recheck','old_branch','old_reason','branch','rule','indicator'],changes)
 def levels(i,rows=cells):return dict(sorted(Counter(x[i]or 0 for x in rows).items()))
 report=dict(sha=SOURCE,reference=PIN,annual=len(allrows),changed=len(changes),changed_2024=sum(r[2]=='2024'for r in changes),current=levels(5),peak=levels(23),open_current=levels(6),open_peak=levels(27),trade_only=cnt['trade_only'],rules=used)
 print(report,flush=True);save(E/'comparison.json',jsonb(report))
 csvout('economies',['code','name']+['2024_L'+str(i)for i in range(6)]+['peak_L'+str(i)for i in range(6)]+['trade_only'],[[c,name]+[levels(col,[v for v in cells if v[0]==c]).get(i,0)for col in [5,23]for i in range(6)]+[sum(v[11]for v in cells if v[0]==c)]for c,name in d['countries'].items()])
if __name__=='__main__':
 if not __debug__:raise ValueError('Enable checks')
 d=read();d['business']=book(d);review(d)
 save(E/'business.json.gz',gzip.compress(jsonb(d['business']),compresslevel=5,mtime=0))
