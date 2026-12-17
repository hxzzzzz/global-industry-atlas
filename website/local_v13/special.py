"""Dimension-preserving P6 publication model. All publication tables are validated outside the research site."""
from pathlib import Path
import os,sys,json,hashlib,collections,datetime,decimal,math,re,csv,gzip,base64,io,tempfile,urllib.parse
ROOT=Path(__file__).resolve().parent
CACHE=Path(os.environ.get('IA_CACHE','/not-a-source'))
TMP=CACHE/'professional'
TOPIC={
 'cars':['09','汽车与动力','Vehicles & powertrains'],
 'chips':['11','半导体','Semiconductors'],
 'housing':['15','房地产与建筑','Housing & construction'],
 'cloud':['21','云计算与人工智能','Cloud & AI'],
 'software':['21','软件与互联网','Software & internet'],
 'consumer':['12','消费电子','Consumer electronics'],
 'dining':['29','餐饮','Food services'],
 'energy':['04','能源与电力','Energy & electricity'],
 'health':['23','医疗服务','Health services'],
 'logistics':['17','物流与货运','Freight & logistics'],
 'stays':['28','住宿','Accommodation'],
 'air':['16','民航与客运','Aviation & passengers'],
 'minerals':['03','矿业与采盐','Mining & salt'],
 'electric':['05','电力与公用事业','Electricity & utilities'],
 'metal':['06','钢铁与金属','Steel & metals'],
 'chem':['07','化工与材料','Chemicals & materials'],
 'equipment':['08','机械与装备','Industrial machinery'],
 'food':['13','食品与饮料','Food & beverages'],
 'home':['14','轻工与消费品','Light industry & consumer goods'],
 'retail':['18','批发零售','Wholesale & retail'],
 'communications':['20','通信','Telecommunications'],
 'pharma':['24','医药与生物技术','Pharmaceuticals & biotechnology']}
VIEW=dict(market=['消费市场','Consumer market'],production=['本地生产','Domestic production'],company=['本国企业','Enterprise performance'],trade=['国际贸易','International trade'])
ACCESS={'link':['仅限本地查阅，外部只给出处','Local reference only. External access limited to citations'],
 'research':['本地非商业研究，引用须标注来源','Local non-commercial research with attribution'],
 'open':['按提供方条款署名使用','Reuse with attribution under the source terms']}
FIELD=dict(geo=['地区','Area'],unit=['单位','Unit'],freq=['频率','Frequency'],measure=['指标','Indicator'],kind=['类别','Category'],flow=['方向','Direction'],size=['规模','Size'],sector=['行业','Activity'],technology=['技术','Technology'],operator=['经营主体','Operator'],coverage=['范围','Scope'],edition=['发布口径','Publication basis'],entity=['公司','Company'],period_type=['时期口径','Period basis'],base=['基准','Base'],stage=['环节','Stage'],market=['市场','Market'],fuel=['燃料','Fuel'],service=['服务类型','Service type'],route=['线路','Route'],product=['产品','Product'],channel=['渠道','Channel'],ownership=['登记类型','Registration type'],adjustment=['调整方式','Adjustment'])
FREQ={'A':['年度','Annual'],'M':['月度','Monthly'],'Q':['季度','Quarterly'],'S':['半年度','Semiannual'],'Y':['年初累计','Year to date']}
STANDARD={'freq':FREQ}
FLAGS={'':['已公布','Published'],':':['缺报','Not reported'],'b':['统计口径断点','Break in series'],'e':['估算','Estimated'],'p':['暂定','Provisional'],'u':['可靠性有限','Low reliability'],'s':['估计值','Estimate'],'c':['保密','Confidential'],'d':['定义有差异','Definition differs'],'n':['不显著','Not significant'],'z':['不适用','Not applicable'],'i':['原注释','See source note'],'r':['已修订','Revised'],'f':['预测','Forecast'],'a':['参考值','Reference value'],'round':['原表取整','Rounded at source'],'calc':['按公开字段复算','Calculated from source'],'sample':['公司披露','Company disclosure'],'ocr':['年鉴图表校对','Checked yearbook transcription'],'unsure':['未通过核对','Unverified, withheld'],'blank':['原表空白','Blank at source'],'withheld':['来源未提供可发布值','Not available for release']}
def compact(d):return json.dumps(d,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def enc(d):return compact(d).encode('utf-8')
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def allowed(u):
 host=(urllib.parse.urlsplit(u).hostname or '').lower()
 return u.startswith('https://')and not (host=='hkexnews.hk'or host.endswith('.hkexnews.hk'))
def stamp(k):
 m=json.loads((CACHE/(k+'.log.json')).read_text())
 assert allowed(m['url'])and allowed(m.get('target',m['url'])),('Source excluded',k)
 assert m['status']=='200'and not m.get('error') and m['size']==(CACHE/k).stat().st_size and digest(CACHE/k)==m['sha256'],k
 return {n:m[n]for n in ('checked','url','size','sha256')}
def source(k,release=None,**more):
 return dict(key=k,**stamp(k),release=release,**more)
def write(path,b):
 path.parent.mkdir(parents=True,exist_ok=True)
 if not isinstance(b,bytes):b=b.encode()
 if path.exists()and digest(path)==sha(b):return
 with tempfile.NamedTemporaryFile(delete=False,dir=path.parent)as f:f.write(b)
 os.replace(f.name,path)
def number(z):
 if z is None:return None
 assert not isinstance(z,bool)
 val=decimal.Decimal(str(z).replace(',',''))
 assert val.is_finite()and abs(val)<decimal.Decimal(2**53)
 if val==val.to_integral_value():return int(val)
 v=float(val);assert decimal.Decimal(str(v))==val,('precision',z)
 return v
def bilingual(v):
 if isinstance(v,str):v=v.split('|')
 assert len(v)==2 and all(isinstance(w,str)and w.strip()for w in v),v
 return list(v)
def proper_period(k,freq):
 ok={'A':r'\d{4}','M':r'\d{4}-(0[1-9]|1[0-2])','Q':r'\d{4}-Q[1234]','S':r'\d{4}-[SH][12]','Y':r'\d{4}-(0[1-9]|1[0-2])'}
 return bool(re.fullmatch(ok[freq],k))
def rid(key,dims,codes):return sha(enc([key,sorted(zip(dims,codes))]))[:16]
def unpack(path,expected):
 raw=path.read_bytes()
 assert sha(raw)==expected['sha256']and len(raw)==expected['bytes']
 prefix=('globalThis.IApro('+compact(expected['id'])+',"').encode()
 assert raw.startswith(prefix)and raw.endswith(b'");')
 body=gzip.decompress(base64.b64decode(raw[len(prefix):-3],validate=True))
 assert sha(body)==expected['bodyHash']
 return json.loads(body)
class Table:
 def __init__(self,key,topic,title,description,scope,dimensions,provider,terms,view='production',rights='link',industry=None,landing=None,credit='',search='',frequency='annual',default=None,definition=None,custom=None,meta=None):
  self.key=key
  self.by_edition={}
  assert re.fullmatch('[a-z][a-z0-9_]{1,70}',key)and topic in TOPIC and view in VIEW and rights in ACCESS
  assert 'unit'in dimensions and 'freq'in dimensions and 'geo'in dimensions
  assert terms.startswith('https://')and(landing is None or landing.startswith('https://'))
  self.dims=list(dimensions)
  assert len(set(self.dims))==len(self.dims)
  self.vocab={k:{}for k in self.dims}
  self.docs={};self.rows=collections.defaultdict(dict);self.dates=set();self.flags={'':FLAGS[''],':':FLAGS[':']}
  self.meta=dict(id=key,topic=topic,industry=industry or TOPIC[topic][0],title=bilingual(title),description=bilingual(description),scope=bilingual(scope),view=view,rights=rights,provider=provider,terms=terms,landing=landing,credit=credit,search=search,frequency=frequency,fields={k:bilingual((custom or {}).get(k) or FIELD[k])for k in dimensions},axes=self.dims,default=default or {},definition=definition or {},metadata=meta or {})
 def vocab_add(self,field,key,text):
  if isinstance(text,str)and '|' not in text:text=[text,text]
  v=bilingual(text)
  assert key and isinstance(key,str) and self.vocab[field].get(key,v)==v,(field,key,self.vocab[field].get(key),v)
  self.vocab[field][key]=v
 def vocab_many(self,d):
  for field,rows in d.items():
   for k,v in rows.items():self.vocab_add(field,k,v)
 def doc(self,d):
  k=d['key']
  assert k not in self.docs or d==self.docs[k]
  assert allowed(d['url']) and len(d['sha256'])==64
  self.docs[k]=d
  return k
 def put(self,dim,t,v,doc,loc='',flag='',note=None):
  if isinstance(dim,dict):
   assert set(dim)==set(self.dims)
   dim=[dim[k]for k in self.dims]
  key=tuple(dim)
  assert len(key)==len(self.dims) and doc in self.docs
  assert proper_period(t,dim[self.dims.index('freq')]),(self.key,dim,t)
  val=number(v)
  assert flag in self.flags or flag in FLAGS,(self.key,flag)
  if flag not in self.flags:self.flags[flag]=FLAGS[flag]
  assert val!=None or flag
  row=self.rows[key]
  assert t not in row,('duplicate',self.key,key,t)
  row[t]=[val,flag,doc,loc,note]
  self.dates.add(t)
 def finish(self,folder=TMP):
  assert self.rows and self.docs
  times=sorted(self.dates);idx={t:i for i,t in enumerate(times)}
  used=[set()for _ in self.dims];present=collections.Counter();counts=collections.Counter();flags=collections.Counter()
  ids=set();rr=[];candidates=[];flags[':']=0
  for codes,record in sorted(self.rows.items()):
   s=rid(self.key,self.dims,codes)
   assert s not in ids;ids.add(s)
   for i,c in enumerate(codes):used[i].add(c)
   found=[];obs=[]
   for t,info in sorted(record.items()):
    val,flag,doc,loc,note=info
    assert doc in self.docs
    if val is not None:
     found.append(t);present[t]+=1
     if val==0:counts['zeros']+=1
     if val<0:counts['negatives']+=1
    flags[flag]+=1
    a=[idx[t],val,flag,doc,loc,note]
    while a[-1]is None or a[-1]=='':a.pop()
    obs.append(a)
   coords=dict(zip(self.dims,codes))
   if found:
    counts['series']+=1
    counts['numbers']+=len(found)
    if len(found)==1:counts['single']+=1
    pref=sum(1 for k,v in self.meta['default'].items()if coords.get(k)==v)
    candidates.append((pref,found[-1],len(found),-len(rr),s))
   row=[s,list(codes),obs]
   if self.by_edition:
    groups={}
    for ed,raw in sorted(self.by_edition[codes].items()):
     by=[]
     for k,n,doc,loc,flag,note in sorted(raw):
      assert doc in self.docs and self.docs[doc]['edition']==ed
      if flag not in self.flags:self.flags[flag]=FLAGS[flag]
      by.append([idx[k],n,flag,doc,loc,note]if note else[idx[k],n,flag,doc,loc])
     assert len(by)==len({z[0]for z in by})
     groups[str(ed)]=by
    row.append(groups)
   rr.append(row)
  assert candidates
  for k,items in zip(self.dims,used):
   for c in items:
    if c not in self.vocab[k]:self.vocab_add(k,c,STANDARD[k][c])
   self.vocab[k]={c:text for c,text in self.vocab[k].items()if c in items}
  counts.update(dict(rows=len(rr),documents=len(self.docs),areas=len(self.vocab['geo']),observedPeriods=len(present),positions=sum(flags.values())))
  counts['missing']=counts['positions']-counts['numbers']
  payload=enc(rr);z=gzip.compress(payload,mtime=0,compresslevel=5)
  code='globalThis.IApro('+compact(self.key)+',"'+base64.b64encode(z).decode()+'");'
  name='pro-'+self.key+'.js'
  write(folder/name,code)
  active=sorted(present)
  best=max(candidates)
  self.meta.update(defaultId=best[-1],defaultPeriod=best[1],start=active[0],end=active[-1],periods=times,periodCount=[present[t]for t in times],stats=dict(counts),docs=self.docs,vocab=self.vocab,flags=self.flags,flagCounts=flags,sha256=sha(code.encode()),bodyHash=sha(payload),bytes=len(code.encode()),file=name)
  assert unpack(folder/name,self.meta)==rr
  write(folder/('pro-'+self.key+'.json'),enc(self.meta))
  print(self.key,self.meta['start'],self.meta['end'],counts['series'],counts['numbers'],len(self.docs),flush=True)
  return self.meta
