"""Observation masks at actual table coordinates, with years derived from finite cells only."""
from pathlib import Path
import base64,collections,hashlib,json,math,sys
ROOT=Path(__file__).resolve().parent
PRE=ROOT.parent/'local_v14'
sys.path.insert(0,str(PRE))
from layer_index import decode_positions
from special import unpack,digest,enc
def observed(n):
 return type(n) in (float,int) and math.isfinite(n)
def encode_codes(codes):
 a=bytearray()
 for n in codes:
  while n>=128:
   a.append((n&127)|128)
   n>>=7
  a.append(n)
 return base64.b64encode(a).decode('ascii')
def decode_codes(data):
 n=bits=0
 for b in base64.b64decode(data):
  n+=(b&127)<<bits
  if b<128:yield n;n=bits=0
  else:bits+=7
 assert bits==0
def create(d,site):
 tables=d['professional']['tables']
 out={};fast={};branch={};frequency=collections.Counter()
 sample={}
 for i,(id,m) in enumerate(tables.items()):
  path=site/m['file'];meta_path=site/('pro-'+id+'.json')
  assert digest(meta_path)==m['sha'] and digest(path)==m['sha256']
  source=json.loads(meta_path.read_bytes());rows=unpack(path,source)
  mask={};ordinal={};place_years=collections.defaultdict(set)
  decades=[str(v)[:4]for v in m['periods']]
  assert all(len(y)==4 and y.isdigit()for y in decades)
  by_geo=m['axes'].index('geo')
  dims=[{code:i for i,code in enumerate(sorted(m['vocab'][key]))}for key in m['axes']]
  for rid,codes,cells,*more in rows:
   place=codes[by_geo]
   years=tuple(sorted({decades[row[0]]for row in cells if observed(row[1])}))
   if not years:continue
   pos=0
   for axis,entry in zip(dims,codes,strict=True):pos=pos*len(axis)+axis[entry]
   assert pos not in ordinal
   ordinal[pos]=mask.setdefault(years,len(mask))
   place_years[place].update(years)
   if id=='nbs_chains'and place=='cn'and'fast'in codes:fast[rid]=years
   frequency['numericCells']+=sum(observed(row[1]) for row in cells)
   frequency['coordinates']+=1;frequency['coordinateYears']+=len(years)
   if int(years[-1])-int(years[0])+1>len(years):frequency['holes']+=1
  masks={}
  layers=d['layers']['partitions'][id]
  for iso,data in d['coordinates'][id].items():
   codes=[ordinal[pos]for pos in decode_positions(data)]
   assert len(codes)==layers['coverage'][iso][0]
   masks[iso]=encode_codes(codes)
   assert list(decode_codes(masks[iso]))==codes
   frequency['searchable']+=len(codes)
  out[id]=dict(input=m['sha'],positions=masks,years=list(mask),place={g:sorted(yrs)for g,yrs in place_years.items()})
  frequency['tables']+=1
  if i%100==0:print('Verified',i+1,id,flush=True)
 for k,b in d['branches'].items():
  pairs=collections.defaultdict(set)
  for mid in b['metrics']:
   for c,series in d['values'][mid].items():
    for p,n in series.items():
     if observed(n):
      frequency['nativeNumbers']+=1
      if n==0:frequency['zeros']+=1
      if n<0:frequency['negatives']+=1
      pairs[c].add(str(p)[:4])
  if pairs:
   branch[k]={c:sorted(yrs)for c,yrs in pairs.items()}
   frequency['nativeSelections']+=len(pairs)
   frequency['nativeYears']+=sum(map(len,pairs.values()))
 assert set(branch)==set(d['layers']['native'])
 assert '2024'in fast['edba2844ac3c71a5']and '2025'not in fast['edba2844ac3c71a5']
 assert frequency['numericCells']==sum(m['stats']['numbers']for m in tables.values())
 print(frequency)
 arts=d['arts']['index']
 for k,m in arts.items():
  sample[k]={k:t for k,t in m.items()if k in ('title','kind','focus','view','scope','rights','source','territory','unit','provider','coverage')}
 (ROOT/'evidence/arts-classification.json').write_bytes(enc(sample))
 (ROOT/'evidence/availability.json').write_bytes(enc(dict(counts=frequency,base=d['version'],input=digest(site/'data.json'),tables=len(tables),fast=fast)))
 return dict(tables=out,fast=fast,native=branch)
if __name__=='__main__':
 site=PRE/'site'
 d=json.loads((site/'data.json').read_bytes())
 index=create(d,site)
 (ROOT/'availability.json').write_bytes(enc(index))
 print('Mask digest',digest(ROOT/'availability.json'))
