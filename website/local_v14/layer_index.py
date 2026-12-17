"""Verify the observed range of each geographic slice, not the publication-wide years."""
from pathlib import Path
import collections,sys,re,json,hashlib,base64,math
ROOT=Path(__file__).resolve().parent
sys.path.append(str(ROOT.parent/'local_v13'))
from special import unpack,enc,digest
def compress_positions(values):
 # Positive base-128 deltas. Never index numeric observations or anonymous aggregate groups.
 indices=sorted(values)
 out=bytearray()
 last=-1
 for pos in indices:
  assert pos>last
  n=pos-last; last=pos
  while n>127:out.append((n&127)+128);n>>=7
  out.append(n)
 return base64.b64encode(out).decode('ascii')
def decode_positions(s):
 pos=-1;n=0;mul=1
 for b in base64.b64decode(s):
  n+=(b&127)*mul
  if b<128:
   pos+=n;yield pos
   n=0;mul=1
  else:mul*=128
 assert mul==1 and n==0
def main(site=ROOT.parent/'local_v13'/'site'):
 d=json.loads((site/'data.json').read_bytes())
 from world_data import get_world
 world=get_world(d)
 iso={v.get('iso2'):k for k,v in world['areas'].items()}
 iso.update(EL='GRC',UK='GBR')
 atlas={};positions={}
 q=collections.Counter()
 unmapped=collections.Counter()
 def code(k,g):
  if k.startswith(('nbs_','smic_')):return 'CHN'
  if k.startswith(('us_nrs_','afdc_us')):return 'USA'
  if k.startswith('eu_'):
   if g.startswith(('EU','EA')):return None
   if g=='FX':return 'FRA'
   return iso.get(g[:2]) if re.fullmatch(r'[A-Z]{2}[A-Z0-9]{0,4}',g) else None
  return iso.get(g)
 for k,m in d['professional']['tables'].items():
  path=site/m['file']
  assert digest(path)==m['sha256']
  source=json.loads((site/('pro-'+k+'.json')).read_bytes())
  assert source['id']==k
  rows=unpack(path,source)
  spans={};byEconomy=collections.defaultdict(list)
  gidx=m['axes'].index('geo')
  columns=[{code:i for i,code in enumerate(sorted(m['vocab'][key]))}for key in m['axes']]
  assert math.prod(map(len,columns))<2**53 and all(v.isascii()for r in columns for v in r)
  addresses=collections.defaultdict(list)
  for rid,codes,obs,*ed in rows:
   if not obs:continue
   geo=codes[gidx];values=[m['periods'][row[0]]for row in obs if row[1]!=None]
   if not values:continue
   pos=0
   for row,val in zip(columns,codes,strict=True):pos=pos*len(row)+row[val]
   addresses[geo].append(pos)
   dest=spans.setdefault(geo,[0,0,values[0],values[-1]])
   dest[0]+=1;dest[1]+=len(values)
   dest[2]=min(dest[2],min(values));dest[3]=max(dest[3],max(values))
   if rid==m['areas'][geo][2]:dest[4:]=[rid,min(values),max(values)]
  for g,counts in spans.items():
   assert len(counts)==7 and counts[:2]==m['areas'][g][:2]
   c=code(k,g)
   if c:byEconomy[c].append(g)
   else:unmapped[g]+=1
  assert sum(v[0]for v in spans.values())==m['stats']['series']
  assert sum(v[1]for v in spans.values())==m['stats']['numbers']
  coverage={};positions[k]={}
  for c,gs in byEconomy.items():
   targets=[n for g in gs for n in addresses[g]]
   assert len(targets)==len(set(targets))==(sum(spans[g][0]for g in gs)),(k,c)
   packed=compress_positions(targets)
   assert list(decode_positions(packed))==sorted(targets)
   positions[k][c]=packed;q['searchRows']+=len(targets)
   national=[g for g in gs if g in ('cn','US','CN') or iso.get(g)==c]
   first=national[0]if national else gs[0]
   scope='enterprise'if k.startswith('smic_')else 'city' if k=='nbs_property_city'else 'regional' if not national else 'mixed' if len(gs)>len(national)else'country'
   v=spans[first]
   coverage[c]=[sum(spans[g][0]for g in gs),sum(spans[g][1]for g in gs),v[4],min(spans[g][2]for g in gs),max(spans[g][3]for g in gs),gs,scope,first]
   if c in m['coverage']and len(gs)==len(national):assert coverage[c][:2]==m['coverage'][c][:2],(c,k,m['coverage'][c])
  q['areas']+=len(spans)
  q['tables']+=1
  q['economyTablePairs']+=len(coverage)
  q['observations']+=sum(v[1]for v in spans.values())
  q['series']+=sum(v[0]for v in spans.values())
  q['shorterRanges']+=sum((v[3],v[4])!=(m['start'],m['end'])for v in coverage.values())
  q['narrowerDefaults']+=sum((v[2],v[3])!=(v[5],v[6])for v in spans.values())
  atlas[k]=dict(input=m['sha'],areas={g:[v[0],v[1],v[4],v[2],v[3],v[5],v[6]]for g,v in spans.items()},coverage=coverage)
 assert all(g.startswith(('EU','EA'))for g in unmapped)
 print('Aggregate groups kept separate',unmapped)
 native={}
 for key,a in d['branches'].items():
  touched=collections.defaultdict(int)
  for metric in a['metrics']:
   for c,series in d['values'][metric].items():
    if any(v!=None for v in series.values()):touched[c]+=1
  if touched:native[key]=dict(touched)
 q['nativeBranches']=len(native)
 q['nativeSelections']=sum(sum(v.values()) for v in native.values())
 q['regionalOnly']=sum(v[6]=='regional' for a in atlas.values() for v in a['coverage'].values())
 print('Checks',q)
 raw=enc(dict(partitions=atlas,native=native,positions=positions))
 (ROOT/'layer-ranges.json').write_bytes(raw)
 (ROOT/'evidence/layer-ranges.json').write_bytes(enc(dict(counts=q,unmapped=unmapped,sha256=hashlib.sha256(raw).hexdigest())))
if __name__=='__main__':main()
